import secrets
from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Address
from apps.cart.models import Cart, CartItem
from apps.cart.services import (
    calculate_shipping_fee,
    get_cart_items_queryset,
)
from apps.catalog.models import ProductVariant

from .models import Coupon, Order, OrderItem, OrderStatusHistory

CANCELLABLE_STATUSES = {
    Order.Status.PENDING,
    Order.Status.CONFIRMED,
    Order.Status.PACKED,
}


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_order_number() -> str:
    date_part = timezone.now().strftime("%Y%m%d")
    random_part = secrets.token_hex(3).upper()
    return f"KM-{date_part}-{random_part}"


def validate_coupon_for_subtotal(coupon_code: str, subtotal: Decimal) -> Coupon:
    normalized = coupon_code.strip().upper()
    now = timezone.now()
    coupon = Coupon.objects.filter(code=normalized).first()
    if coupon is None or not coupon.is_active:
        raise ValidationError({"coupon_code": "Coupon code is invalid."})
    if coupon.starts_at > now:
        raise ValidationError({"coupon_code": "This coupon is not active yet."})
    if coupon.expires_at <= now:
        raise ValidationError({"coupon_code": "This coupon has expired."})
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise ValidationError({"coupon_code": "This coupon usage limit has been reached."})
    if subtotal < coupon.min_order_amount:
        raise ValidationError(
            {"coupon_code": f"Minimum order of ₹{coupon.min_order_amount} required."}
        )
    return coupon


def compute_discount(coupon: Coupon | None, subtotal: Decimal) -> Decimal:
    if coupon is None or subtotal <= Decimal("0.00"):
        return Decimal("0.00")
    if coupon.discount_type == Coupon.DiscountType.PERCENT:
        discount = quantize_money(subtotal * coupon.discount_value / Decimal("100"))
        if coupon.max_discount_amount is not None:
            discount = min(discount, coupon.max_discount_amount)
    else:
        discount = coupon.discount_value
    return quantize_money(min(discount, subtotal))


def _is_sellable_item(item: CartItem) -> bool:
    variant = item.variant
    product = variant.product
    brand_ok = product.brand is None or product.brand.is_active
    return variant.is_active and product.is_active and product.category.is_active and brand_ok


def calculate_checkout_totals(user, coupon_code: str = "") -> dict:
    cart = Cart.objects.filter(user=user).first()
    if cart is None:
        raise ValidationError({"cart": "Your cart is empty."})

    items = list(get_cart_items_queryset(cart))
    if not items:
        raise ValidationError({"cart": "Your cart is empty."})

    subtotal = Decimal("0.00")
    for item in items:
        if not _is_sellable_item(item):
            raise ValidationError({"cart": f"{item.variant.product.name} is no longer available."})
        if item.quantity > item.variant.stock_qty:
            raise ValidationError(
                {"cart": f"Only {item.variant.stock_qty} left for {item.variant.product.name}."}
            )
        subtotal += item.variant.price * item.quantity

    subtotal = quantize_money(subtotal)
    coupon = None
    if coupon_code and coupon_code.strip():
        coupon = validate_coupon_for_subtotal(coupon_code, subtotal)

    discount_amount = compute_discount(coupon, subtotal)
    discounted_subtotal = subtotal - discount_amount
    shipping_fee = calculate_shipping_fee(discounted_subtotal)
    tax_amount = Decimal("0.00")
    total_amount = quantize_money(
        max(Decimal("0.00"), discounted_subtotal + shipping_fee + tax_amount)
    )

    return {
        "cart": cart,
        "items": items,
        "coupon": coupon,
        "subtotal": subtotal,
        "discount_amount": discount_amount,
        "shipping_fee": shipping_fee,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
    }


def serialize_preview(totals: dict) -> dict:
    from apps.cart.services import get_shipping_config

    threshold, _fee = get_shipping_config()
    coupon = totals["coupon"]
    return {
        "subtotal": str(totals["subtotal"]),
        "discount_amount": str(totals["discount_amount"]),
        "shipping_fee": str(totals["shipping_fee"]),
        "tax_amount": str(totals["tax_amount"]),
        "total_amount": str(totals["total_amount"]),
        "free_shipping_threshold": str(threshold),
        "coupon_code": coupon.code if coupon else "",
        "item_count": sum(item.quantity for item in totals["items"]),
    }


def _address_snapshot(address: Address) -> dict:
    return {
        "label": address.label,
        "recipient_name": address.recipient_name,
        "phone": address.phone,
        "line1": address.line1,
        "line2": address.line2,
        "city": address.city,
        "state": address.state,
        "postal_code": address.postal_code,
        "country": address.country,
    }


def _get_existing_order_for_key(user, idempotency_key: str) -> Order | None:
    return (
        Order.objects.filter(user=user, idempotency_key=idempotency_key)
        .prefetch_related("items", "status_history")
        .first()
    )


