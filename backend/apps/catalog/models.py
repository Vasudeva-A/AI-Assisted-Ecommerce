import uuid
from decimal import Decimal
from pathlib import Path

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


def category_image_path(_instance, filename: str) -> str:
    ext = Path(filename).suffix.lower() or ".png"
    return f"catalog/categories/{uuid.uuid4().hex}{ext}"


def brand_logo_path(_instance, filename: str) -> str:
    ext = Path(filename).suffix.lower() or ".png"
    return f"catalog/brands/{uuid.uuid4().hex}{ext}"


def product_image_path(_instance, filename: str) -> str:
    ext = Path(filename).suffix.lower() or ".png"
    return f"catalog/products/{uuid.uuid4().hex}{ext}"


class Category(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to=category_image_path, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "categories"
        verbose_name_plural = "categories"
        ordering = ["sort_order", "name"]
        indexes = [
            models.Index(fields=["is_active", "sort_order"], name="categories_active_sort_idx"),
            models.Index(fields=["parent", "is_active"], name="categories_parent_active_idx"),
        ]

    def __str__(self) -> str:
        return self.name


class Brand(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    logo = models.ImageField(upload_to=brand_logo_path, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "brands"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "name"], name="brands_active_name_idx"),
        ]

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="products",
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "products"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["is_active", "category", "base_price"],
                name="products_act_cat_price_idx",
            ),
            models.Index(fields=["is_active", "brand"], name="products_active_brand_idx"),
            models.Index(fields=["is_active", "created_at"], name="products_active_created_idx"),
            models.Index(fields=["is_active", "is_featured"], name="products_active_feat_idx"),
            models.Index(fields=["name"], name="products_name_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(base_price__gte=0),
                name="product_base_price_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ProductVariant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    sku = models.CharField(max_length=64, unique=True)
    color = models.CharField(max_length=50, blank=True)
    size = models.CharField(max_length=50, blank=True)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    mrp = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    stock_qty = models.PositiveIntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=5)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "product_variants"
        ordering = ["price", "color", "size"]
        indexes = [
            models.Index(fields=["product", "is_active"], name="variants_product_active_idx"),
            models.Index(fields=["stock_qty"], name="variants_stock_qty_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "color", "size"],
                name="unique_product_color_size",
            ),
            models.CheckConstraint(
                condition=Q(price__gte=0),
                name="variant_price_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(mrp__isnull=True) | Q(mrp__gte=F("price")),
                name="variant_mrp_gte_price",
            ),
        ]

    def __str__(self) -> str:
        parts = [part for part in (self.color, self.size) if part]
        suffix = f" ({' / '.join(parts)})" if parts else ""
        return f"{self.product.name}{suffix}"


class ProductImage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="images",
    )
    image = models.ImageField(upload_to=product_image_path)
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "product_images"
        ordering = ["-is_primary", "sort_order", "created_at"]
        indexes = [
            models.Index(
                fields=["product", "is_primary", "sort_order"],
                name="product_images_lookup_idx",
            ),
        ]

    def __str__(self) -> str:
        return self.alt_text or f"Image for {self.product_id}"
