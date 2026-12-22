import re
from decimal import Decimal, InvalidOperation

ORDER_NUMBER_RE = re.compile(r"\b(KM-[A-Z0-9]+-[A-Z0-9]+)\b", re.IGNORECASE)
SKU_RE = re.compile(r"\b([A-Z]{2,}-[A-Z0-9]{2,}-[A-Z0-9]{2,}(?:-[A-Z0-9]+)?)\b", re.IGNORECASE)

_NUM = r"(\d[\d,]*(?:\.\d{1,2})?)"
_CUR = r"(?:₹|rs\.?|inr)?"
_OPT_CUR = r"(?:\s*(?:₹|rs\.?|inr|rupees?))?"

_RANGE_PATTERNS = [
    re.compile(
        rf"\bbetween\s*{_CUR}\s*{_NUM}\s*(?:and|to|-)\s*{_CUR}\s*{_NUM}{_OPT_CUR}",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\bfrom\s*{_CUR}\s*{_NUM}\s*(?:to|till|until|-)\s*{_CUR}\s*{_NUM}{_OPT_CUR}",
        re.IGNORECASE,
    ),
    re.compile(
        rf"{_CUR}\s*{_NUM}\s*(?:la\s*irundhu|mudhal|to|-)\s*{_CUR}\s*{_NUM}"
        rf"\s*(?:varaikum|varai|{_OPT_CUR.strip()})",
        re.IGNORECASE,
    ),
]

_MAX_PATTERNS = [
    re.compile(
        rf"\b(?:under|below|less\s+than|within|upto|up\s+to|at\s+most|max(?:imum)?|<=)"
        rf"\s*{_CUR}\s*{_NUM}{_OPT_CUR}",
        re.IGNORECASE,
    ),
    re.compile(
        rf"{_CUR}\s*{_NUM}\s*(?:₹|rs\.?|inr|rupees?)?\s*"
        rf"(?:ku\s*kulla|ukku\s*kulla|kulla|keela|ku\s*keela|"
        rf"or\s+less|or\s+below|and\s+below|under|below)\b",
        re.IGNORECASE,
    ),
]

_MIN_PATTERNS = [
    re.compile(
        rf"\b(?:above|over|more\s+than|greater\s+than|at\s+least|min(?:imum)?|starting\s+from|>=)"
        rf"\s*{_CUR}\s*{_NUM}{_OPT_CUR}",
        re.IGNORECASE,
    ),
    re.compile(
        rf"{_CUR}\s*{_NUM}\s*(?:₹|rs\.?|inr|rupees?)?\s*"
        rf"(?:ku\s*mela|ukku\s*mela|ku\s*mel|mela|or\s+more|or\s+above|and\s+above|above|over)\b",
        re.IGNORECASE,
    ),
]

_FILLER_WORDS = {
    "a",
    "all",
    "an",
    "and",
    "any",
    "anything",
    "are",
    "available",
    "buy",
    "can",
    "cheap",
    "cost",
    "do",
    "en",
    "enakku",
    "enoda",
    "find",
    "for",
    "get",
    "has",
    "have",
    "i",
    "in",
    "inr",
    "iruka",
    "irukaa",
    "irukku",
    "iruku",
    "is",
    "item",
    "items",
    "kudu",
    "ku",
    "kulla",
    "la",
    "list",
    "looking",
    "me",
    "mela",
    "my",
    "of",
    "on",
    "ones",
    "option",
    "options",
    "or",
    "please",
    "price",
    "priced",
    "prices",
    "product",
    "products",
    "rs",
    "rupee",
    "rupees",
    "search",
    "shop",
    "show",
    "some",
    "stock",
    "store",
    "the",
    "there",
    "to",
    "under",
    "above",
    "below",
    "between",
    "over",
    "upto",
    "venum",
    "want",
    "what",
    "which",
    "with",
    "within",
    "you",
}

