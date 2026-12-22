from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.catalog.models import ProductVariant
from apps.orders.models import (
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    ReturnRequest,
    ReturnStatusHistory,
)
from apps.orders.payments import _call_razorpay_refund, maybe_release_expired_orders
from apps.orders.services import cancel_user_order

from .utils import record_audit_log

VALID_SALE_STATUSES = (
    Order.Status.CONFIRMED,
    Order.Status.PACKED,
    Order.Status.SHIPPED,
    Order.Status.DELIVERED,
)

ALLOWED_ORDER_TRANSITIONS = {
    Order.Status.PENDING: {Order.Status.CONFIRMED, Order.Status.CANCELLED},
    Order.Status.CONFIRMED: {Order.Status.PACKED, Order.Status.CANCELLED},
    Order.Status.PACKED: {Order.Status.SHIPPED, Order.Status.CANCELLED},
    Order.Status.SHIPPED: {Order.Status.DELIVERED},
    Order.Status.DELIVERED: set(),
    Order.Status.CANCELLED: set(),
}

ALLOWED_RETURN_TRANSITIONS = {
    ReturnRequest.Status.REQUESTED: {ReturnRequest.Status.APPROVED, ReturnRequest.Status.REJECTED},
    ReturnRequest.Status.APPROVED: {ReturnRequest.Status.RECEIVED, ReturnRequest.Status.REJECTED},
    ReturnRequest.Status.RECEIVED: {ReturnRequest.Status.REFUNDED},
    ReturnRequest.Status.REJECTED: set(),
    ReturnRequest.Status.REFUNDED: set(),
}


def parse_date_range(date_from_raw: str | None, date_to_raw: str | None):
    today = timezone.localdate()
    try:
        date_to = date.fromisoformat(date_to_raw) if date_to_raw else today
        date_from = (
            date.fromisoformat(date_from_raw) if date_from_raw else today - timedelta(days=29)
        )
    except ValueError:
        raise ValidationError({"date": "Dates must be in YYYY-MM-DD format."})
    if date_from > date_to:
        raise ValidationError({"date": "date_from cannot be after date_to."})
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(date_from, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(date_to, time.max), tz)
    return date_from, date_to, start_dt, end_dt


