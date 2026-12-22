from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Order, OrderItem, OrderStatusHistory, ReturnRequest, ReturnStatusHistory


def get_delivered_at(order: Order):
    entry = (
        OrderStatusHistory.objects.filter(order=order, status=Order.Status.DELIVERED)
        .order_by("-created_at")
        .first()
    )
    return entry.created_at if entry is not None else order.updated_at


def create_return_request(
    user,
    order_number: str,
    *,
    order_item_id,
    quantity: int,
    reason: str,
) -> ReturnRequest:
    order = get_object_or_404(Order, order_number=order_number, user=user)
    if order.status != Order.Status.DELIVERED:
        raise ValidationError({"status": "Returns are only allowed for delivered orders."})

    from apps.dashboard.settings_service import get_site_settings

    return_window_days = get_site_settings().return_window_days
    delivered_at = get_delivered_at(order)
    deadline = delivered_at + timedelta(days=return_window_days)
    if timezone.now() > deadline:
        raise ValidationError(
            {"status": f"Return window of {return_window_days} days has expired."}
        )

    order_item = get_object_or_404(OrderItem, pk=order_item_id, order=order)

    with transaction.atomic():
        already_claimed = (
            ReturnRequest.objects.filter(order_item=order_item)
            .exclude(status=ReturnRequest.Status.REJECTED)
            .aggregate(total=Coalesce(Sum("quantity"), 0))["total"]
        )
        remaining = order_item.quantity - already_claimed
        if quantity > remaining:
            raise ValidationError({"quantity": f"Only {remaining} item(s) eligible for return."})

        return_request = ReturnRequest.objects.create(
            order=order,
            order_item=order_item,
            user=user,
            quantity=quantity,
            reason=reason.strip(),
            status=ReturnRequest.Status.REQUESTED,
        )
        ReturnStatusHistory.objects.create(
            return_request=return_request,
            status=ReturnRequest.Status.REQUESTED,
            note=reason.strip()[:300],
            changed_by=user,
        )

    return (
        ReturnRequest.objects.select_related("order_item")
        .prefetch_related("status_history")
        .get(pk=return_request.pk)
    )