_FACTUAL_KEYWORDS = (
    "price",
    "cost",
    "how much",
    "evlo",
    "stock",
    "available",
    "left",
    "order",
    "status",
    "deliver",
    "shipping",
    "return",
    "refund",
    "coupon",
    "promo",
    "discount",
    "voucher",
    "cart",
    "bag",
    "basket",
    "wishlist",
    "saved",
    "address",
    "profile",
    "account",
    "tracking",
    "cancel",
    "payment",
    "cod",
    "razorpay",
    "size",
    "sku",
    "rating",
    "review",
    "policy",
)

_ORDER_STATUS_WORDS = ("pending", "confirmed", "packed", "shipped", "delivered", "cancelled")


def _parse_amount(raw: str) -> Decimal | None:
    cleaned = raw.replace(",", "").strip()
    if not cleaned:
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    if value < 0:
        return None
    return value


def format_inr(raw_value) -> str:
    try:
        value = Decimal(str(raw_value))
    except (InvalidOperation, TypeError, ValueError):
        return f"₹{raw_value}"
    quantized = value.quantize(Decimal("0.01"))
    if quantized == quantized.to_integral_value():
        return f"₹{int(quantized):,}"
    return f"₹{quantized:,.2f}"


def _scrub_order_numbers(text: str) -> str:
    return ORDER_NUMBER_RE.sub(" ", text)


def parse_price_filters(text: str) -> dict[str, str]:
    scrubbed = _scrub_order_numbers(text or "")
    for pattern in _RANGE_PATTERNS:
        match = pattern.search(scrubbed)
        if match:
            low = _parse_amount(match.group(1))
            high = _parse_amount(match.group(2))
            if low is not None and high is not None:
                if low > high:
                    low, high = high, low
                return {"min_price": str(low), "max_price": str(high)}

    result: dict[str, str] = {}
    for pattern in _MAX_PATTERNS:
        match = pattern.search(scrubbed)
        if match:
            amount = _parse_amount(match.group(1))
            if amount is not None:
                result["max_price"] = str(amount)
                break

    for pattern in _MIN_PATTERNS:
        match = pattern.search(scrubbed)
        if match:
            amount = _parse_amount(match.group(1))
            if amount is not None:
                result["min_price"] = str(amount)
                break

    if "min_price" in result and "max_price" in result:
        if Decimal(result["min_price"]) > Decimal(result["max_price"]):
            result["min_price"], result["max_price"] = result["max_price"], result["min_price"]
    return result


def strip_price_phrases(text: str) -> str:
    cleaned = _scrub_order_numbers(text or "")
    for pattern in (*_RANGE_PATTERNS, *_MAX_PATTERNS, *_MIN_PATTERNS):
        cleaned = pattern.sub(" ", cleaned)
    return cleaned


def extract_search_query(text: str) -> str:
    without_prices = strip_price_phrases(text)
    without_symbols = re.sub(r"[^a-zA-Z0-9\s-]", " ", without_prices)
    words = []
    for raw_word in without_symbols.split():
        word = raw_word.strip("-").lower()
        if not word or word in _FILLER_WORDS:
            continue
        if word.isdigit():
            continue
        words.append(word)
    return " ".join(words[:5])


def _extract_quantity(text: str) -> int:
    match = re.search(r"\b(?:add|put|qty|quantity)\s+(\d{1,2})\b", text, re.IGNORECASE)
    if match:
        return max(1, min(20, int(match.group(1))))
    return 1


def _extract_order_status(text_lower: str) -> str:
    for status in _ORDER_STATUS_WORDS:
        if re.search(rf"\b{status}\b", text_lower):
            return status
    return ""


def _describe_price_filters(price_filters: dict[str, str] | None) -> str:
    if not price_filters:
        return ""
    min_price = price_filters.get("min_price")
    max_price = price_filters.get("max_price")
    if min_price is not None and max_price is not None:
        return f"between {format_inr(min_price)} and {format_inr(max_price)}"
    if max_price is not None:
        return f"under {format_inr(max_price)}"
    if min_price is not None:
        return f"above {format_inr(min_price)}"
    return ""


