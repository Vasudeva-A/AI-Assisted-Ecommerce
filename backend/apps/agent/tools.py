import re
from decimal import Decimal, InvalidOperation

from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Address
from apps.cart.services import get_wishlist_queryset, serialize_cart_payload
from apps.catalog.models import ProductVariant
from apps.catalog.serializers import build_media_url
from apps.catalog.services import base_visible_products_queryset, build_product_list_queryset
from apps.dashboard.settings_service import get_public_site_settings_dict
from apps.orders.models import Coupon, Order
from apps.orders.payments import is_razorpay_enabled
from apps.orders.services import (
    CANCELLABLE_STATUSES,
    get_user_orders_queryset,
)
from apps.reviews.models import Review

from .actions import create_pending_action, serialize_pending_action

MAX_RESULT_ITEMS = 6
MAX_UNTRUSTED_LEN = 320


def sanitize_untrusted_text(value: str | None, max_len: int = MAX_UNTRUSTED_LEN) -> str:
    if not value:
        return ""
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rstrip() + "..."
    return cleaned


def _clean_str(value, max_len: int = 120) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return text[:max_len]


def _clean_int(value, *, default: int, min_val: int, max_val: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, parsed))


def _clean_decimal_str(value) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        parsed = Decimal(str(value).strip())
    except InvalidOperation:
        return None
    if parsed < 0:
        return None
    return str(parsed)


def _product_card(product, request=None) -> dict:
    images = getattr(product, "prefetched_images", [])
    image_url = build_media_url(request, images[0].image) if images else None
    min_price = getattr(product, "min_price", product.base_price)
    max_price = getattr(product, "max_price", min_price)
    total_stock = int(getattr(product, "total_stock", 0) or 0)
    return {
        "id": str(product.id),
        "name": product.name,
        "slug": product.slug,
        "brand": product.brand.name if product.brand else None,
        "category": product.category.name if product.category else None,
        "min_price": str(min_price),
        "max_price": str(max_price),
        "total_stock": total_stock,
        "in_stock": total_stock > 0,
        "image_url": image_url,
    }


def _order_card(order: Order) -> dict:
    item_count = getattr(order, "item_count", None)
    if item_count is None:
        item_count = sum(item.quantity for item in order.items.all())
    return {
        "order_number": order.order_number,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "total_amount": str(order.total_amount),
        "item_count": int(item_count),
        "tracking_number": order.tracking_number,
        "created_at": order.created_at.isoformat(),
    }


def _pick_allowed(raw_args: dict | None, allowed_keys: set[str]) -> dict:
    if not isinstance(raw_args, dict):
        return {}
    return {key: raw_args[key] for key in allowed_keys if key in raw_args}


