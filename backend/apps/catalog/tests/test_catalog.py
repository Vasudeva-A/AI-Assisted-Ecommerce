import shutil
import tempfile
from decimal import Decimal

from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.catalog.models import Brand, Category, Product, ProductImage, ProductVariant


class CatalogApiTests(APITestCase):
    def setUp(self):
        self.parent_cat = Category.objects.create(name="Apparel", slug="apparel", sort_order=1)
        self.child_cat = Category.objects.create(
            name="Outerwear", slug="outerwear", parent=self.parent_cat, sort_order=2
        )
        self.inactive_cat = Category.objects.create(
            name="Hidden Cat", slug="hidden-cat", is_active=False
        )
        self.brand_a = Brand.objects.create(name="Kora", slug="kora")
        self.brand_b = Brand.objects.create(name="Fieldwork", slug="fieldwork")
        self.inactive_brand = Brand.objects.create(name="Retired", slug="retired", is_active=False)

        self.product_1 = self._create_product(
            name="Linen Overshirt",
            slug="linen-overshirt",
            category=self.child_cat,
            brand=self.brand_a,
            price="2500.00",
            sku="K-LIN-1",
            stock=10,
            is_featured=True,
        )
        self.product_2 = self._create_product(
            name="Canvas Tote",
            slug="canvas-tote",
            category=self.parent_cat,
            brand=self.brand_b,
            price="1200.00",
            sku="F-TOT-1",
            stock=0,
            is_featured=True,
        )
        self.inactive_product = self._create_product(
            name="Secret Draft",
            slug="secret-draft",
            category=self.parent_cat,
            brand=self.brand_a,
            price="999.00",
            sku="K-SEC-1",
            stock=5,
            is_active=False,
        )
        self.hidden_cat_product = self._create_product(
            name="Hidden Cat Item",
            slug="hidden-cat-item",
            category=self.inactive_cat,
            brand=self.brand_a,
            price="1000.00",
            sku="K-HCAT-1",
            stock=5,
        )
        self.hidden_brand_product = self._create_product(
            name="Hidden Brand Item",
            slug="hidden-brand-item",
            category=self.parent_cat,
            brand=self.inactive_brand,
            price="1000.00",
            sku="K-HBR-1",
            stock=5,
        )

    def _create_product(
        self,
        *,
        name: str,
        slug: str,
        category: Category,
        brand: Brand,
        price: str,
        sku: str,
        stock: int,
        is_active: bool = True,
        is_featured: bool = False,
    ) -> Product:
        product = Product.objects.create(
            name=name,
            slug=slug,
            category=category,
            brand=brand,
            base_price=Decimal(price),
            is_active=is_active,
            is_featured=is_featured,
        )
        ProductVariant.objects.create(
            product=product,
            sku=sku,
            color="Olive",
            size="M",
            price=Decimal(price),
            stock_qty=stock,
        )
        return product

    def test_inactive_items_never_appear_in_public_apis(self):
        hidden_slugs = {"secret-draft", "hidden-cat-item", "hidden-brand-item"}

        home = self.client.get(reverse("catalog-home"))
        self.assertEqual(home.status_code, status.HTTP_200_OK)
        home_slugs = {p["slug"] for p in home.data["featured_products"]} | {
            p["slug"] for p in home.data["newest_products"]
        }
        self.assertTrue(hidden_slugs.isdisjoint(home_slugs))

        listing = self.client.get(reverse("catalog-product-list"))
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        list_slugs = {p["slug"] for p in listing.data["results"]}
        self.assertEqual(list_slugs, {"linen-overshirt", "canvas-tote"})

        for slug in hidden_slugs:
            detail = self.client.get(reverse("catalog-product-detail", args=[slug]))
            self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_filters_search_and_allowlisted_sorting(self):
        url = reverse("catalog-product-list")

        # Parent category includes child category products.
        by_parent = self.client.get(url, {"category": "apparel"})
        self.assertEqual(by_parent.data["count"], 2)

        by_child = self.client.get(url, {"category": "outerwear"})
        self.assertEqual([p["slug"] for p in by_child.data["results"]], ["linen-overshirt"])

        by_brand = self.client.get(url, {"brand": "fieldwork"})
        self.assertEqual([p["slug"] for p in by_brand.data["results"]], ["canvas-tote"])

        by_sku = self.client.get(url, {"q": "K-LIN-1"})
        self.assertEqual([p["slug"] for p in by_sku.data["results"]], ["linen-overshirt"])

        in_stock = self.client.get(url, {"in_stock": "true"})
        self.assertEqual([p["slug"] for p in in_stock.data["results"]], ["linen-overshirt"])

        price_range = self.client.get(url, {"min_price": "1500", "max_price": "3000"})
        self.assertEqual([p["slug"] for p in price_range.data["results"]], ["linen-overshirt"])

        bad_price = self.client.get(url, {"min_price": "abc"})
        self.assertEqual(bad_price.status_code, status.HTTP_400_BAD_REQUEST)

        asc = self.client.get(url, {"sort": "price_asc"})
        self.assertEqual(
            [p["slug"] for p in asc.data["results"]], ["canvas-tote", "linen-overshirt"]
        )
        desc = self.client.get(url, {"sort": "price_desc"})
        self.assertEqual(
            [p["slug"] for p in desc.data["results"]], ["linen-overshirt", "canvas-tote"]
        )

        # Invalid sort param must safely fall back without error.
        invalid_sort = self.client.get(url, {"sort": "nonexistent;DROP TABLE"})
        self.assertEqual(invalid_sort.status_code, status.HTTP_200_OK)

    def test_pagination_caps_page_size(self):
        for idx in range(55):
            self._create_product(
                name=f"Item {idx:02d}",
                slug=f"item-{idx:02d}",
                category=self.parent_cat,
                brand=self.brand_a,
                price="500.00",
                sku=f"BULK-{idx:02d}",
                stock=3,
            )

        resp = self.client.get(reverse("catalog-product-list"), {"page_size": 500})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["results"]), 48)
        self.assertEqual(resp.data["count"], 57)

    def test_query_counts_are_constant_no_n_plus_one(self):
        for idx in range(10):
            self._create_product(
                name=f"Perf Item {idx}",
                slug=f"perf-item-{idx}",
                category=self.child_cat if idx < 4 else self.parent_cat,
                brand=self.brand_a,
                price="1000.00",
                sku=f"PERF-{idx}",
                stock=5,
                is_featured=True,
            )

        # Listing endpoint: COUNT + SELECT products (joins/annotations) + PREFETCH images = 3.
        with self.assertNumQueries(3):
            resp = self.client.get(reverse("catalog-product-list"), {"page_size": 12})
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(len(resp.data["results"]), 12)

        # Detail endpoint: product + active variants + images + related + related images = 5.
        with self.assertNumQueries(5):
            detail = self.client.get(reverse("catalog-product-detail", args=["linen-overshirt"]))
            self.assertEqual(detail.status_code, status.HTTP_200_OK)

        # Home endpoint: categories + brands + featured (+images) + newest (+images)
        # + banners + cached site_settings = 7 (or 8 if site_settings cache is cold).
        from apps.dashboard.settings_service import get_site_settings

        get_site_settings()
        with self.assertNumQueries(7):
            home = self.client.get(reverse("catalog-home"))
            self.assertEqual(home.status_code, status.HTTP_200_OK)


class CatalogSeedTests(APITestCase):
    def test_seed_catalog_is_idempotent(self):
        temp_media = tempfile.mkdtemp()
        try:
            with override_settings(MEDIA_ROOT=temp_media):
                call_command("seed_catalog", verbosity=0)
                first_counts = (
                    Category.objects.count(),
                    Brand.objects.count(),
                    Product.objects.count(),
                    ProductVariant.objects.count(),
                    ProductImage.objects.count(),
                )
                call_command("seed_catalog", verbosity=0)
                second_counts = (
                    Category.objects.count(),
                    Brand.objects.count(),
                    Product.objects.count(),
                    ProductVariant.objects.count(),
                    ProductImage.objects.count(),
                )
                self.assertEqual(first_counts, second_counts)
                self.assertGreater(first_counts[2], 10)
        finally:
            shutil.rmtree(temp_media, ignore_errors=True)
