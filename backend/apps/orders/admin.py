from django.contrib import admin

from .models import Coupon, Order, OrderItem, OrderStatusHistory, Payment, ReturnRequest


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["order", "provider", "provider_order_id", "amount", "status", "refund_id"]
    list_filter = ["provider", "status"]


@admin.register(ReturnRequest)
class ReturnRequestAdmin(admin.ModelAdmin):
    list_display = ["order", "order_item", "user", "quantity", "status", "created_at"]
    list_filter = ["status"]


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = [
        "code",
        "discount_type",
        "discount_value",
        "used_count",
        "usage_limit",
        "expires_at",
        "is_active",
    ]
    list_filter = ["discount_type", "is_active"]
    search_fields = ["code"]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        "order_number",
        "user",
        "status",
        "payment_status",
        "total_amount",
        "created_at",
    ]
    list_filter = ["status", "payment_status", "payment_method"]
    search_fields = ["order_number", "user__email"]
    inlines = [OrderItemInline, OrderStatusHistoryInline]