def _tool_search_products(args: dict, *, user, session, request):
    params = {}
    q = _clean_str(args.get("query"), 120)
    if q:
        params["q"] = q
    category = _clean_str(args.get("category"), 80)
    if category:
        params["category"] = category.lower().replace(" ", "-")
    brand = _clean_str(args.get("brand"), 80)
    if brand:
        params["brand"] = brand.lower().replace(" ", "-")
    min_price = _clean_decimal_str(args.get("min_price"))
    if min_price is not None:
        params["min_price"] = min_price
    max_price = _clean_decimal_str(args.get("max_price"))
    if max_price is not None:
        params["max_price"] = max_price
    if args.get("in_stock") in (True, "true", "1", 1):
        params["in_stock"] = "true"
    sort = _clean_str(args.get("sort"), 24).lower()
    if sort in {"newest", "featured", "price_asc", "price_desc", "name_asc"}:
        params["sort"] = sort

    limit = _clean_int(args.get("limit"), default=5, min_val=1, max_val=MAX_RESULT_ITEMS)
    try:
        qs = build_product_list_queryset(params)
        products = list(qs[:limit])
        if not products and (category or brand):
            # Fallback to keyword search when a small model passes a label instead of a slug.
            seen_terms = []
            for part in (q, category, brand):
                norm = part.strip().lower() if part else ""
                if norm and norm not in seen_terms:
                    seen_terms.append(norm)
            fallback_q = " ".join(seen_terms)
            fallback_params = {k: v for k, v in params.items() if k not in {"category", "brand"}}
            fallback_params["q"] = fallback_q
            products = list(build_product_list_queryset(fallback_params)[:limit])
            if not products and fallback_q and len(fallback_q) > 3 and fallback_q.endswith("s"):
                products = list(
                    build_product_list_queryset({**fallback_params, "q": fallback_q[:-1]})[:limit]
                )
        if not products and q and len(q) > 3 and q.lower().endswith("s"):
            # Handle simple English plurals like "shirts" matching "Shirt".
            singular_params = {**params, "q": q[:-1]}
            products = list(build_product_list_queryset(singular_params)[:limit])
    except ValidationError:
        return {"error": "Invalid search filter values."}, {}, None

    cards = [_product_card(p, request) for p in products]
    model_items = [
        {
            "name": c["name"],
            "slug": c["slug"],
            "brand": c["brand"],
            "category": c["category"],
            "min_price_inr": c["min_price"],
            "in_stock": c["in_stock"],
            "stock_qty": c["total_stock"],
        }
        for c in cards
    ]
    return (
        {"count": len(model_items), "products": model_items},
        {"products": cards} if cards else {},
        None,
    )


def _find_visible_product(slug_or_query: str):
    cleaned = _clean_str(slug_or_query, 150)
    if not cleaned:
        return None
    qs = base_visible_products_queryset()
    product = qs.filter(slug__iexact=cleaned).first()
    if product is not None:
        return product
    product = qs.filter(name__icontains=cleaned).first()
    if product is not None:
        return product
    return qs.filter(variants__sku__iexact=cleaned, variants__is_active=True).first()


def _tool_get_product_details(args: dict, *, user, session, request):
    identifier = _clean_str(args.get("slug") or args.get("query"), 150)
    if not identifier:
        return {"error": "Provide a product slug or name."}, {}, None
    product = _find_visible_product(identifier)
    if product is None:
        return {"error": "Product not found."}, {}, None

    variants = list(
        ProductVariant.objects.filter(product=product, is_active=True).order_by(
            "price", "color", "size"
        )[:10]
    )
    review_stats = Review.objects.filter(product=product, is_approved=True).aggregate(
        avg_rating=Avg("rating"),
        review_count=Count("id"),
    )
    recent_reviews = list(
        Review.objects.filter(product=product, is_approved=True)
        .order_by("-created_at")
        .values("rating", "title", "comment")[:3]
    )
    card = _product_card(product, request)
    payload = {
        "name": product.name,
        "slug": product.slug,
        "brand": product.brand.name if product.brand else None,
        "category": product.category.name if product.category else None,
        "untrusted_product_description": sanitize_untrusted_text(product.description),
        "variants": [
            {
                "sku": v.sku,
                "color": v.color,
                "size": v.size,
                "price_inr": str(v.price),
                "stock_qty": v.stock_qty,
                "in_stock": v.stock_qty > 0,
            }
            for v in variants
        ],
        "rating_summary": {
            "average": round(float(review_stats["avg_rating"]), 2)
            if review_stats["avg_rating"] is not None
            else None,
            "count": review_stats["review_count"],
        },
        "untrusted_customer_reviews": [
            {
                "rating": r["rating"],
                "title": sanitize_untrusted_text(r["title"], 80),
                "comment": sanitize_untrusted_text(r["comment"], 180),
            }
            for r in recent_reviews
        ],
    }
    return payload, {"products": [card]}, None


