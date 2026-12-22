import secrets
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import DecimalField, Min, Prefetch, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from apps.catalog.models import Product, ProductImage, ProductVariant
from apps.catalog.serializers import build_media_url

from .models import Cart, CartItem, WishlistItem

CART_COOKIE_NAME = "cart_token"
CART_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
FREE_SHIPPING_THRESHOLD = Decimal("1999.00")
STANDARD_SHIPPING_FEE = Decimal("99.00")


def get_shipping_config() -> tuple[Decimal, Decimal]:
    from apps.dashboard.settings_service import get_site_settings

    setting = get_site_settings()
    return setting.free_shipping_threshold, setting.shipping_fee


def calculate_shipping_fee(subtotal: Decimal) -> Decimal:
    threshold, fee = get_shipping_config()
    if subtotal <= Decimal("0.00") or subtotal >= threshold:
        return Decimal("0.00")
    return fee


def set_cart_cookie(response, guest_token: str) -> None:
    response.set_cookie(
        key=CART_COOKIE_NAME,
        value=guest_token,
        max_age=CART_COOKIE_MAX_AGE,
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path="/",
    )


def clear_cart_cookie(response) -> None:
    response.delete_cookie(
        key=CART_COOKIE_NAME,
        path="/",
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )


def get_cart_for_request(request, create: bool = False) -> tuple[Cart | None, str | None]:
    if request.user and request.user.is_authenticated:
        if create:
            cart, _ = Cart.objects.get_or_create(user=request.user)
            return cart, None
        return Cart.objects.filter(user=request.user).first(), None

    guest_token = request.COOKIES.get(CART_COOKIE_NAME)
    if guest_token:
        cart = Cart.objects.filter(guest_token=guest_token, user__isnull=True).first()
        if cart is not None:
            return cart, None

    if not create:
        return None, None

    new_token = secrets.token_urlsafe(32)
    cart = Cart.objects.create(guest_token=new_token)
    return cart, new_token


def _is_variant_sellable(variant: ProductVariant) -> bool:
    product = variant.product
    brand_ok = product.brand is None or product.brand.is_active
    return variant.is_active and product.is_active and product.category.is_active and brand_ok


def get_cart_items_queryset(cart: Cart):
    product_images = Prefetch(
        "variant__product__images",
        queryset=ProductImage.objects.order_by("-is_primary", "sort_order", "created_at"),
        to_attr="prefetched_images",
    )
    return (
        CartItem.objects.filter(cart=cart)
        .select_related(
            "variant",
            "variant__product",
            "variant__product__category",
            "variant__product__brand",
        )
        .prefetch_related(product_images)
        .order_by("created_at")
    )


def serialize_cart_payload(cart: Cart | None, request=None) -> dict:
    if cart is None:
        threshold, _fee = get_shipping_config()
        return {
            "items": [],
            "total_quantity": 0,
            "subtotal": "0.00",
            "shipping_fee": "0.00",
            "free_shipping_threshold": str(threshold),
            "estimated_total": "0.00",
            "has_stock_issues": False,
        }

    items_data = []
    subtotal = Decimal("0.00")
    total_quantity = 0
    has_stock_issues = False

    for item in get_cart_items_queryset(cart):
        variant = item.variant
        product = variant.product
        sellable = _is_variant_sellable(variant)
        stock_issue = None
        if not sellable:
            stock_issue = "This item is no longer available."
            has_stock_issues = True
        elif variant.stock_qty <= 0:
            stock_issue = "Out of stock."
            has_stock_issues = True
        elif item.quantity > variant.stock_qty:
            stock_issue = f"Only {variant.stock_qty} left in stock."
            has_stock_issues = True

        line_total = variant.price * item.quantity
        if sellable:
            subtotal += line_total
            total_quantity += item.quantity

        images = getattr(product, "prefetched_images", [])
        image_url = build_media_url(request, images[0].image) if images else None
        variant_label = " / ".join(part for part in (variant.color, variant.size) if part)

        items_data.append(
            {
                "id": str(item.id),
                "variant_id": str(variant.id),
                "product_id": str(product.id),
                "product_name": product.name,
                "product_slug": product.slug,
                "brand_name": product.brand.name if product.brand else None,
                "sku": variant.sku,
                "variant_label": variant_label,
                "unit_price": str(variant.price),
                "quantity": item.quantity,
                "line_total": str(line_total),
                "stock_qty": variant.stock_qty,
                "is_available": sellable and variant.stock_qty > 0,
                "stock_issue": stock_issue,
                "image_url": image_url,
            }
        )

    threshold, _fee = get_shipping_config()
    shipping_fee = calculate_shipping_fee(subtotal)
    estimated_total = subtotal + shipping_fee
    return {
        "items": items_data,
        "total_quantity": total_quantity,
        "subtotal": str(subtotal),
        "shipping_fee": str(shipping_fee),
        "free_shipping_threshold": str(threshold),
        "estimated_total": str(estimated_total),
        "has_stock_issues": has_stock_issues,
    }


