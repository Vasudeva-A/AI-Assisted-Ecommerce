from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.cart.services import add_item_to_cart, get_cart_for_request
from apps.orders.services import cancel_user_order

from .models import PendingAction


def get_action_ttl_minutes() -> int:
    return int(getattr(settings, "AGENT_ACTION_TTL_MINUTES", 10))


def serialize_pending_action(action: PendingAction) -> dict:
    now = timezone.now()
    effective_status = action.status
    if effective_status == PendingAction.Status.PENDING and action.expires_at <= now:
        effective_status = PendingAction.Status.EXPIRED
    return {
        "id": str(action.id),
        "action_type": action.action_type,
        "summary": action.summary,
        "payload": action.payload,
        "status": effective_status,
        "expires_at": action.expires_at.isoformat(),
        "executed_at": action.executed_at.isoformat() if action.executed_at else None,
        "result_summary": action.result_summary,
        "created_at": action.created_at.isoformat(),
    }


def create_pending_action(
    *,
    session,
    user,
    action_type: str,
    payload: dict,
    summary: str,
) -> PendingAction:
    expires_at = timezone.now() + timedelta(minutes=get_action_ttl_minutes())
    return PendingAction.objects.create(
        session=session,
        user=user,
        action_type=action_type,
        payload=payload,
        summary=summary[:300],
        status=PendingAction.Status.PENDING,
        expires_at=expires_at,
    )


def _format_validation_error(exc: ValidationError) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        parts = []
        for value in detail.values():
            if isinstance(value, list) and value:
                parts.append(str(value[0]))
            else:
                parts.append(str(value))
        return " ".join(parts)[:300] or "Action could not be completed."
    if isinstance(detail, list) and detail:
        return str(detail[0])[:300]
    return str(detail)[:300]


def confirm_pending_action(user, action_id) -> PendingAction:
    action = get_object_or_404(PendingAction, pk=action_id, user=user)
    now = timezone.now()

    if action.status == PendingAction.Status.PENDING and action.expires_at <= now:
        PendingAction.objects.filter(
            pk=action.pk, user=user, status=PendingAction.Status.PENDING
        ).update(status=PendingAction.Status.EXPIRED, updated_at=now)
        raise ValidationError({"action": "This proposed action has expired."})

    with transaction.atomic():
        # Claim the action once using a conditional update so retries cannot run twice.
        claimed = PendingAction.objects.filter(
            pk=action.pk,
            user=user,
            status=PendingAction.Status.PENDING,
            expires_at__gt=now,
        ).update(
            status=PendingAction.Status.CONFIRMED,
            executed_at=now,
            updated_at=now,
        )
        if claimed != 1:
            action.refresh_from_db()
            if action.status == PendingAction.Status.CONFIRMED:
                raise ValidationError({"action": "This action has already been confirmed."})
            if action.status == PendingAction.Status.CANCELLED:
                raise ValidationError({"action": "This action was cancelled."})
            if action.status == PendingAction.Status.EXPIRED:
                raise ValidationError({"action": "This proposed action has expired."})
            raise ValidationError({"action": "This action can no longer be confirmed."})

        result_summary = ""
        failed = False
        try:
            with transaction.atomic():
                if action.action_type == PendingAction.ActionType.ADD_TO_CART:
                    variant_id = action.payload.get("variant_id")
                    quantity = int(action.payload.get("quantity", 1))
                    if quantity < 1 or quantity > 20:
                        raise ValidationError({"quantity": "Invalid quantity."})
                    cart = _get_or_create_user_cart(user)
                    item = add_item_to_cart(cart, variant_id, quantity)
                    result_summary = (
                        f"Added {quantity} x {item.variant.product.name} "
                        f"({item.variant.sku}) to your cart."
                    )
                elif action.action_type == PendingAction.ActionType.CANCEL_ORDER:
                    order_number = str(action.payload.get("order_number") or "").strip()
                    reason = str(action.payload.get("reason") or "Cancelled via AI assistant.")
                    order = cancel_user_order(user, order_number, reason=reason)
                    result_summary = f"Order {order.order_number} has been cancelled."
                else:
                    raise ValidationError({"action": "Unsupported action type."})
        except ValidationError as exc:
            failed = True
            result_summary = _format_validation_error(exc)

        final_status = PendingAction.Status.FAILED if failed else PendingAction.Status.CONFIRMED
        PendingAction.objects.filter(pk=action.pk, user=user).update(
            status=final_status,
            result_summary=result_summary[:300],
            updated_at=timezone.now(),
        )

    action.refresh_from_db()
    if action.status == PendingAction.Status.FAILED:
        raise ValidationError({"action": action.result_summary or "Action failed."})
    return action


def _get_or_create_user_cart(user):
    class _UserRequest:
        pass

    req = _UserRequest()
    req.user = user
    req.COOKIES = {}
    cart, _ = get_cart_for_request(req, create=True)
    return cart


def cancel_pending_action(user, action_id) -> PendingAction:
    action = get_object_or_404(PendingAction, pk=action_id, user=user)
    now = timezone.now()
    updated = PendingAction.objects.filter(
        pk=action.pk,
        user=user,
        status=PendingAction.Status.PENDING,
    ).update(
        status=PendingAction.Status.CANCELLED,
        result_summary="Cancelled before execution.",
        updated_at=now,
    )
    if updated != 1:
        action.refresh_from_db()
        raise ValidationError({"action": "This action can no longer be cancelled."})
    action.refresh_from_db()
    return action
