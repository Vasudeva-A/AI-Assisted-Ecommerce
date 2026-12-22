import io
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont

from apps.catalog.models import Brand, Category, Product, ProductImage, ProductVariant

CATEGORIES = [
    {
        "slug": "apparel",
        "name": "Apparel",
        "description": "Everyday essentials cut from breathable natural fabrics.",
        "sort_order": 1,
        "palette": ("#e9e2d6", "#1f3a3d"),
    },
    {
        "slug": "footwear",
        "name": "Footwear",
        "description": "Cushioned silhouettes designed for long city walks.",
        "sort_order": 2,
        "palette": ("#dce5e4", "#243b3e"),
    },
    {
        "slug": "bags-accessories",
        "name": "Bags & Accessories",
        "description": "Canvas totes, leather wallets, and carry goods.",
        "sort_order": 3,
        "palette": ("#eadfd7", "#5a3d2b"),
    },
    {
        "slug": "home-living",
        "name": "Home & Living",
        "description": "Ceramics, throws, and calm desk objects.",
        "sort_order": 4,
        "palette": ("#e6e8e1", "#334139"),
    },
    {
        "slug": "outerwear",
        "name": "Outerwear",
        "parent": "apparel",
        "description": "Lightweight jackets and overshirts for changing weather.",
        "sort_order": 5,
        "palette": ("#dfe3e8", "#2d3748"),
    },
    {
        "slug": "knitwear",
        "name": "Knitwear",
        "parent": "apparel",
        "description": "Soft merino and cotton knits for layering.",
        "sort_order": 6,
        "palette": ("#efe6de", "#4a3c31"),
    },
]

BRANDS = [
    {"slug": "kora-studio", "name": "Kora Studio"},
    {"slug": "loom-and-clay", "name": "Loom & Clay"},
    {"slug": "fieldwork", "name": "Fieldwork"},
    {"slug": "north-atelier", "name": "North Atelier"},
    {"slug": "solis-goods", "name": "Solis Goods"},
]

