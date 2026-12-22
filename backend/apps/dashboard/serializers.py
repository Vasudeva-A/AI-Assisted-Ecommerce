from decimal import Decimal

from rest_framework import serializers

from apps.catalog.models import Brand, Category, Product, ProductImage, ProductVariant
from apps.catalog.serializers import build_media_url
from apps.orders.models import (
    Order,
    OrderItem,
    OrderStatusHistory,
    ReturnRequest,
    ReturnStatusHistory,
)

from .models import AuditLog
from .utils import validate_catalog_image


class AdminCategorySerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "slug",
            "parent",
            "parent_name",
            "description",
            "is_active",
            "sort_order",
            "product_count",
            "updated_at",
        ]


class AdminBrandSerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "is_active", "product_count", "updated_at"]


class AdminProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "url", "alt_text", "is_primary", "sort_order", "variant"]

    def get_url(self, obj: ProductImage) -> str | None:
        return build_media_url(self.context.get("request"), obj.image)


class AdminProductImageUploadSerializer(serializers.Serializer):
    image = serializers.FileField()
    alt_text = serializers.CharField(max_length=200, required=False, allow_blank=True)
    is_primary = serializers.BooleanField(required=False, default=False)
    sort_order = serializers.IntegerField(min_value=0, required=False, default=0)

    def validate_image(self, value):
        validate_catalog_image(value)
        return value


class AdminProductVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "product",
            "sku",
            "color",
            "size",
            "price",
            "mrp",
            "stock_qty",
            "low_stock_threshold",
            "is_active",
        ]
        read_only_fields = ["id", "product"]

    def validate(self, attrs):
        price = attrs.get("price", self.instance.price if self.instance else None)
        mrp = attrs.get("mrp", self.instance.mrp if self.instance else None)
        if mrp is not None and price is not None and mrp < price:
            raise serializers.ValidationError({"mrp": "MRP cannot be less than selling price."})
        return attrs


class AdminProductListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    brand_name = serializers.CharField(source="brand.name", read_only=True, default=None)
    variant_count = serializers.IntegerField(read_only=True, default=0)
    total_stock = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "category",
            "category_name",
            "brand",
            "brand_name",
            "base_price",
            "is_active",
            "is_featured",
            "variant_count",
            "total_stock",
            "updated_at",
        ]


class AdminProductDetailSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    brand_name = serializers.CharField(source="brand.name", read_only=True, default=None)
    variants = AdminProductVariantSerializer(many=True, read_only=True)
    images = AdminProductImageSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "category",
            "category_name",
            "brand",
            "brand_name",
            "base_price",
            "is_active",
            "is_featured",
            "variants",
            "images",
            "created_at",
            "updated_at",
        ]


class AdminProductWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            "name",
            "slug",
            "description",
            "category",
            "brand",
            "base_price",
            "is_active",
            "is_featured",
        ]


class AdminOrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product_name_snapshot",
            "variant_label_snapshot",
            "sku_snapshot",
            "unit_price",
            "quantity",
            "line_total",
        ]


class AdminOrderHistorySerializer(serializers.ModelSerializer):
    changed_by_email = serializers.CharField(source="changed_by.email", read_only=True, default="")

    class Meta:
        model = OrderStatusHistory
        fields = ["id", "status", "note", "changed_by_email", "created_at"]


class AdminOrderListSerializer(serializers.ModelSerializer):
    customer_email = serializers.CharField(source="user.email", read_only=True)
    customer_name = serializers.CharField(source="user.full_name", read_only=True)
    item_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "customer_email",
            "customer_name",
            "status",
            "payment_method",
            "payment_status",
            "total_amount",
            "coupon_code_snapshot",
            "tracking_number",
            "item_count",
            "created_at",
        ]


class AdminOrderDetailSerializer(serializers.ModelSerializer):
    customer_email = serializers.CharField(source="user.email", read_only=True)
    customer_name = serializers.CharField(source="user.full_name", read_only=True)
    items = AdminOrderItemSerializer(many=True, read_only=True)
    status_history = AdminOrderHistorySerializer(many=True, read_only=True)
    allowed_next_statuses = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "customer_email",
            "customer_name",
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
            "allowed_next_statuses",
            "items",
            "status_history",
            "created_at",
        ]

    def get_allowed_next_statuses(self, obj: Order) -> list[str]:
        from .services import ALLOWED_ORDER_TRANSITIONS

        return sorted(ALLOWED_ORDER_TRANSITIONS.get(obj.status, set()))


class AdminOrderUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices, required=False)
    tracking_number = serializers.CharField(max_length=64, required=False, allow_blank=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class AdminReturnHistorySerializer(serializers.ModelSerializer):
    changed_by_email = serializers.CharField(source="changed_by.email", read_only=True, default="")

    class Meta:
        model = ReturnStatusHistory
        fields = ["id", "status", "note", "changed_by_email", "created_at"]


class AdminReturnSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    order_total = serializers.DecimalField(
        source="order.total_amount", max_digits=10, decimal_places=2, read_only=True
    )
    customer_email = serializers.CharField(source="user.email", read_only=True)
    product_name = serializers.CharField(source="order_item.product_name_snapshot", read_only=True)
    sku = serializers.CharField(source="order_item.sku_snapshot", read_only=True)
    status_history = AdminReturnHistorySerializer(many=True, read_only=True)
    allowed_next_statuses = serializers.SerializerMethodField()

    class Meta:
        model = ReturnRequest
        fields = [
            "id",
            "order_number",
            "order_total",
            "customer_email",
            "product_name",
            "sku",
            "quantity",
            "reason",
            "status",
            "condition",
            "restocked",
            "refund_amount",
            "refund_id",
            "admin_note",
            "allowed_next_statuses",
            "status_history",
            "created_at",
        ]

    def get_allowed_next_statuses(self, obj: ReturnRequest) -> list[str]:
        from .services import ALLOWED_RETURN_TRANSITIONS

        return sorted(ALLOWED_RETURN_TRANSITIONS.get(obj.status, set()))


class AdminReturnUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ReturnRequest.Status.choices)
    condition = serializers.ChoiceField(
        choices=ReturnRequest.Condition.choices, required=False, allow_blank=True
    )
    refund_amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    admin_note = serializers.CharField(max_length=300, required=False, allow_blank=True)


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default="system")

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor_email",
            "action",
            "target_type",
            "target_id",
            "changes",
            "ip_address",
            "created_at",
        ]
