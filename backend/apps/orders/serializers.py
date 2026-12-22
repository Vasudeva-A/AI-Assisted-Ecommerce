from rest_framework import serializers

from .models import Order, OrderItem, OrderStatusHistory


class CheckoutPreviewSerializer(serializers.Serializer):
    coupon_code = serializers.CharField(max_length=40, required=False, allow_blank=True)


class PlaceOrderSerializer(serializers.Serializer):
    address_id = serializers.UUIDField()
    coupon_code = serializers.CharField(max_length=40, required=False, allow_blank=True)
    idempotency_key = serializers.CharField(max_length=64)
    payment_method = serializers.ChoiceField(
        choices=[Order.PaymentMethod.COD],
        default=Order.PaymentMethod.COD,
    )

    def validate_idempotency_key(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 8:
            raise serializers.ValidationError("A valid idempotency key is required.")
        return cleaned


class CancelOrderSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True)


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
    can_cancel = serializers.SerializerMethodField()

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
            "cancelled_at",
            "can_cancel",
            "items",
            "status_history",
            "created_at",
        ]

    def get_can_cancel(self, obj: Order) -> bool:
        return obj.status in {
            Order.Status.PENDING,
            Order.Status.CONFIRMED,
            Order.Status.PACKED,
        }
