from django.utils import timezone
from rest_framework import serializers

from .models import Order, OrderItem, OrderStatusHistory, ReturnRequest, ReturnStatusHistory


class CheckoutPreviewSerializer(serializers.Serializer):
    coupon_code = serializers.CharField(max_length=40, required=False, allow_blank=True)


class PlaceOrderSerializer(serializers.Serializer):
    address_id = serializers.UUIDField()
    coupon_code = serializers.CharField(max_length=40, required=False, allow_blank=True)
    idempotency_key = serializers.CharField(max_length=64)
    payment_method = serializers.ChoiceField(
        choices=Order.PaymentMethod.choices,
        default=Order.PaymentMethod.COD,
    )

    def validate_idempotency_key(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 8:
            raise serializers.ValidationError("A valid idempotency key is required.")
        return cleaned


class CancelOrderSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True)


class RazorpayVerifySerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=100)
    razorpay_payment_id = serializers.CharField(max_length=100)
    razorpay_signature = serializers.CharField(max_length=256)


class RazorpayFailSerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=100)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)


class ReturnRequestCreateSerializer(serializers.Serializer):
    order_item_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=50)
    reason = serializers.CharField(max_length=300)

    def validate_reason(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Please provide a reason for the return.")
        return cleaned


class ReturnStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ReturnStatusHistory
        fields = ["id", "status", "note", "created_at"]


class ReturnRequestSerializer(serializers.ModelSerializer):
    status_history = ReturnStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = ReturnRequest
        fields = [
            "id",
            "order_item_id",
            "quantity",
            "reason",
            "status",
            "admin_note",
            "status_history",
            "created_at",
        ]


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            "id",
            "variant_id",
            "product_name_snapshot",
            "variant_label_snapshot",
            "sku_snapshot",
            "unit_price",
            "quantity",
            "line_total",
        ]


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["id", "status", "note", "created_at"]


class OrderListSerializer(serializers.ModelSerializer):
    item_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "status",
            "payment_method",
            "payment_status",
            "subtotal",
            "discount_amount",
            "shipping_fee",
            "total_amount",
            "coupon_code_snapshot",
            "item_count",
            "created_at",
        ]


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)
    return_requests = ReturnRequestSerializer(many=True, read_only=True)
    can_cancel = serializers.SerializerMethodField()
    can_retry_payment = serializers.SerializerMethodField()
    refund_id = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "status",
            "payment_method",
            "payment_status",
            "subtotal",
            "discount_amount",
            "shipping_fee",
            "tax_amount",
            "total_amount",
            "coupon_code_snapshot",
            "shipping_address_snapshot",
            "tracking_number",
            "payment_expires_at",
            "cancelled_at",
            "can_cancel",
            "can_retry_payment",
            "refund_id",
            "items",
            "status_history",
            "return_requests",
            "created_at",
        ]

    def get_can_cancel(self, obj: Order) -> bool:
        return obj.status in {
            Order.Status.PENDING,
            Order.Status.CONFIRMED,
            Order.Status.PACKED,
        }

    def get_can_retry_payment(self, obj: Order) -> bool:
        if obj.payment_method != Order.PaymentMethod.RAZORPAY:
            return False
        if obj.status != Order.Status.PENDING or obj.payment_status == Order.PaymentStatus.PAID:
            return False
        return bool(obj.payment_expires_at and obj.payment_expires_at > timezone.now())

    def get_refund_id(self, obj: Order) -> str:
        for payment in obj.payments.all():
            if payment.refund_id and payment.refund_id != "pending_refund":
                return payment.refund_id
        return ""