def detect_direct_intent(text: str) -> tuple[str, dict] | None:
    raw = (text or "").strip()
    if not raw:
        return None
    lower = raw.lower()

    order_match = ORDER_NUMBER_RE.search(raw)
    if order_match:
        order_number = order_match.group(1).upper()
        if re.search(r"\bcancel\b|\bvendam\b", lower):
            return ("propose_cancel_order", {"order_number": order_number})
        return ("get_order_status", {"order_number": order_number})

    sku_match = SKU_RE.search(raw)
    if sku_match and not sku_match.group(1).upper().startswith("KM-"):
        if re.search(r"\b(add|put|podu|buy)\b", lower) and re.search(
            r"\b(cart|bag|basket)\b", lower
        ):
            return (
                "propose_add_to_cart",
                {"sku": sku_match.group(1).upper(), "quantity": _extract_quantity(raw)},
            )

    if re.search(r"\b(cart|basket|shopping bag|in my bag|my bag|bag la)\b", lower):
        if re.search(r"\b(add|put|podu)\b", lower):
            # Let the LLM pick propose_add_to_cart when no SKU was given directly.
            return None
        return ("get_my_cart", {})

    if re.search(r"\b(wishlist|wish list|saved items?|favourites|favorites|save panna)\b", lower):
        return ("get_my_wishlist", {})

    if re.search(r"\b(coupons?|promo(?: code)?|discount codes?|vouchers?|offer codes?)\b", lower):
        return ("get_available_coupons", {})

    if re.search(
        r"\b(orders?|past purchases?|purchased|bought|order history|track(?:ing)?|parcel|"
        r"enoda order|my purchases?)\b",
        lower,
    ):
        args = {}
        status = _extract_order_status(lower)
        if status:
            args["status"] = status
        return ("get_my_orders", args)

    if re.search(
        r"\b(return policy|refund policy|shipping policy|shipping fee|shipping charge|"
        r"delivery charge|free shipping|return window|cancellation policy|cancel policy|"
        r"payment methods?|cod available|support email|contact email|store policy|policies|"
        r"shipping cost|how much is shipping)\b",
        lower,
    ):
        return ("get_store_policies", {})

    if re.search(
        r"\b(my address(?:es)?|saved address(?:es)?|delivery address(?:es)?|"
        r"shipping address(?:es)?)\b",
        lower,
    ):
        return ("get_my_addresses", {})

    if re.search(r"\b(my profile|my account|my email|my phone|who am i)\b", lower):
        return ("get_my_profile", {})

    price_filters = parse_price_filters(raw)
    if price_filters:
        query = extract_search_query(raw)
        args = {**price_filters}
        if query:
            args["query"] = query
        return ("search_products", args)

    return None


def is_factual_question(text: str) -> bool:
    lower = (text or "").lower()
    if ORDER_NUMBER_RE.search(text or "") or parse_price_filters(text or ""):
        return True
    return any(keyword in lower for keyword in _FACTUAL_KEYWORDS)