PRODUCTS = [
    {
        "slug": "relaxed-linen-overshirt",
        "name": "Relaxed Linen Overshirt",
        "category": "outerwear",
        "brand": "kora-studio",
        "base_price": "2890.00",
        "is_featured": True,
        "description": (
            "Midweight European flax linen overshirt with corozo nut buttons, "
            "dropped shoulders, and deep patch pockets."
        ),
        "palette": ("#e7e1d5", "#1f3a3d"),
        "variants": [
            ("KRS-LIN-OLV-M", "Olive", "M", "2890.00", "3490.00", 14),
            ("KRS-LIN-OLV-L", "Olive", "L", "2890.00", "3490.00", 9),
            ("KRS-LIN-OAT-M", "Oatmeal", "M", "2990.00", "3490.00", 4),
        ],
    },
    {
        "slug": "organic-cotton-crewneck",
        "name": "Organic Cotton Crewneck",
        "category": "knitwear",
        "brand": "kora-studio",
        "base_price": "1990.00",
        "is_featured": True,
        "description": "Combed organic cotton sweater with ribbed cuffs and a structured collar.",
        "palette": ("#e3e7e4", "#27403e"),
        "variants": [
            ("KRS-CRW-SAG-S", "Sage", "S", "1990.00", "2490.00", 18),
            ("KRS-CRW-SAG-M", "Sage", "M", "1990.00", "2490.00", 12),
            ("KRS-CRW-CHR-L", "Charcoal", "L", "2090.00", "2590.00", 7),
        ],
    },
    {
        "slug": "heavyweight-canvas-tote",
        "name": "Heavyweight Canvas Tote",
        "category": "bags-accessories",
        "brand": "fieldwork",
        "base_price": "1650.00",
        "is_featured": True,
        "description": (
            "18oz waxed cotton canvas tote with reinforced base, laptop sleeve, and brass key clip."
        ),
        "palette": ("#e9dfd4", "#5c4033"),
        "variants": [
            ("FLW-TOT-NAT-OS", "Natural", "One Size", "1650.00", "1990.00", 25),
            ("FLW-TOT-ESP-OS", "Espresso", "One Size", "1750.00", "2190.00", 11),
        ],
    },
    {
        "slug": "suede-court-sneaker",
        "name": "Suede Court Sneaker",
        "category": "footwear",
        "brand": "north-atelier",
        "base_price": "4490.00",
        "is_featured": True,
        "description": "Low-profile suede sneaker on a natural gum cupsole with cork footbed.",
        "palette": ("#dfdeda", "#2e3133"),
        "variants": [
            ("NAT-SNK-SND-8", "Sand", "UK 8", "4490.00", "5290.00", 8),
            ("NAT-SNK-SND-9", "Sand", "UK 9", "4490.00", "5290.00", 5),
            ("NAT-SNK-INK-9", "Ink", "UK 9", "4690.00", "5490.00", 3),
        ],
    },
    {
        "slug": "stoneware-pour-over-set",
        "name": "Stoneware Pour-Over Set",
        "category": "home-living",
        "brand": "loom-and-clay",
        "base_price": "2250.00",
        "is_featured": True,
        "description": (
            "Wheel-thrown matte stoneware dripper and 600ml server finished in ash glaze."
        ),
        "palette": ("#ebe6df", "#463f3a"),
        "variants": [
            ("LMC-POU-ASH-600", "Ash White", "600ml", "2250.00", "2690.00", 16),
            ("LMC-POU-SLT-600", "Slate", "600ml", "2350.00", "2790.00", 6),
        ],
    },
    {
        "slug": "merino-ribbed-beanie",
        "name": "Merino Ribbed Beanie",
        "category": "bags-accessories",
        "brand": "north-atelier",
        "base_price": "1190.00",
        "is_featured": False,
        "description": "Extra-fine merino wool cuff beanie knitted in a dense fisherman rib.",
        "palette": ("#e5e1dc", "#2c3539"),
        "variants": [
            ("NAT-BNI-NAV-OS", "Navy", "One Size", "1190.00", "1490.00", 30),
            ("NAT-BNI-RST-OS", "Rust", "One Size", "1190.00", "1490.00", 19),
        ],
    },
    {
        "slug": "pleated-twill-trouser",
        "name": "Pleated Twill Trouser",
        "category": "apparel",
        "brand": "kora-studio",
        "base_price": "3190.00",
        "is_featured": True,
        "description": "Single-pleat cotton twill trousers with a gentle taper and side adjusters.",
        "palette": ("#e2ded6", "#3d3a34"),
        "variants": [
            ("KRS-TRS-KHK-30", "Khaki", "30", "3190.00", "3790.00", 9),
            ("KRS-TRS-KHK-32", "Khaki", "32", "3190.00", "3790.00", 14),
            ("KRS-TRS-OLV-32", "Olive", "32", "3290.00", "3890.00", 6),
        ],
    },
    {
        "slug": "vegetable-tanned-cardholder",
        "name": "Vegetable-Tanned Cardholder",
        "category": "bags-accessories",
        "brand": "solis-goods",
        "base_price": "1390.00",
        "is_featured": False,
        "description": (
            "Slim full-grain leather cardholder with four slots and a center folded-bill pocket."
        ),
        "palette": ("#ebd9c8", "#6f4518"),
        "variants": [
            ("SLS-CRD-TAN-OS", "Tan", "One Size", "1390.00", "1690.00", 22),
            ("SLS-CRD-BLK-OS", "Black", "One Size", "1390.00", "1690.00", 15),
        ],
    },
    {
        "slug": "waxed-field-jacket",
        "name": "Waxed Field Jacket",
        "category": "outerwear",
        "brand": "fieldwork",
        "base_price": "6290.00",
        "is_featured": True,
        "description": (
            "Weather-resistant dry-waxed cotton jacket lined in brushed flannel "
            "with storm flap collar."
        ),
        "palette": ("#d8dfd9", "#2a3d34"),
        "variants": [
            ("FLW-JKT-MOS-M", "Moss", "M", "6290.00", "7490.00", 5),
            ("FLW-JKT-MOS-L", "Moss", "L", "6290.00", "7490.00", 4),
        ],
    },
    {
        "slug": "chelsea-rain-boot",
        "name": "Chelsea Rain Boot",
        "category": "footwear",
        "brand": "fieldwork",
        "base_price": "3990.00",
        "is_featured": False,
        "description": "Natural matte rubber Chelsea boot with elastic gussets and lug sole.",
        "palette": ("#dde1e3", "#2b3033"),
        "variants": [
            ("FLW-BOT-BLK-8", "Black", "UK 8", "3990.00", "4590.00", 10),
            ("FLW-BOT-BLK-9", "Black", "UK 9", "3990.00", "4590.00", 7),
        ],
    },
    {
        "slug": "waffle-weave-throw",
        "name": "Waffle Weave Throw",
        "category": "home-living",
        "brand": "loom-and-clay",
        "base_price": "2690.00",
        "is_featured": False,
        "description": (
            "Oversized stonewashed cotton waffle throw blanket with hand-knotted fringe."
        ),
        "palette": ("#ece7e1", "#6c584c"),
        "variants": [
            ("LMC-THR-CLY-LG", "Clay", "150x200cm", "2690.00", "3290.00", 13),
            ("LMC-THR-CRM-LG", "Cream", "150x200cm", "2690.00", "3290.00", 9),
        ],
    },
    {
        "slug": "desk-organizer-tray",
        "name": "Walnut Desk Tray",
        "category": "home-living",
        "brand": "solis-goods",
        "base_price": "1790.00",
        "is_featured": True,
        "description": "Milled solid walnut catch-all tray finished with matte beeswax oil.",
        "palette": ("#e8dfd5", "#4f3a2d"),
        "variants": [
            ("SLS-TRY-WLN-OS", "Walnut", "Standard", "1790.00", "2190.00", 17),
        ],
    },
    {
        "slug": "brushed-wool-cardigan",
        "name": "Brushed Wool Cardigan",
        "category": "knitwear",
        "brand": "north-atelier",
        "base_price": "3890.00",
        "is_featured": False,
        "description": (
            "Relaxed V-neck cardigan spun from brushed lambswool with horn-effect buttons."
        ),
        "palette": ("#e4e1db", "#3c3a37"),
        "variants": [
            ("NAT-CDG-GRY-M", "Heather Grey", "M", "3890.00", "4590.00", 0),
            ("NAT-CDG-GRY-L", "Heather Grey", "L", "3890.00", "4590.00", 0),
        ],
    },
    {
        "slug": "everyday-poplin-shirt",
        "name": "Everyday Poplin Shirt",
        "category": "apparel",
        "brand": "kora-studio",
        "base_price": "2190.00",
        "is_featured": False,
        "description": (
            "Crisp long-staple cotton poplin button-down tailored for untucked or tucked wear."
        ),
        "palette": ("#e5eaee", "#2c3e50"),
        "variants": [
            ("KRS-POP-SKY-M", "Sky Blue", "M", "2190.00", "2590.00", 20),
            ("KRS-POP-WHT-L", "White", "L", "2190.00", "2590.00", 15),
        ],
    },
    {
        "slug": "minimalist-sling-pack",
        "name": "Minimalist Sling Pack",
        "category": "bags-accessories",
        "brand": "solis-goods",
        "base_price": "2490.00",
        "is_featured": False,
        "description": (
            "Water-repellent recycled nylon sling with quick-release buckle and hidden pocket."
        ),
        "palette": ("#dfe4e2", "#283635"),
        "variants": [
            ("SLS-SLG-STP-OS", "Storm Pine", "4L", "2490.00", "2990.00", 11),
            ("SLS-SLG-BLK-OS", "Black", "4L", "2490.00", "2990.00", 8),
        ],
    },
    {
        "slug": "archived-prototype-lamp",
        "name": "Archived Prototype Lamp",
        "category": "home-living",
        "brand": "loom-and-clay",
        "base_price": "5990.00",
        "is_featured": False,
        "is_active": False,
        "description": "Hidden sample item used to verify inactive products stay off public APIs.",
        "palette": ("#dcdcdc", "#333333"),
        "variants": [
            ("LMC-ARC-001", "Raw", "Standard", "5990.00", "6990.00", 2),
        ],
    },
]


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    stripped = color.lstrip("#")
    return tuple(int(stripped[i : i + 2], 16) for i in (0, 2, 4))


