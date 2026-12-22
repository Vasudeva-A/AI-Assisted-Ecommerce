import uuid
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


def banner_image_path(_instance, filename: str) -> str:
    ext = Path(filename).suffix.lower() or ".png"
    return f"banners/{uuid.uuid4().hex}{ext}"


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=60)
    target_id = models.CharField(max_length=64, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.CharField(max_length=45, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["created_at"], name="audit_logs_created_at_idx"),
            models.Index(fields=["target_type", "target_id"], name="audit_logs_target_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.action} ({self.target_type}:{self.target_id})"


class Banner(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=240, blank=True)
    image = models.ImageField(upload_to=banner_image_path)
    link_url = models.CharField(max_length=300, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    starts_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "banners"
        ordering = ["sort_order", "-created_at"]
        indexes = [
            models.Index(fields=["is_active", "sort_order"], name="banners_active_sort_idx"),
        ]

    def __str__(self) -> str:
        return self.title


class SiteSetting(models.Model):
    key = models.CharField(max_length=32, primary_key=True, default="default")
    store_name = models.CharField(max_length=120, default="Kora Market")
    contact_email = models.EmailField(
        max_length=254, blank=True, default="support@koramarket.local"
    )
    contact_phone = models.CharField(max_length=30, blank=True, default="")
    shipping_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("99.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    free_shipping_threshold = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("1999.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    return_window_days = models.PositiveIntegerField(default=14)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "site_settings"

    def __str__(self) -> str:
        return self.store_name