def place_cod_order(
    user,
    *,
    address_id,
    idempotency_key: str,
    coupon_code: str = "",
) -> tuple[Order, bool]:
    existing = _get_existing_order_for_key(user, idempotency_key)
    if existing is not None:
        return existing, False

    address = get_object_or_404(Address, pk=address_id, user=user)
    now = timezone.now()

    try:
        with transaction.atomic():
            existing = _get_existing_order_for_key(user, idempotency_key)
            if existing is not None:
                return existing, False

            totals = calculate_checkout_totals(user, coupon_code=coupon_code)
            items = sorted(totals["items"], key=lambda row: str(row.variant_id))
            coupon = totals["coupon"]

            # Conditional F() updates prevent overselling on SQLite
            # because select_for_update is a no-op there.
            for item in items:
                updated = ProductVariant.objects.filter(
                    pk=item.variant_id,
                    is_active=True,
                    stock_qty__gte=item.quantity,
                ).update(stock_qty=F("stock_qty") - item.quantity)
                if updated != 1:
                    raise ValidationError(
                        {"cart": f"Insufficient stock for {item.variant.product.name}."}
                    )

            if coupon is not None:
                coupon_filter = Q(
                    pk=coupon.pk,
                    is_active=True,
                    starts_at__lte=now,
                    expires_at__gt=now,
                )
                if coupon.usage_limit is not None:
                    coupon_filter &= Q(used_count__lt=coupon.usage_limit)
                coupon_updated = Coupon.objects.filter(coupon_filter).update(
                    used_count=F("used_count") + 1
                )
                if coupon_updated != 1:
                    raise ValidationError({"coupon_code": "This coupon is no longer available."})

            order = Order.objects.create(
                order_number=generate_order_number(),
                user=user,
                coupon=coupon,
                coupon_code_snapshot=coupon.code if coupon else "",
                idempotency_key=idempotency_key,
                shipping_address_snapshot=_address_snapshot(address),
                status=Order.Status.CONFIRMED,
                payment_method=Order.PaymentMethod.COD,
                payment_status=Order.PaymentStatus.PENDING,
                subtotal=totals["subtotal"],
                discount_amount=totals["discount_amount"],
                shipping_fee=totals["shipping_fee"],
                tax_amount=totals["tax_amount"],
                total_amount=totals["total_amount"],
            )

            order_items = []
            for item in totals["items"]:
                variant = item.variant
                label = " / ".join(part for part in (variant.color, variant.size) if part)
                line_total = quantize_money(variant.price * item.quantity)
                order_items.append(
                    OrderItem(
                        order=order,
                        variant=variant,
                        product_name_snapshot=variant.product.name,
                        variant_label_snapshot=label,
                        sku_snapshot=variant.sku,
                        unit_price=variant.price,
                        quantity=item.quantity,
                        line_total=line_total,
                    )
                )
            OrderItem.objects.bulk_create(order_items)

            OrderStatusHistory.objects.create(
                order=order,
                status=Order.Status.CONFIRMED,
                note="Order placed with Cash on Delivery.",
                changed_by=user,
            )

            CartItem.objects.filter(cart=totals["cart"]).delete()
    except IntegrityError:
        existing = _get_existing_order_for_key(user, idempotency_key)
        if existing is not None:
            return existing, False
        raise

    return get_user_order_detail(user, order.order_number), True


def get_user_orders_queryset(user):
    return (
        Order.objects.filter(user=user)
        .annotate(item_count=Coalesce(Sum("items__quantity"), 0))
        .order_by("-created_at")
    )


def get_user_order_detail(user, order_number: str) -> Order:
    return get_object_or_404(
        Order.objects.filter(user=user).prefetch_related(
            "items",
            "status_history",
            "payments",
            "return_requests__status_history",
        ),
        order_number=order_number,
    )


def cancel_user_order(user, order_number: str, reason: str = "") -> Order:
    order = get_object_or_404(Order, order_number=order_number, user=user)
    now = timezone.now()

    with transaction.atomic():
        # Conditional status transition ensures stock and coupon usage are restored exactly once.
        updated = Order.objects.filter(
            pk=order.pk,
            user=user,
            status__in=CANCELLABLE_STATUSES,
        ).update(
            status=Order.Status.CANCELLED,
            cancelled_at=now,
            updated_at=now,
        )
        if updated != 1:
            raise ValidationError({"status": "This order can no longer be cancelled."})

        items = list(OrderItem.objects.filter(order=order))
        for item in items:
            if item.variant_id is not None:
                ProductVariant.objects.filter(pk=item.variant_id).update(
                    stock_qty=F("stock_qty") + item.quantity
                )

        if order.coupon_id is not None:
            Coupon.objects.filter(pk=order.coupon_id, used_count__gt=0).update(
                used_count=F("used_count") - 1
            )

        note = reason.strip() if reason else "Cancelled by customer."
        OrderStatusHistory.objects.create(
            order=order,
            status=Order.Status.CANCELLED,
            note=note[:255],
            changed_by=user,
        )

    if order.payment_method == Order.PaymentMethod.RAZORPAY:
        from .models import Payment
        from .payments import process_refund_for_payment

        paid_payment = Payment.objects.filter(
            order=order,
            status=Payment.Status.PAID,
            refund_id="",
        ).first()
        if paid_payment is not None:
            process_refund_for_payment(
                paid_payment,
                note="Order cancelled; automatic test refund",
                changed_by=user,
            )

    return get_user_order_detail(user, order_number)