def _tool_get_store_policies(_args: dict, *, user, session, request):
    site = get_public_site_settings_dict()
    payment_methods = ["Cash on Delivery (COD)"]
    if is_razorpay_enabled():
        payment_methods.append("Online Payment via Razorpay (Test Mode)")
    return (
        {
            "store_name": site["store_name"],
            "contact_email": site["contact_email"],
            "contact_phone": site["contact_phone"],
            "shipping_fee_inr": site["shipping_fee"],
            "free_shipping_threshold_inr": site["free_shipping_threshold"],
            "return_window_days": site["return_window_days"],
            "payment_methods": payment_methods,
            "cancellation_policy": "Orders can be cancelled before they are shipped.",
            "return_policy": (
                f"Delivered items can be returned within {site['return_window_days']} days."
            ),
        },
        {},
        None,
    )


def _tool_get_my_orders(args: dict, *, user, session, request):
    status = _clean_str(args.get("status"), 20).lower()
    limit = _clean_int(args.get("limit"), default=5, min_val=1, max_val=MAX_RESULT_ITEMS)
    qs = get_user_orders_queryset(user)
    valid_statuses = {choice for choice, _label in Order.Status.choices}
    if status in valid_statuses:
        qs = qs.filter(status=status)
    orders = list(qs[:limit])
    cards = [_order_card(o) for o in orders]
    return {"count": len(cards), "orders": cards}, {"orders": cards}, None


def _tool_get_order_status(args: dict, *, user, session, request):
    order_number = _clean_str(args.get("order_number"), 40).upper()
    if not order_number:
        return {"error": "Provide an order number."}, {}, None
    order = (
        Order.objects.filter(user=user, order_number=order_number)
        .prefetch_related("items", "status_history", "return_requests")
        .first()
    )
    if order is None:
        return {"error": "Order not found."}, {}, None
    card = _order_card(order)
    payload = {
        "order_number": order.order_number,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "total_amount_inr": str(order.total_amount),
        "tracking_number": order.tracking_number,
        "can_cancel": order.status in CANCELLABLE_STATUSES,
        "items": [
            {
                "name": item.product_name_snapshot,
                "variant": item.variant_label_snapshot,
                "sku": item.sku_snapshot,
                "qty": item.quantity,
                "unit_price_inr": str(item.unit_price),
            }
            for item in order.items.all()
        ],
        "status_history": [
            {"status": h.status, "at": h.created_at.strftime("%Y-%m-%d %H:%M")}
            for h in order.status_history.all()
        ][-5:],
        "returns": [{"status": r.status, "qty": r.quantity} for r in order.return_requests.all()],
    }
    return payload, {"orders": [card]}, None


def _tool_get_my_cart(_args: dict, *, user, session, request):
    from apps.cart.models import Cart

    cart = Cart.objects.filter(user=user).first()
    data = serialize_cart_payload(cart, request=None)
    return (
        {
            "total_quantity": data["total_quantity"],
            "subtotal_inr": data["subtotal"],
            "shipping_fee_inr": data["shipping_fee"],
            "estimated_total_inr": data["estimated_total"],
            "items": [
                {
                    "product_name": i["product_name"],
                    "sku": i["sku"],
                    "variant": i["variant_label"],
                    "qty": i["quantity"],
                    "unit_price_inr": i["unit_price"],
                    "line_total_inr": i["line_total"],
                }
                for i in data["items"]
            ],
        },
        {},
        None,
    )


def _tool_get_my_wishlist(_args: dict, *, user, session, request):
    items = list(get_wishlist_queryset(user)[:MAX_RESULT_ITEMS])
    cards = []
    model_items = []
    for item in items:
        product = item.product
        product.min_price = item.min_price
        product.max_price = item.min_price
        product.total_stock = item.total_stock
        card = _product_card(product, request)
        cards.append(card)
        model_items.append(
            {
                "name": card["name"],
                "slug": card["slug"],
                "min_price_inr": card["min_price"],
                "in_stock": card["in_stock"],
            }
        )
    return {"count": len(model_items), "items": model_items}, {"products": cards}, None