def render_placeholder_png(
    title: str, subtitle: str, bg_hex: str, fg_hex: str, alt_style: bool = False
) -> bytes:
    width, height = 800, 960
    bg = hex_to_rgb(bg_hex)
    fg = hex_to_rgb(fg_hex)
    accent = tuple(min(255, int(c * 0.85 + bg[idx] * 0.15)) for idx, c in enumerate(fg))

    image = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(image)

    # Simple geometric composition keeps local seed images crisp without external assets.
    if alt_style:
        draw.rectangle([90, 120, width - 90, height - 220], outline=accent, width=3)
        draw.ellipse([230, 260, 570, 600], fill=fg)
        draw.ellipse([300, 330, 500, 530], fill=bg)
    else:
        draw.rounded_rectangle([120, 140, width - 120, height - 250], radius=36, fill=accent)
        draw.ellipse([270, 260, 530, 520], fill=bg)

    font_large = ImageFont.load_default(size=34)
    font_small = ImageFont.load_default(size=20)
    short_title = title if len(title) <= 28 else f"{title[:25]}..."
    draw.text((80, height - 180), short_title, fill=fg, font=font_large)
    draw.text((80, height - 126), subtitle.upper(), fill=fg, font=font_small)

    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


class Command(BaseCommand):
    help = "Seed sample catalog categories, brands, products, variants, and local images."

    def handle(self, *args, **options):
        category_map = {}
        for item in CATEGORIES:
            parent = category_map.get(item.get("parent")) if item.get("parent") else None
            category, created = Category.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "name": item["name"],
                    "description": item["description"],
                    "parent": parent,
                    "sort_order": item["sort_order"],
                    "is_active": True,
                },
            )
            if not category.image:
                bg_hex, fg_hex = item["palette"]
                png = render_placeholder_png(item["name"], "Collection", bg_hex, fg_hex)
                category.image.save(f"{item['slug']}.png", ContentFile(png), save=True)
            category_map[item["slug"]] = category

        brand_map = {}
        for item in BRANDS:
            brand, _ = Brand.objects.update_or_create(
                slug=item["slug"],
                defaults={"name": item["name"], "is_active": True},
            )
            brand_map[item["slug"]] = brand

        for item in PRODUCTS:
            product, _ = Product.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "name": item["name"],
                    "category": category_map[item["category"]],
                    "brand": brand_map[item["brand"]],
                    "base_price": Decimal(item["base_price"]),
                    "description": item["description"],
                    "is_featured": item["is_featured"],
                    "is_active": item.get("is_active", True),
                },
            )

            for sku, color, size, price, mrp, stock_qty in item["variants"]:
                ProductVariant.objects.update_or_create(
                    sku=sku,
                    defaults={
                        "product": product,
                        "color": color,
                        "size": size,
                        "price": Decimal(price),
                        "mrp": Decimal(mrp) if mrp else None,
                        "stock_qty": stock_qty,
                        "is_active": True,
                    },
                )

            bg_hex, fg_hex = item["palette"]
            image_specs = [
                (0, True, f"{item['name']} front view", False),
                (1, False, f"{item['name']} detail view", True),
            ]
            for sort_order, is_primary, alt_text, alt_style in image_specs:
                existing = ProductImage.objects.filter(
                    product=product, sort_order=sort_order
                ).first()
                if existing is None:
                    png = render_placeholder_png(
                        item["name"],
                        item["brand"].replace("-", " "),
                        bg_hex,
                        fg_hex,
                        alt_style=alt_style,
                    )
                    product_image = ProductImage(
                        product=product,
                        alt_text=alt_text,
                        is_primary=is_primary,
                        sort_order=sort_order,
                    )
                    product_image.image.save(
                        f"{item['slug']}-{sort_order}.png", ContentFile(png), save=True
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {Category.objects.count()} categories, "
                f"{Brand.objects.count()} brands, "
                f"{Product.objects.count()} products, "
                f"{ProductVariant.objects.count()} variants, "
                f"{ProductImage.objects.count()} images."
            )
        )
