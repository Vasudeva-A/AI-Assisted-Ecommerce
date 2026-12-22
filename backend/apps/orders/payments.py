import hashlib
import hmac
from datetime import timedelta

import requests
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Address
from apps.cart.models import CartItem
from apps.catalog.models import ProductVariant

from .models import Coupon, Order, OrderItem, OrderStatusHistory, Payment
from .services import (
    _address_snapshot,
    _get_existing_order_for_key,
    calculate_checkout_totals,
    generate_order_number,
    get_user_order_detail,
    quantize_money,
)

RAZORPAY_API_BASE = "https://api.razorpay.com/v1"


def is_razorpay_enabled() -> bool:
    key_id = settings.RAZORPAY_KEY_ID
    key_secret = settings.RAZORPAY_KEY_SECRET
    if not key_id or not key_secret:
        return False
    # Never permit live keys in this project build.
    if not key_id.startswith("rzp_test_"):
        raise ImproperlyConfigured("Only Razorpay test keys (rzp_test_...) are allowed.")
    return True


def require_razorpay_test_mode() -> tuple[str, str]:
    if not is_razorpay_enabled():
        raise ValidationError({"payment_method": "Online payment is not configured."})
    return settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET


def verify_razorpay_payment_signature(
    provider_order_id: str,
    provider_payment_id: str,
    signature: str,
) -> bool:
    if not signature or not settings.RAZORPAY_KEY_SECRET:
        return False
    payload = f"{provider_order_id}|{provider_payment_id}".encode()
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_razorpay_webhook_signature(raw_body: bytes, signature: str) -> bool:
    secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not signature or not secret:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def _call_razorpay_create_order(amount_paise: int, receipt: str) -> dict:
    key_id, key_secret = require_razorpay_test_mode()
    response = requests.post(
        f"{RAZORPAY_API_BASE}/orders",
        auth=(key_id, key_secret),
        json={
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt,
        },
        timeout=15,
    )
    if response.status_code not in (200, 201):
        raise ValidationError({"payment_method": "Could not create Razorpay payment order."})
    return response.json()


def _call_razorpay_refund(provider_payment_id: str, amount_paise: int, notes: dict) -> dict:
    key_id, key_secret = require_razorpay_test_mode()
    response = requests.post(
        f"{RAZORPAY_API_BASE}/payments/{provider_payment_id}/refund",
        auth=(key_id, key_secret),
        json={"amount": amount_paise, "notes": notes},
        timeout=15,
    )
    if response.status_code not in (200, 201):
        raise ValidationError({"payment": "Could not process test refund with Razorpay."})
    return response.json()


def build_razorpay_checkout_config(order: Order, payment: Payment, user) -> dict:
    return {
        "key": settings.RAZORPAY_KEY_ID,
        "amount": int(order.total_amount * 100),
        "currency": payment.currency,
        "name": "Kora Market",
        "description": f"Order {order.order_number} (Test Mode)",
        "order_id": payment.provider_order_id,
        "prefill": {
            "name": user.full_name,
            "email": user.email,
            "contact": user.phone or "",
        },
    }


