import uuid

from django.conf import settings
from django.db import models


class ChatSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="chat_sessions",
    )
    guest_token_hash = models.CharField(max_length=64, blank=True, db_index=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "agent_chat_sessions"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(
                fields=["user", "is_active", "updated_at"],
                name="agent_sess_user_act_idx",
            ),
            models.Index(
                fields=["guest_token_hash", "is_active", "updated_at"],
                name="agent_sess_guest_act_idx",
            ),
        ]

    def __str__(self) -> str:
        owner = self.user_id if self.user_id else "guest"
        return f"ChatSession {self.id} ({owner})"


class ChatMessage(models.Model):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=16, choices=Role.choices)
    content = models.TextField(max_length=8000)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "agent_chat_messages"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["session", "created_at"], name="agent_msg_sess_created_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.role}: {self.content[:40]}"


class PendingAction(models.Model):
    class ActionType(models.TextChoices):
        ADD_TO_CART = "add_to_cart", "Add to Cart"
        CANCEL_ORDER = "cancel_order", "Cancel Order"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        ChatSession, on_delete=models.CASCADE, related_name="pending_actions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pending_agent_actions",
    )
    action_type = models.CharField(max_length=24, choices=ActionType.choices)
    payload = models.JSONField(default=dict)
    summary = models.CharField(max_length=300)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    expires_at = models.DateTimeField()
    executed_at = models.DateTimeField(null=True, blank=True)
    result_summary = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "agent_pending_actions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "status", "expires_at"],
                name="agent_act_user_stat_exp_idx",
            ),
            models.Index(fields=["session", "created_at"], name="agent_act_sess_created_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.action_type} ({self.status})"
