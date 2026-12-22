from rest_framework import serializers

from .models import Brand, Category, Product, ProductImage, ProductVariant


def build_media_url(request, image_field) -> str | None:
    if not image_field:
        return None
    if request is not None:
        return request.build_absolute_uri(image_field.url)
    return image_field.url


class CategorySummarySerializer(serializers.ModelSerializer):
    parent_slug = serializers.CharField(source="parent.slug", read_only=True, default=None)
    image_url = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "parent_slug",
            "image_url",
            "product_count",
        ]

    def get_image_url(self, obj: Category) -> str | None:
        return build_media_url(self.context.get("request"), obj.image)


class BrandSerializer(serializers.ModelSerializer):
    logo_url = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "logo_url", "product_count"]

    def get_logo_url(self, obj: Brand) -> str | None:
        return build_media_url(self.context.get("request"), obj.logo)


class ProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "url", "alt_text", "is_primary", "variant_id"]

    def get_url(self, obj: ProductImage) -> str | None:
        return build_media_url(self.context.get("request"), obj.image)


class ProductVariantSerializer(serializers.ModelSerializer):
    in_stock = serializers.SerializerMethodField()
    is_low_stock = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "sku",
            "color",
            "size",
            "price",
            "mrp",
            "stock_qty",
            "in_stock",
            "is_low_stock",
        ]

    def get_in_stock(self, obj: ProductVariant) -> bool:
        return obj.stock_qty > 0

    def get_is_low_stock(self, obj: ProductVariant) -> bool:
        return 0 < obj.stock_qty <= obj.low_stock_threshold


class ProductListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    brand_name = serializers.CharField(source="brand.name", read_only=True, default=None)
    brand_slug = serializers.CharField(source="brand.slug", read_only=True, default=None)
    primary_image_url = serializers.SerializerMethodField()
    min_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    max_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total_stock = serializers.IntegerField(read_only=True)
    active_variant_count = serializers.IntegerField(read_only=True)
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "base_price",
            "min_price",
            "max_price",
            "total_stock",
            "active_variant_count",
            "in_stock",
            "is_featured",
            "category_name",
            "category_slug",
            "brand_name",
            "brand_slug",
            "primary_image_url",
        ]

    def get_primary_image_url(self, obj: Product) -> str | None:
        images = getattr(obj, "prefetched_images", None)
        if not images:
            return None
        return build_media_url(self.context.get("request"), images[0].image)

    def get_in_stock(self, obj: Product) -> bool:
        return (getattr(obj, "total_stock", 0) or 0) > 0


class ProductDetailSerializer(serializers.ModelSerializer):
    category = CategorySummarySerializer(read_only=True)
    brand = BrandSerializer(read_only=True)
    variants = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()
    total_stock = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "base_price",
            "is_featured",
            "category",
            "brand",
            "variants",
            "images",
            "total_stock",
            "created_at",
        ]

    def get_variants(self, obj: Product):
        variants = getattr(obj, "active_variants", [])
        return ProductVariantSerializer(variants, many=True).data

    def get_images(self, obj: Product):
        images = getattr(obj, "prefetched_images", [])
        return ProductImageSerializer(images, many=True, context=self.context).data

    def get_total_stock(self, obj: Product) -> int:
        variants = getattr(obj, "active_variants", [])
        return sum(variant.stock_qty for variant in variants)