def create_razorpay_checkout_order(
    user,
    *,
    address_id,
    idempotency_key: str,
    coupon_code: str = "",
) -> tuple[Order, dict, bool]:
    require_razorpay_test_mode()
    existing = _get_existing_order_for_key(user, idempotency_key)
    if existing is not None:
        payment = existing.payments.order_by("-created_at").first()
        config = (
            build_razorpay_checkout_config(existing, payment, user) if payment is not None else {}
        )
        return existing, config, False

    address = get_object_or_404(Address, pk=address_id, user=user)
    now = timezone.now()
    expires_at = now + timedelta(minutes=settings.PAYMENT_RESERVATION_TTL_MINUTES)

    try:
        with transaction.atomic():
            existing = _get_existing_order_for_key(user, idempotency_key)
            if existing is not None:
                payment = existing.payments.order_by("-created_at").first()
                config = (
                    build_razorpay_checkout_config(existing, payment, user)
                    if payment is not None
                    else {}
                )
                return existing, config, False

            totals = calculate_checkout_totals(user, coupon_code=coupon_code)
            items = sorted(totals["items"], key=lambda row: str(row.variant_id))
            coupon = totals["coupon"]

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
                if Coupon.objects.filter(coupon_filter).update(used_count=F("used_count") + 1) != 1:
                    raise ValidationError({"coupon_code": "This coupon is no longer available."})

            order_number = generate_order_number()
            amount_paise = int(totals["total_amount"] * 100)
            rzp_order = _call_razorpay_create_order(amount_paise, order_number)
            provider_order_id = rzp_order.get("id")
            if not provider_order_id:
                raise ValidationError({"payment_method": "Razorpay did not return an order ID."})

            order = Order.objects.create(
                order_number=order_number,
                user=user,
                coupon=coupon,
                coupon_code_snapshot=coupon.code if coupon else "",
                idempotency_key=idempotency_key,
                shipping_address_snapshot=_address_snapshot(address),
                status=Order.Status.PENDING,
                payment_method=Order.PaymentMethod.RAZORPAY,
                payment_status=Order.PaymentStatus.PENDING,
                subtotal=totals["subtotal"],
                discount_amount=totals["discount_amount"],
                shipping_fee=totals["shipping_fee"],
                tax_amount=totals["tax_amount"],
                total_amount=totals["total_amount"],
                payment_expires_at=expires_at,
            )

            order_items = []
            for item in totals["items"]:
                variant = item.variant
                label = " / ".join(part for part in (variant.color, variant.size) if part)
                order_items.append(
                    OrderItem(
                        order=order,
                        variant=variant,
                        product_name_snapshot=variant.product.name,
                        variant_label_snapshot=label,
                        sku_snapshot=variant.sku,
                        unit_price=variant.price,
                        quantity=item.quantity,
                        line_total=quantize_money(variant.price * item.quantity),
                    )
                )
            OrderItem.objects.bulk_create(order_items)

            payment = Payment.objects.create(
                order=order,
                provider=Order.PaymentMethod.RAZORPAY,
                provider_order_id=provider_order_id,
                amount=totals["total_amount"],
                currency="INR",
                status=Payment.Status.CREATED,
            )

            OrderStatusHistory.objects.create(
                order=order,
                status=Order.Status.PENDING,
                note="Awaiting Razorpay test payment.",
                changed_by=user,
            )
            CartItem.objects.filter(cart=totals["cart"]).delete()
    except IntegrityError:
        existing = _get_existing_order_for_key(user, idempotency_key)
        if existing is not None:
            payment = existing.payments.order_by("-created_at").first()
            config = (
                build_razorpay_checkout_config(existing, payment, user)
                if payment is not None
                else {}
            )
            return existing, config, False
        raise

    config = build_razorpay_checkout_config(order, payment, user)
    return get_user_order_detail(user, order.order_number), config, True


def retry_razorpay_payment(user, order_number: str) -> dict:
    require_razorpay_test_mode()
    order = get_object_or_404(Order, order_number=order_number, user=user)
    if order.payment_method != Order.PaymentMethod.RAZORPAY:
        raise ValidationError({"payment_method": "This order does not use Razorpay."})
    if order.status != Order.Status.PENDING or order.payment_status == Order.PaymentStatus.PAID:
        raise ValidationError({"status": "Payment cannot be retried for this order."})
    if order.payment_expires_at and order.payment_expires_at <= timezone.now():
        raise ValidationError({"status": "Payment window expired. Please place a new order."})

    rzp_order = _call_razorpay_create_order(int(order.total_amount * 100), order.order_number)
    provider_order_id = rzp_order.get("id")
    if not provider_order_id:
        raise ValidationError({"payment_method": "Razorpay did not return an order ID."})

    payment = Payment.objects.create(
        order=order,
        provider=Order.PaymentMethod.RAZORPAY,
        provider_order_id=provider_order_id,
        amount=order.total_amount,
        currency="INR",
        status=Payment.Status.CREATED,
    )
    return build_razorpay_checkout_config(order, payment, user)


def mark_razorpay_payment_failed(user, provider_order_id: str, reason: str = "") -> Order:
    payment = get_object_or_404(
        Payment.objects.select_related("order"),
        provider_order_id=provider_order_id,
        order__user=user,
    )
    if payment.status == Payment.Status.CREATED:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = (reason or "Payment failed or closed by user.")[:255]
        payment.save(update_fields=["status", "failure_reason", "updated_at"])
        Order.objects.filter(
            pk=payment.order_id,
            status=Order.Status.PENDING,
            payment_status=Order.PaymentStatus.PENDING,
        ).update(payment_status=Order.PaymentStatus.FAILED, updated_at=timezone.now())
    return get_user_order_detail(user, payment.order.order_number)