def format_tool_reply(
    tool_name: str,
    payload: dict,
    *,
    tool_args: dict | None = None,
    price_filters: dict[str, str] | None = None,
) -> str:
    args = tool_args or {}
    if not isinstance(payload, dict):
        return "I could not read that store data right now."

    error = payload.get("error")
    if error:
        if "Sign in is required" in str(error):
            return (
                "Please sign in to access your orders, cart, wishlist, "
                "addresses, profile, or coupons."
            )
        variants = payload.get("variants")
        if variants:
            lines = [str(error)]
            for v in variants:
                label = " / ".join(part for part in (v.get("color"), v.get("size")) if part)
                stock = (
                    f"{v['stock_qty']} in stock" if v.get("stock_qty", 0) > 0 else "Out of stock"
                )
                lines.append(
                    f"- {v['sku']}"
                    + (f" ({label})" if label else "")
                    + f" — {format_inr(v['price_inr'])} ({stock})"
                )
            return "\n".join(lines)
        return str(error)

    if tool_name == "search_products":
        products = payload.get("products") or []
        effective_prices = price_filters or {
            k: str(args[k]) for k in ("min_price", "max_price") if k in args and args[k] is not None
        }
        price_desc = _describe_price_filters(effective_prices)
        query = (args.get("query") or "").strip()
        qualifiers = []
        if price_desc:
            qualifiers.append(price_desc)
        if query:
            qualifiers.append(f'matching "{query}"')
        suffix = f" {' '.join(qualifiers)}" if qualifiers else ""
        if not products:
            return f"I could not find any active products{suffix}."
        lines = [f"Found {len(products)} product{'s' if len(products) != 1 else ''}{suffix}:"]
        for p in products:
            stock_text = (
                f"In stock ({p['stock_qty']} left)" if p.get("in_stock") else "Out of stock"
            )
            lines.append(f"- {p['name']} — {format_inr(p['min_price_inr'])} ({stock_text})")
        return "\n".join(lines)

    if tool_name == "get_product_details":
        lines = [payload.get("name", "Product")]
        meta = " | ".join(part for part in (payload.get("brand"), payload.get("category")) if part)
        if meta:
            lines.append(meta)
        rating = payload.get("rating_summary") or {}
        if rating.get("count"):
            lines.append(f"Rating: {rating['average']}/5 ({rating['count']} review(s))")
        variants = payload.get("variants") or []
        if variants:
            lines.append("Variants:")
            for v in variants:
                label = " / ".join(part for part in (v.get("color"), v.get("size")) if part)
                stock = (
                    f"{v['stock_qty']} in stock" if v.get("stock_qty", 0) > 0 else "Out of stock"
                )
                lines.append(
                    f"- {v['sku']}"
                    + (f" ({label})" if label else "")
                    + f" — {format_inr(v['price_inr'])} ({stock})"
                )
        return "\n".join(lines)

    if tool_name == "get_store_policies":
        methods = ", ".join(payload.get("payment_methods") or []) or "Not listed"
        lines = [
            f"{payload.get('store_name', 'Kora Market')} store policies:",
            f"- Shipping fee: {format_inr(payload.get('shipping_fee_inr', '0'))}",
            (
                "- Free shipping threshold: "
                f"{format_inr(payload.get('free_shipping_threshold_inr', '0'))}"
            ),
            f"- Return window: {payload.get('return_window_days')} days for delivered items",
            f"- Cancellation: {payload.get('cancellation_policy', '')}",
            f"- Payment methods: {methods}",
            f"- Contact: {payload.get('contact_email', '')}",
        ]
        if payload.get("contact_phone"):
            lines.append(f"- Phone: {payload['contact_phone']}")
        return "\n".join(lines)

    if tool_name == "get_my_orders":
        orders = payload.get("orders") or []
        status_filter = (args.get("status") or "").strip()
        if not orders:
            if status_filter:
                return f"You have no {status_filter} orders."
            return "You have no orders yet."
        lines = [f"You have {len(orders)} recent order{'s' if len(orders) != 1 else ''}:"]
        for o in orders:
            tracking = f", tracking: {o['tracking_number']}" if o.get("tracking_number") else ""
            lines.append(
                f"- {o['order_number']}: {o['status']} | "
                f"{format_inr(o['total_amount'])} | "
                f"{o['payment_method'].upper()} ({o['payment_status']}) | "
                f"{o['item_count']} item{'s' if o['item_count'] != 1 else ''}{tracking}"
            )
        return "\n".join(lines)

    if tool_name == "get_order_status":
        lines = [
            f"Order {payload['order_number']}: {payload['status']}",
            f"- Total: {format_inr(payload['total_amount_inr'])}",
            f"- Payment: {payload['payment_method'].upper()} ({payload['payment_status']})",
            f"- Can cancel: {'Yes' if payload.get('can_cancel') else 'No'}",
        ]
        if payload.get("tracking_number"):
            lines.append(f"- Tracking number: {payload['tracking_number']}")
        items = payload.get("items") or []
        if items:
            lines.append("Items:")
            for item in items:
                label = f" ({item['variant']})" if item.get("variant") else ""
                lines.append(
                    f"- {item['qty']} x {item['name']}{label} — "
                    f"{format_inr(item['unit_price_inr'])} each"
                )
        returns = payload.get("returns") or []
        if returns:
            ret_text = ", ".join(f"{r['qty']} ({r['status']})" for r in returns)
            lines.append(f"Returns: {ret_text}")
        return "\n".join(lines)

    if tool_name == "get_my_cart":
        items = payload.get("items") or []
        if not items:
            return "Your cart is empty."
        lines = [f"Your cart has {payload.get('total_quantity', len(items))} item(s):"]
        for item in items:
            label = f" ({item['variant']})" if item.get("variant") else ""
            lines.append(
                f"- {item['qty']} x {item['product_name']}{label} — "
                f"{format_inr(item['line_total_inr'])}"
            )
        lines.append(f"Subtotal: {format_inr(payload['subtotal_inr'])}")
        lines.append(f"Shipping: {format_inr(payload['shipping_fee_inr'])}")
        lines.append(f"Estimated total: {format_inr(payload['estimated_total_inr'])}")
        return "\n".join(lines)

    if tool_name == "get_my_wishlist":
        items = payload.get("items") or []
        if not items:
            return "Your wishlist is empty."
        lines = [f"Your wishlist has {len(items)} item{'s' if len(items) != 1 else ''}:"]
        for item in items:
            stock = "In stock" if item.get("in_stock") else "Out of stock"
            lines.append(f"- {item['name']} — {format_inr(item['min_price_inr'])} ({stock})")
        return "\n".join(lines)

    if tool_name == "get_my_addresses":
        addresses = payload.get("addresses") or []
        if not addresses:
            return "You have no saved delivery addresses."
        lines = [f"You have {len(addresses)} saved address{'es' if len(addresses) != 1 else ''}:"]
        for addr in addresses:
            default_tag = " (Default)" if addr.get("is_default") else ""
            lines.append(
                f"- {addr['label']}{default_tag}: {addr['recipient_name']}, "
                f"{addr['line1']}, {addr['city']}, {addr['state']} {addr['postal_code']}"
            )
        return "\n".join(lines)

    if tool_name == "get_my_profile":
        verified = "Yes" if payload.get("is_email_verified") else "No"
        lines = [
            f"Name: {payload.get('full_name', '')}",
            f"Email: {payload.get('email', '')} (verified: {verified})",
        ]
        if payload.get("phone"):
            lines.append(f"Phone: {payload['phone']}")
        lines.append(f"Role: {payload.get('role', '')}")
        lines.append(f"Member since: {payload.get('member_since', '')}")
        return "\n".join(lines)

    if tool_name == "get_available_coupons":
        coupons = payload.get("coupons") or []
        if not coupons:
            return "There are no active coupons available right now."
        lines = [f"Available coupons ({len(coupons)}):"]
        for c in coupons:
            if c["discount_type"] == "percent":
                value_str = f"{Decimal(str(c['discount_value'])).normalize()}% off"
            else:
                value_str = f"{format_inr(c['discount_value'])} off"
            extras = [f"min order {format_inr(c['min_order_amount_inr'])}"]
            if c.get("max_discount_amount_inr"):
                extras.append(f"max discount {format_inr(c['max_discount_amount_inr'])}")
            extras.append(f"expires {c['expires_at']}")
            lines.append(f"- {c['code']}: {value_str} ({', '.join(extras)})")
        return "\n".join(lines)

    if tool_name == "propose_add_to_cart":
        return f"Ready to update your cart: {payload.get('summary', '')}. Click Confirm to add it."

    if tool_name == "propose_cancel_order":
        return (
            f"Ready to cancel your order: {payload.get('summary', '')}. Click Confirm to cancel it."
        )

    return "Here is what I found from your store data."
