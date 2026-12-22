from django.contrib import admin

from .models import AuditLog, Banner, SiteSetting


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ["title", "sort_order", "is_active", "starts_at", "expires_at"]
    list_filter = ["is_active"]


@admin.register(SiteSetting)
class SiteSettingAdmin(admin.ModelAdmin):
    list_display = ["store_name", "shipping_fee", "free_shipping_threshold", "return_window_days"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "target_type", "target_id", "ip_address"]
    list_filter = ["target_type", "action"]
    search_fields = ["target_id", "actor__email", "action"]
