from decimal import Decimal
from urllib.parse import urlparse

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from .models import Banner, SiteSetting

SITE_SETTINGS_CACHE_KEY = "site_settings_singleton_v1"
SITE_SETTINGS_CACHE_TTL = 60


def get_site_settings() -> SiteSetting:
    cached = cache.get(SITE_SETTINGS_CACHE_KEY)
    if cached is not None:
        return cached
    setting, _ = SiteSetting.objects.get_or_create(
        key="default",
        defaults={
            "store_name": "Kora Market",
            "contact_email": "support@koramarket.local",
            "shipping_fee": Decimal("99.00"),
            "free_shipping_threshold": Decimal("1999.00"),
            "return_window_days": getattr(settings, "RETURN_WINDOW_DAYS", 14),
        },
    )
    cache.set(SITE_SETTINGS_CACHE_KEY, setting, SITE_SETTINGS_CACHE_TTL)
    return setting


def invalidate_site_settings_cache() -> None:
    cache.delete(SITE_SETTINGS_CACHE_KEY)


def get_public_site_settings_dict() -> dict:
    setting = get_site_settings()
    return {
        "store_name": setting.store_name,
        "contact_email": setting.contact_email,
        "contact_phone": setting.contact_phone,
        "shipping_fee": str(setting.shipping_fee),
        "free_shipping_threshold": str(setting.free_shipping_threshold),
        "return_window_days": setting.return_window_days,
    }


def get_active_banners():
    now = timezone.now()
    return (
        Banner.objects.filter(is_active=True)
        .filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        .order_by("sort_order", "-created_at")
    )


def validate_banner_link_url(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        return ""
    if cleaned.startswith("/") and not cleaned.startswith("//"):
        return cleaned
    parsed = urlparse(cleaned)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return cleaned
    raise ValidationError(
        "Link URL must be a relative path (starting with /) or an http/https URL."
    )
