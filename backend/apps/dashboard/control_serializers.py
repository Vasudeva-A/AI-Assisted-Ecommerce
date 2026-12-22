from django.db.models import Count
from rest_framework import serializers

from apps.accounts.models import User
from apps.catalog.serializers import build_media_url
from apps.orders.models import Coupon
from apps.reviews.models import Review

from .models import Banner, SiteSetting
from .settings_service import validate_banner_link_url
from .utils import validate_catalog_image


class AdminUserListSerializer(serializers.ModelSerializer):
    order_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "role",
            "is_email_verified",
            "is_active",
            "order_count",
            "created_at",
        ]
        read_only_fields = fields


class AdminUserUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.choices, required=False)
    is_active = serializers.BooleanField(required=False)


class AdminCouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = [
            "id",
            "code",
            "discount_type",
            "discount_value",
            "min_order_amount",
            "max_discount_amount",
            "usage_limit",
            "used_count",
            "starts_at",
            "expires_at",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "used_count", "created_at", "updated_at"]

    def validate(self, attrs):
        starts_at = attrs.get("starts_at", self.instance.starts_at if self.instance else None)
        expires_at = attrs.get("expires_at", self.instance.expires_at if self.instance else None)
        if starts_at and expires_at and expires_at <= starts_at:
            raise serializers.ValidationError({"expires_at": "Expiry must be after start date."})

        discount_type = attrs.get(
            "discount_type", self.instance.discount_type if self.instance else None
        )
        discount_value = attrs.get(
            "discount_value", self.instance.discount_value if self.instance else None
        )
        if discount_type == Coupon.DiscountType.PERCENT and discount_value and discount_value > 100:
            raise serializers.ValidationError(
                {"discount_value": "Percent discount cannot exceed 100."}
            )
        return attrs


class AdminReviewSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_slug = serializers.CharField(source="product.slug", read_only=True)
    author_email = serializers.CharField(source="user.email", read_only=True)
    author_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id",
            "product_name",
            "product_slug",
            "author_email",
            "author_name",
            "rating",
            "title",
            "comment",
            "is_verified_purchase",
            "is_approved",
            "moderation_reason",
            "created_at",
        ]


class AdminReviewModerationSerializer(serializers.Serializer):
    is_approved = serializers.BooleanField()
    moderation_reason = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate(self, attrs):
        if not attrs["is_approved"] and not (attrs.get("moderation_reason") or "").strip():
            raise serializers.ValidationError(
                {"moderation_reason": "Provide a reason when hiding a review."}
            )
        return attrs


class AdminBannerSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    is_active = serializers.BooleanField(default=True)

    class Meta:
        model = Banner
        fields = [
            "id",
            "title",
            "subtitle",
            "image",
            "image_url",
            "link_url",
            "sort_order",
            "starts_at",
            "expires_at",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "image_url", "created_at"]
        extra_kwargs = {"image": {"write_only": True}}

    def get_image_url(self, obj: Banner) -> str | None:
        return build_media_url(self.context.get("request"), obj.image)

    def validate_image(self, value):
        validate_catalog_image(value)
        return value

    def validate_link_url(self, value: str) -> str:
        return validate_banner_link_url(value)

    def validate(self, attrs):
        starts_at = attrs.get("starts_at", self.instance.starts_at if self.instance else None)
        expires_at = attrs.get("expires_at", self.instance.expires_at if self.instance else None)
        if starts_at and expires_at and expires_at <= starts_at:
            raise serializers.ValidationError({"expires_at": "End date must be after start date."})
        return attrs


class SiteSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSetting
        fields = [
            "store_name",
            "contact_email",
            "contact_phone",
            "shipping_fee",
            "free_shipping_threshold",
            "return_window_days",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate_return_window_days(self, value: int) -> int:
        if value < 1 or value > 365:
            raise serializers.ValidationError("Return window must be between 1 and 365 days.")
        return value


def annotate_user_order_counts(queryset):
    return queryset.annotate(order_count=Count("orders"))