def _tool_get_my_addresses(_args: dict, *, user, session, request):
    addresses = list(Address.objects.filter(user=user).order_by("-is_default", "-updated_at")[:6])
    return (
        {
            "count": len(addresses),
            "addresses": [
                {
                    "label": a.label,
                    "recipient_name": a.recipient_name,
                    "line1": a.line1,
                    "city": a.city,
                    "state": a.state,
                    "postal_code": a.postal_code,
                    "is_default": a.is_default,
                }
                for a in addresses
            ],
        },
        {},
        None,
    )


def _tool_get_my_profile(_args: dict, *, user, session, request):
    return (
        {
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "is_email_verified": user.is_email_verified,
            "member_since": user.created_at.strftime("%Y-%m-%d"),
        },
        {},
        None,
    )


def _tool_get_available_coupons(_args: dict, *, user, session, request):
    now = timezone.now()
    coupons = list(
        Coupon.objects.filter(is_active=True, starts_at__lte=now, expires_at__gt=now).order_by(
            "expires_at"
        )[:10]
    )
    available = []
    for coupon in coupons:
        if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
            continue
        available.append(
            {
                "code": coupon.code,
                "discount_type": coupon.discount_type,
                "discount_value": str(coupon.discount_value),
                "min_order_amount_inr": str(coupon.min_order_amount),
                "max_discount_amount_inr": str(coupon.max_discount_amount)
                if coupon.max_discount_amount is not None
                else None,
                "expires_at": coupon.expires_at.strftime("%Y-%m-%d"),
            }
        )
    return {"count": len(available), "coupons": available}, {"coupons": available}, None


def _tool_propose_add_to_cart(args: dict, *, user, session, request):
    sku = _clean_str(args.get("sku"), 64)
    slug = _clean_str(args.get("product_slug") or args.get("query"), 150)
    color = _clean_str(args.get("color"), 60)
    size = _clean_str(args.get("size"), 40)
    quantity = _clean_int(args.get("quantity"), default=1, min_val=1, max_val=20)

    variant = None
    sku_candidate = sku or slug
    if sku_candidate:
        variant = (
            ProductVariant.objects.select_related("product", "product__category", "product__brand")
            .filter(
                sku__iexact=sku_candidate,
                is_active=True,
                product__is_active=True,
                product__category__is_active=True,
            )
            .filter(Q(product__brand__isnull=True) | Q(product__brand__is_active=True))
            .first()
        )
    if variant is None and slug:
        product = _find_visible_product(slug)
        if product is None:
            return {"error": "Product not found."}, {}, None
        variants_qs = ProductVariant.objects.select_related("product").filter(
            product=product, is_active=True
        )
        if color:
            variants_qs = variants_qs.filter(color__iexact=color)
        if size:
            variants_qs = variants_qs.filter(size__iexact=size)
        matches = list(variants_qs[:5])
        if len(matches) == 1:
            variant = matches[0]
        elif len(matches) > 1:
            return (
                {
                    "error": "Multiple variants match. Ask the user to pick one SKU or size/color.",
                    "variants": [
                        {
                            "sku": v.sku,
                            "color": v.color,
                            "size": v.size,
                            "price_inr": str(v.price),
                            "stock_qty": v.stock_qty,
                        }
                        for v in matches
                    ],
                },
                {},
                None,
            )
        else:
            return {"error": "No matching active variant found."}, {}, None
    elif not sku_candidate:
        return {"error": "Provide a SKU or product name/slug."}, {}, None

    if variant is None:
        return {"error": "Product variant not found."}, {}, None
    if variant.stock_qty < quantity:
        return (
            {
                "error": f"Only {variant.stock_qty} left in stock for {variant.sku}.",
            },
            {},
            None,
        )

    variant_label = " / ".join(part for part in (variant.color, variant.size) if part)
    summary = (
        f"Add {quantity} x {variant.product.name}"
        + (f" ({variant_label})" if variant_label else "")
        + f" to cart for INR {variant.price * quantity}"
    )
    action = create_pending_action(
        session=session,
        user=user,
        action_type="add_to_cart",
        payload={
            "variant_id": str(variant.id),
            "sku": variant.sku,
            "product_name": variant.product.name,
            "product_slug": variant.product.slug,
            "variant_label": variant_label,
            "unit_price": str(variant.price),
            "quantity": quantity,
        },
        summary=summary,
    )
    proposal = serialize_pending_action(action)
    return (
        {
            "proposal_created": True,
            "requires_user_confirmation": True,
            "summary": summary,
            "note": "Item is NOT in cart yet. Tell the user to click Confirm.",
        },
        {},
        proposal,
    )