def process_refund_for_payment(payment: Payment, note: str, changed_by=None) -> bool:
    if not payment.provider_payment_id or payment.refund_id:
        return False

    # Claim the refund transition atomically so duplicate calls never trigger two refunds.
    claimed = Payment.objects.filter(
        pk=payment.pk,
        status=Payment.Status.PAID,
        refund_id="",
    ).update(refund_id="pending_refund", updated_at=timezone.now())
    if claimed != 1:
        return False

    try:
        refund = _call_razorpay_refund(
            payment.provider_payment_id,
            int(payment.amount * 100),
            {"reason": note[:200], "order_id": str(payment.order_id)},
        )
        refund_id = refund.get("id") or "refunded_test"
    except Exception:
        Payment.objects.filter(pk=payment.pk, refund_id="pending_refund").update(
            refund_id="",
            updated_at=timezone.now(),
        )
        raise

    Payment.objects.filter(pk=payment.pk).update(
        status=Payment.Status.REFUNDED,
        refund_id=refund_id,
        updated_at=timezone.now(),
    )
    Order.objects.filter(pk=payment.order_id).update(
        payment_status=Order.PaymentStatus.REFUNDED,
        updated_at=timezone.now(),
    )
    OrderStatusHistory.objects.create(
        order_id=payment.order_id,
        status=Order.Status.CANCELLED,
        note=f"{note} (Test refund {refund_id})."[:255],
        changed_by=changed_by,
    )
    return True


def mark_order_paid_once(
    provider_order_id: str,
    provider_payment_id: str,
    *,
    source: str,
    raw_meta: dict | None = None,
) -> tuple[Order, bool]:
    now = timezone.now()
    late_payment = False

    with transaction.atomic():
        payment = (
            Payment.objects.select_related("order")
            .filter(provider_order_id=provider_order_id)
            .first()
        )
        if payment is None:
            raise ValidationError({"razorpay_order_id": "Unknown payment order."})

        if payment.status in (Payment.Status.PAID, Payment.Status.REFUNDED):
            return payment.order, False

        order = payment.order
        if order.status == Order.Status.CANCELLED:
            late_payment = True
            Payment.objects.filter(pk=payment.pk).update(
                provider_payment_id=provider_payment_id,
                signature_verified=True,
                status=Payment.Status.PAID,
                raw_meta=raw_meta or {"source": source, "late_payment": True},
                updated_at=now,
            )
            OrderStatusHistory.objects.create(
                order=order,
                status=Order.Status.CANCELLED,
                note=f"Late payment received via {source} after cancellation.",
            )
            payment.provider_payment_id = provider_payment_id
            payment.status = Payment.Status.PAID
        else:
            updated = Order.objects.filter(
                pk=order.pk,
                status=Order.Status.PENDING,
                payment_status__in=(Order.PaymentStatus.PENDING, Order.PaymentStatus.FAILED),
            ).update(
                status=Order.Status.CONFIRMED,
                payment_status=Order.PaymentStatus.PAID,
                updated_at=now,
            )
            if updated != 1:
                return order, False

            Payment.objects.filter(pk=payment.pk).update(
                provider_payment_id=provider_payment_id,
                signature_verified=True,
                status=Payment.Status.PAID,
                raw_meta=raw_meta or {"source": source},
                updated_at=now,
            )
            OrderStatusHistory.objects.create(
                order=order,
                status=Order.Status.CONFIRMED,
                note=f"Payment verified via {source}.",
            )

    if late_payment:
        process_refund_for_payment(
            payment,
            note="Automatic refund for payment received after cancellation",
        )
        return Order.objects.get(pk=payment.order_id), False

    return Order.objects.get(pk=payment.order_id), True


def release_expired_orders_now() -> int:
    from .services import cancel_user_order

    now = timezone.now()
    expired = list(
        Order.objects.filter(
            payment_method=Order.PaymentMethod.RAZORPAY,
            status=Order.Status.PENDING,
            payment_status__in=(Order.PaymentStatus.PENDING, Order.PaymentStatus.FAILED),
            payment_expires_at__lte=now,
        ).select_related("user")
    )
    released = 0
    for order in expired:
        try:
            cancel_user_order(
                order.user,
                order.order_number,
                reason="Payment window expired; stock reservation released.",
            )
            Payment.objects.filter(order=order, status=Payment.Status.CREATED).update(
                status=Payment.Status.FAILED,
                failure_reason="Payment timed out.",
                updated_at=now,
            )
            released += 1
        except Exception:
            continue
    return released


def maybe_release_expired_orders(min_interval_seconds: int = 60) -> int:
    from django.core.cache import cache

    # Run at most once per interval per cache so no system scheduler is required.
    if not cache.add("expired_orders_release_lock", "1", timeout=min_interval_seconds):
        return 0
    return release_expired_orders_now()