def add_item_to_cart(cart: Cart, variant_id, quantity: int) -> CartItem:
    variant = (
        ProductVariant.objects.select_related("product", "product__category", "product__brand")
        .filter(pk=variant_id)
        .first()
    )
    if variant is None or not _is_variant_sellable(variant):
        raise ValidationError({"variant_id": "This product variant is unavailable."})

    if variant.stock_qty <= 0:
        raise ValidationError({"quantity": "This item is currently out of stock."})

    existing = CartItem.objects.filter(cart=cart, variant=variant).first()
    new_qty = quantity + (existing.quantity if existing else 0)
    if new_qty > variant.stock_qty:
        raise ValidationError({"quantity": f"Only {variant.stock_qty} available in stock."})

    if existing:
        existing.quantity = new_qty
        existing.save(update_fields=["quantity", "updated_at"])
        return existing

    return CartItem.objects.create(cart=cart, variant=variant, quantity=new_qty)


def update_cart_item_quantity(cart: Cart, item_id, quantity: int) -> CartItem:
    item = get_object_or_404(
        CartItem.objects.select_related(
            "variant",
            "variant__product",
            "variant__product__category",
            "variant__product__brand",
        ),
        pk=item_id,
        cart=cart,
    )
    if not _is_variant_sellable(item.variant):
        raise ValidationError({"quantity": "This product variant is no longer available."})
    if quantity > item.variant.stock_qty:
        raise ValidationError({"quantity": f"Only {item.variant.stock_qty} available in stock."})
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    return item


def remove_cart_item(cart: Cart, item_id) -> None:
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    item.delete()


def clear_cart_items(cart: Cart) -> None:
    CartItem.objects.filter(cart=cart).delete()


def merge_guest_cart_into_user(guest_token: str | None, user) -> None:
    if not guest_token:
        return
    with transaction.atomic():
        guest_cart = Cart.objects.filter(guest_token=guest_token, user__isnull=True).first()
        if guest_cart is None:
            return

        guest_items = list(
            CartItem.objects.filter(cart=guest_cart).select_related(
                "variant",
                "variant__product",
                "variant__product__category",
                "variant__product__brand",
            )
        )
        if not guest_items:
            guest_cart.delete()
            return

        user_cart, _ = Cart.objects.get_or_create(user=user)
        existing_map = {item.variant_id: item for item in CartItem.objects.filter(cart=user_cart)}

        for guest_item in guest_items:
            variant = guest_item.variant
            if not _is_variant_sellable(variant) or variant.stock_qty <= 0:
                continue

            existing = existing_map.get(variant.id)
            if existing:
                merged_qty = min(existing.quantity + guest_item.quantity, variant.stock_qty)
                if merged_qty != existing.quantity:
                    existing.quantity = merged_qty
                    existing.save(update_fields=["quantity", "updated_at"])
            else:
                capped_qty = min(guest_item.quantity, variant.stock_qty)
                CartItem.objects.create(cart=user_cart, variant=variant, quantity=capped_qty)

        guest_cart.delete()


def get_wishlist_queryset(user):
    primary_images = Prefetch(
        "product__images",
        queryset=ProductImage.objects.order_by("-is_primary", "sort_order", "created_at"),
        to_attr="prefetched_images",
    )
    return (
        WishlistItem.objects.filter(
            user=user,
            product__is_active=True,
            product__category__is_active=True,
        )
        .filter(Q(product__brand__isnull=True) | Q(product__brand__is_active=True))
        .select_related("product", "product__category", "product__brand")
        .prefetch_related(primary_images)
        .annotate(
            min_price=Coalesce(
                Min("product__variants__price", filter=Q(product__variants__is_active=True)),
                Value(Decimal("0.00")),
                output_field=DecimalField(max_digits=10, decimal_places=2),
            ),
            total_stock=Coalesce(
                Sum("product__variants__stock_qty", filter=Q(product__variants__is_active=True)),
                0,
            ),
        )
        .order_by("-created_at")
    )


def add_wishlist_item(user, product_id) -> WishlistItem:
    product = (
        Product.objects.filter(pk=product_id, is_active=True, category__is_active=True)
        .filter(Q(brand__isnull=True) | Q(brand__is_active=True))
        .first()
    )
    if product is None:
        raise ValidationError({"product_id": "Product is unavailable."})
    item, _ = WishlistItem.objects.get_or_create(user=user, product=product)
    return item


def remove_wishlist_item(user, product_id) -> None:
    item = get_object_or_404(WishlistItem, user=user, product_id=product_id)
    item.delete()