def _tool_propose_cancel_order(args: dict, *, user, session, request):
    order_number = _clean_str(args.get("order_number"), 40).upper()
    reason = _clean_str(args.get("reason"), 200) or "Cancelled via AI assistant."
    if not order_number:
        return {"error": "Provide the order number to cancel."}, {}, None

    order = Order.objects.filter(user=user, order_number=order_number).first()
    if order is None:
        return {"error": "Order not found."}, {}, None
    if order.status not in CANCELLABLE_STATUSES:
        return (
            {
                "error": f"Order {order.order_number} is {order.status} and cannot be cancelled.",
            },
            {},
            None,
        )

    summary = (
        f"Cancel order {order.order_number} (INR {order.total_amount}, status: {order.status})"
    )
    action = create_pending_action(
        session=session,
        user=user,
        action_type="cancel_order",
        payload={
            "order_number": order.order_number,
            "total_amount": str(order.total_amount),
            "reason": reason,
        },
        summary=summary,
    )
    proposal = serialize_pending_action(action)
    return (
        {
            "proposal_created": True,
            "requires_user_confirmation": True,
            "summary": summary,
            "note": "Order is NOT cancelled yet. Tell the user to click Confirm.",
        },
        {},
        proposal,
    )


TOOL_REGISTRY = {
    "search_products": {
        "auth_required": False,
        "allowed_args": {
            "query",
            "category",
            "brand",
            "min_price",
            "max_price",
            "in_stock",
            "sort",
            "limit",
        },
        "label": "Searching catalog",
        "handler": _tool_search_products,
        "schema": {
            "type": "function",
            "function": {
                "name": "search_products",
                "description": (
                    "Search active products in the store catalog by keyword, category, "
                    "brand, price range, or stock."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Product keyword or SKU."},
                        "category": {"type": "string", "description": "Category name or slug."},
                        "brand": {"type": "string", "description": "Brand name or slug."},
                        "min_price": {"type": "number", "description": "Minimum price in INR."},
                        "max_price": {"type": "number", "description": "Maximum price in INR."},
                        "in_stock": {"type": "boolean", "description": "Only in-stock items."},
                        "sort": {
                            "type": "string",
                            "enum": ["newest", "featured", "price_asc", "price_desc", "name_asc"],
                        },
                    },
                },
            },
        },
    },
    "get_product_details": {
        "auth_required": False,
        "allowed_args": {"slug", "query"},
        "label": "Checking product details",
        "handler": _tool_get_product_details,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_product_details",
                "description": "Get details, variants, stock, price, and ratings for one product.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "slug": {"type": "string", "description": "Product slug or name."},
                        "query": {"type": "string", "description": "Product name or SKU."},
                    },
                },
            },
        },
    },
    "get_store_policies": {
        "auth_required": False,
        "allowed_args": set(),
        "label": "Checking store policies",
        "handler": _tool_get_store_policies,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_store_policies",
                "description": (
                    "Get store contact info, shipping fee, free shipping limit, "
                    "return window, and payment methods."
                ),
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    "get_my_orders": {
        "auth_required": True,
        "allowed_args": {"status", "limit"},
        "label": "Checking your orders",
        "handler": _tool_get_my_orders,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_my_orders",
                "description": "List the signed-in user's recent orders.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "status": {
                            "type": "string",
                            "enum": [
                                "pending",
                                "confirmed",
                                "packed",
                                "shipped",
                                "delivered",
                                "cancelled",
                            ],
                        },
                    },
                },
            },
        },
    },
    "get_order_status": {
        "auth_required": True,
        "allowed_args": {"order_number"},
        "label": "Checking order status",
        "handler": _tool_get_order_status,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_order_status",
                "description": (
                    "Get status, items, tracking, and cancellation eligibility for one "
                    "of the signed-in user's orders."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "order_number": {
                            "type": "string",
                            "description": "Order number like KM-20261222-ABCDEF.",
                        },
                    },
                    "required": ["order_number"],
                },
            },
        },
    },
    "get_my_cart": {
        "auth_required": True,
        "allowed_args": set(),
        "label": "Checking your cart",
        "handler": _tool_get_my_cart,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_my_cart",
                "description": (
                    "View items, subtotal, shipping fee, and estimated total in the "
                    "signed-in user's cart."
                ),
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    "get_my_wishlist": {
        "auth_required": True,
        "allowed_args": set(),
        "label": "Checking your wishlist",
        "handler": _tool_get_my_wishlist,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_my_wishlist",
                "description": "View products saved in the signed-in user's wishlist.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    "get_my_addresses": {
        "auth_required": True,
        "allowed_args": set(),
        "label": "Checking your addresses",
        "handler": _tool_get_my_addresses,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_my_addresses",
                "description": "View saved delivery addresses of the signed-in user.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    "get_my_profile": {
        "auth_required": True,
        "allowed_args": set(),
        "label": "Checking your profile",
        "handler": _tool_get_my_profile,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_my_profile",
                "description": "View basic profile info of the signed-in user.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    "get_available_coupons": {
        "auth_required": True,
        "allowed_args": set(),
        "label": "Checking available coupons",
        "handler": _tool_get_available_coupons,
        "schema": {
            "type": "function",
            "function": {
                "name": "get_available_coupons",
                "description": "List active, non-expired coupons the user can apply at checkout.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    "propose_add_to_cart": {
        "auth_required": True,
        "allowed_args": {"sku", "product_slug", "query", "color", "size", "quantity"},
        "label": "Preparing cart action",
        "handler": _tool_propose_add_to_cart,
        "schema": {
            "type": "function",
            "function": {
                "name": "propose_add_to_cart",
                "description": (
                    "Propose adding a product variant to the user's cart. "
                    "Requires user confirmation click before running."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "sku": {"type": "string", "description": "Exact variant SKU."},
                        "product_slug": {"type": "string", "description": "Product slug or name."},
                        "color": {"type": "string"},
                        "size": {"type": "string"},
                        "quantity": {"type": "integer", "minimum": 1, "maximum": 20},
                    },
                },
            },
        },
    },
    "propose_cancel_order": {
        "auth_required": True,
        "allowed_args": {"order_number", "reason"},
        "label": "Preparing cancellation request",
        "handler": _tool_propose_cancel_order,
        "schema": {
            "type": "function",
            "function": {
                "name": "propose_cancel_order",
                "description": (
                    "Propose cancelling one of the user's orders. "
                    "Requires user confirmation click before running."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "order_number": {"type": "string", "description": "Order number."},
                        "reason": {"type": "string", "description": "Optional reason."},
                    },
                    "required": ["order_number"],
                },
            },
        },
    },
}


def get_tool_schemas_for_user(user) -> list[dict]:
    is_auth = bool(user and user.is_authenticated)
    return [
        entry["schema"] for entry in TOOL_REGISTRY.values() if is_auth or not entry["auth_required"]
    ]


def dispatch_tool(name: str, raw_args: dict | None, *, user, session, request):
    entry = TOOL_REGISTRY.get(name)
    if entry is None:
        return {"error": f"Unknown tool: {name}."}, {}, None

    if entry["auth_required"] and not (user and user.is_authenticated):
        return (
            {"error": "Sign in is required to access your personal account information."},
            {},
            None,
        )

    cleaned_args = _pick_allowed(raw_args, entry["allowed_args"])
    return entry["handler"](cleaned_args, user=user, session=session, request=request)
