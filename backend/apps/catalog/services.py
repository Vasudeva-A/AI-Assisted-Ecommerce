from decimal import Decimal, InvalidOperation

from django.db.models import Count, F, Max, Min, Prefetch, Q, Sum
from django.db.models.functions import Coalesce
from django.http import Http404
from rest_framework.exceptions import ValidationError

from .models import Brand, Category, Product, ProductImage, ProductVariant

SORT_OPTIONS = {
    "newest": ("-created_at", "name"),
    "featured": ("-is_featured", "-created_at", "name"),
    "price_asc": ("min_price", "name"),
    "price_desc": ("-min_price", "name"),
    "name_asc": ("name",),
}


def parse_decimal_param(raw_value: str | None, field_name: str) -> Decimal | None:
    if raw_value is None or raw_value.strip() == "":
        return None
    try:
        value = Decimal(raw_value.strip())
    except InvalidOperation:
        raise ValidationError({field_name: f"Invalid number for {field_name}."})
    if value < 0:
        raise ValidationError({field_name: f"{field_name} cannot be negative."})
    return value


def get_active_categories():
    return (
        Category.objects.filter(is_active=True)
        .select_related("parent")
        .annotate(
            product_count=Count(
                "products",
                filter=Q(products__is_active=True)
                & (Q(products__brand__isnull=True) | Q(products__brand__is_active=True)),
            )
        )
        .order_by("sort_order", "name")
    )


def get_active_brands():
    return (
        Brand.objects.filter(is_active=True)
        .annotate(
            product_count=Count(
                "products",
                filter=Q(products__is_active=True, products__category__is_active=True),
            )
        )
        .order_by("name")
    )


def base_visible_products_queryset():
    primary_images = Prefetch(
        "images",
        queryset=ProductImage.objects.order_by("-is_primary", "sort_order", "created_at"),
        to_attr="prefetched_images",
    )
    active_variant_filter = Q(variants__is_active=True)
    return (
        Product.objects.filter(is_active=True, category__is_active=True)
        .filter(Q(brand__isnull=True) | Q(brand__is_active=True))
        .select_related("category", "brand")
        .prefetch_related(primary_images)
        .annotate(
            min_price=Coalesce(
                Min("variants__price", filter=active_variant_filter),
                F("base_price"),
            ),
            max_price=Coalesce(
                Max("variants__price", filter=active_variant_filter),
                F("base_price"),
            ),
            total_stock=Coalesce(Sum("variants__stock_qty", filter=active_variant_filter), 0),
            active_variant_count=Count("variants", filter=active_variant_filter, distinct=True),
        )
    )


def build_product_list_queryset(params):
    queryset = base_visible_products_queryset()

    search_query = (params.get("q") or "").strip()
    if search_query:
        queryset = queryset.filter(
            Q(name__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(brand__name__icontains=search_query)
            | Q(category__name__icontains=search_query)
            | Q(variants__sku__icontains=search_query, variants__is_active=True)
        ).distinct()

    category_slug = (params.get("category") or "").strip()
    if category_slug:
        queryset = queryset.filter(
            Q(category__slug=category_slug) | Q(category__parent__slug=category_slug)
        )

    brand_slug = (params.get("brand") or "").strip()
    if brand_slug:
        queryset = queryset.filter(brand__slug=brand_slug)

    min_price = parse_decimal_param(params.get("min_price"), "min_price")
    if min_price is not None:
        queryset = queryset.filter(min_price__gte=min_price)

    max_price = parse_decimal_param(params.get("max_price"), "max_price")
    if max_price is not None:
        queryset = queryset.filter(min_price__lte=max_price)

    in_stock = (params.get("in_stock") or "").strip().lower()
    if in_stock in {"1", "true", "yes"}:
        queryset = queryset.filter(total_stock__gt=0)

    sort_key = (params.get("sort") or "newest").strip().lower()
    order_fields = SORT_OPTIONS.get(sort_key, SORT_OPTIONS["newest"])
    return queryset.order_by(*order_fields)


def get_product_detail(slug: str) -> tuple[Product, list[Product]]:
    active_variants = Prefetch(
        "variants",
        queryset=ProductVariant.objects.filter(is_active=True).order_by("price", "color", "size"),
        to_attr="active_variants",
    )
    ordered_images = Prefetch(
        "images",
        queryset=ProductImage.objects.order_by("-is_primary", "sort_order", "created_at"),
        to_attr="prefetched_images",
    )
    product = (
        Product.objects.filter(slug=slug, is_active=True, category__is_active=True)
        .filter(Q(brand__isnull=True) | Q(brand__is_active=True))
        .select_related("category", "category__parent", "brand")
        .prefetch_related(active_variants, ordered_images)
        .first()
    )
    if product is None:
        raise Http404("Product not found.")

    related_products = list(
        base_visible_products_queryset()
        .filter(category=product.category)
        .exclude(pk=product.pk)
        .order_by("-is_featured", "-created_at")[:4]
    )
    return product, related_products


def get_home_data():
    categories = list(get_active_categories().filter(parent__isnull=True)[:8])
    brands = list(get_active_brands()[:8])
    featured_products = list(
        base_visible_products_queryset()
        .filter(is_featured=True)
        .order_by("-created_at", "name")[:8]
    )
    newest_products = list(base_visible_products_queryset().order_by("-created_at", "name")[:8])
    return {
        "categories": categories,
        "brands": brands,
        "featured_products": featured_products,
        "newest_products": newest_products,
    }