def get_overview_data(date_from_raw: str | None = None, date_to_raw: str | None = None) -> dict:
    maybe_release_expired_orders()
    date_from, date_to, start_dt, end_dt = parse_date_range(date_from_raw, date_to_raw)

    orders_in_range = Order.objects.filter(created_at__range=(start_dt, end_dt))
    valid_sales_qs = orders_in_range.filter(status__in=VALID_SALE_STATUSES).exclude(
        payment_status=Order.PaymentStatus.REFUNDED
    )

    gross_sales = Decimal("0.00")
    valid_order_count = 0
    daily_totals = defaultdict(Decimal)
    for row in valid_sales_qs.values("created_at", "total_amount"):
        valid_order_count += 1
        gross_sales += row["total_amount"]
        day_key = timezone.localtime(row["created_at"]).date().isoformat()
        daily_totals[day_key] += row["total_amount"]

    refunded_returns = ReturnRequest.objects.filter(
        status=ReturnRequest.Status.REFUNDED,
        updated_at__range=(start_dt, end_dt),
    ).aggregate(total=Coalesce(Sum("refund_amount"), Decimal("0.00")))["total"] or Decimal("0.00")
    net_sales = max(Decimal("0.00"), gross_sales - refunded_returns)

    status_counts = {status: 0 for status in Order.Status.values}
    for row in orders_in_range.values("status"):
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

    sales_series = []
    cursor = date_from
    while cursor <= date_to:
        key = cursor.isoformat()
        sales_series.append({"date": key, "amount": str(daily_totals.get(key, Decimal("0.00")))})
        cursor += timedelta(days=1)

    top_products = list(
        OrderItem.objects.filter(
            order__created_at__range=(start_dt, end_dt),
            order__status__in=VALID_SALE_STATUSES,
        )
        .exclude(order__payment_status=Order.PaymentStatus.REFUNDED)
        .values("product_name_snapshot", "sku_snapshot")
        .annotate(units_sold=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-revenue")[:5]
    )

    low_stock_variants = list(
        ProductVariant.objects.select_related("product")
        .filter(
            is_active=True,
            product__is_active=True,
            stock_qty__lte=F("low_stock_threshold"),
        )
        .order_by("stock_qty", "sku")[:10]
    )

    pending_returns = ReturnRequest.objects.filter(status=ReturnRequest.Status.REQUESTED).count()

    return {
        "date_from": date_from.isoformat(),
        "date_to": date_to.isoformat(),
        "kpis": {
            "gross_sales": str(gross_sales),
            "refunded_amount": str(refunded_returns),
            "net_sales": str(net_sales),
            "valid_order_count": valid_order_count,
            "total_order_count": sum(status_counts.values()),
            "low_stock_count": len(low_stock_variants),
            "pending_returns_count": pending_returns,
        },
        "status_counts": status_counts,
        "sales_series": sales_series,
        "top_products": [
            {
                "product_name": row["product_name_snapshot"],
                "sku": row["sku_snapshot"],
                "units_sold": row["units_sold"] or 0,
                "revenue": str(row["revenue"] or Decimal("0.00")),
            }
            for row in top_products
        ],
        "low_stock": [
            {
                "id": str(v.id),
                "product_name": v.product.name,
                "sku": v.sku,
                "color": v.color,
                "size": v.size,
                "stock_qty": v.stock_qty,
                "low_stock_threshold": v.low_stock_threshold,
            }
            for v in low_stock_variants
        ],
    }


def admin_update_order(request, order_number: str, data: dict) -> Order:
    order = get_object_or_404(Order, order_number=order_number)
    new_status = data.get("status")
    tracking_number = data.get("tracking_number")
    note = (data.get("note") or "").strip()
    changes = {}

    if new_status and new_status != order.status:
        allowed = ALLOWED_ORDER_TRANSITIONS.get(order.status, set())
        if new_status not in allowed:
            raise ValidationError(
                {"status": f"Cannot transition order from '{order.status}' to '{new_status}'."}
            )
        old_status = order.status
        if new_status == Order.Status.CANCELLED:
            cancel_user_order(
                order.user,
                order.order_number,
                reason=note or f"Cancelled by admin ({request.user.email}).",
            )
            order.refresh_from_db()
            changes["status"] = {"from": old_status, "to": new_status}
        else:
            with transaction.atomic():
                update_kwargs = {"status": new_status, "updated_at": timezone.now()}
                if (
                    new_status == Order.Status.DELIVERED
                    and order.payment_method == Order.PaymentMethod.COD
                ):
                    update_kwargs["payment_status"] = Order.PaymentStatus.PAID
                    changes["payment_status"] = {"from": order.payment_status, "to": "paid"}

                updated = Order.objects.filter(pk=order.pk, status=old_status).update(
                    **update_kwargs
                )
                if updated != 1:
                    raise ValidationError({"status": "Order status changed concurrently."})

                OrderStatusHistory.objects.create(
                    order=order,
                    status=new_status,
                    note=(note or f"Status updated to {new_status} by admin.")[:255],
                    changed_by=request.user,
                )
                changes["status"] = {"from": old_status, "to": new_status}

    if tracking_number is not None and tracking_number != order.tracking_number:
        old_tracking = order.tracking_number
        Order.objects.filter(pk=order.pk).update(
            tracking_number=tracking_number.strip(),
            updated_at=timezone.now(),
        )
        changes["tracking_number"] = {"from": old_tracking, "to": tracking_number.strip()}

    if changes:
        record_audit_log(
            request,
            action="order.update",
            target_type="order",
            target_id=order.order_number,
            changes=changes,
        )

    return (
        Order.objects.select_related("user")
        .prefetch_related("items", "status_history__changed_by")
        .get(pk=order.pk)
    )


def admin_update_return(request, return_id, data: dict) -> ReturnRequest:
    ret = get_object_or_404(
        ReturnRequest.objects.select_related("order", "order_item", "user"),
        pk=return_id,
    )
    new_status = data["status"]
    condition = (data.get("condition") or "").strip()
    admin_note = (data.get("admin_note") or "").strip()
    old_status = ret.status

    allowed = ALLOWED_RETURN_TRANSITIONS.get(old_status, set())
    if new_status not in allowed:
        raise ValidationError(
            {"status": f"Cannot transition return from '{old_status}' to '{new_status}'."}
        )

    changes = {"status": {"from": old_status, "to": new_status}}
    now = timezone.now()

    with transaction.atomic():
        if new_status == ReturnRequest.Status.RECEIVED:
            if condition not in (ReturnRequest.Condition.GOOD, ReturnRequest.Condition.DAMAGED):
                raise ValidationError(
                    {"condition": "Select 'good' or 'damaged' when marking a return received."}
                )
            should_restock = condition == ReturnRequest.Condition.GOOD
            updated = ReturnRequest.objects.filter(
                pk=ret.pk,
                status=ReturnRequest.Status.APPROVED,
            ).update(
                status=new_status,
                condition=condition,
                restocked=should_restock,
                admin_note=admin_note,
                updated_at=now,
            )
            if updated != 1:
                raise ValidationError({"status": "Return request was already updated."})
            if should_restock and ret.order_item.variant_id is not None:
                ProductVariant.objects.filter(pk=ret.order_item.variant_id).update(
                    stock_qty=F("stock_qty") + ret.quantity
                )
                changes["restocked"] = ret.quantity
            changes["condition"] = condition

        elif new_status == ReturnRequest.Status.REFUNDED:
            order = ret.order
            already_refunded = ReturnRequest.objects.filter(
                order=order,
                status=ReturnRequest.Status.REFUNDED,
            ).aggregate(total=Coalesce(Sum("refund_amount"), Decimal("0.00")))["total"] or Decimal(
                "0.00"
            )
            remaining_paid = max(Decimal("0.00"), order.total_amount - already_refunded)
            default_item_amount = min(
                ret.order_item.unit_price * ret.quantity,
                remaining_paid,
            )
            refund_amount = data.get("refund_amount", default_item_amount)
            if refund_amount <= Decimal("0.00") or refund_amount > remaining_paid:
                raise ValidationError(
                    {
                        "refund_amount": (
                            f"Refund cannot exceed remaining paid amount (₹{remaining_paid:.2f})."
                        )
                    }
                )

            # Claim refund status conditionally so a double click cannot refund twice.
            updated = ReturnRequest.objects.filter(
                pk=ret.pk,
                status=ReturnRequest.Status.RECEIVED,
            ).update(
                status=ReturnRequest.Status.REFUNDED,
                refund_amount=refund_amount,
                admin_note=admin_note,
                updated_at=now,
            )
            if updated != 1:
                raise ValidationError({"status": "Return request was already refunded."})

            refund_id = "manual_cod_refund"
            if order.payment_method == Order.PaymentMethod.RAZORPAY:
                paid_payment = Payment.objects.filter(
                    order=order,
                    status=Payment.Status.PAID,
                ).first()
                if paid_payment is not None and paid_payment.provider_payment_id:
                    resp = _call_razorpay_refund(
                        paid_payment.provider_payment_id,
                        int(refund_amount * 100),
                        {"return_id": str(ret.id), "reason": admin_note or ret.reason},
                    )
                    refund_id = resp.get("id") or "rzp_return_refund"
            ReturnRequest.objects.filter(pk=ret.pk).update(refund_id=refund_id)
            if already_refunded + refund_amount >= order.total_amount:
                Order.objects.filter(pk=order.pk).update(
                    payment_status=Order.PaymentStatus.REFUNDED,
                    updated_at=now,
                )
            changes["refund_amount"] = str(refund_amount)
            changes["refund_id"] = refund_id

        else:
            updated = ReturnRequest.objects.filter(
                pk=ret.pk,
                status=old_status,
            ).update(
                status=new_status,
                admin_note=admin_note,
                updated_at=now,
            )
            if updated != 1:
                raise ValidationError({"status": "Return request was already updated."})

        ReturnStatusHistory.objects.create(
            return_request=ret,
            status=new_status,
            note=(admin_note or f"Marked {new_status} by admin.")[:300],
            changed_by=request.user,
        )

    record_audit_log(
        request,
        action="return.update",
        target_type="return_request",
        target_id=str(ret.id),
        changes=changes,
    )

    return (
        ReturnRequest.objects.select_related("order", "order_item", "user")
        .prefetch_related("status_history__changed_by")
        .get(pk=ret.pk)
    )
