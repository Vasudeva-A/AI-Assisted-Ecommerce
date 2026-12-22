from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.cart.models import Cart, CartItem
from apps.cart.services import CART_COOKIE_NAME
from apps.catalog.models import Brand, Category, Product, ProductVariant


class CartAndWishlistTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf_token = self.client.get(reverse("auth-csrf")).data["csrfToken"]

        self.user_a = User.objects.create_user(
            email="cart_a@example.com",
            full_name="Cart A",
            password="StrongPassword!123",
        )
        self.user_b = User.objects.create_user(
            email="cart_b@example.com",
            full_name="Cart B",
            password="StrongPassword!123",
        )

        self.category = Category.objects.create(name="Apparel", slug="apparel")
        self.brand = Brand.objects.create(name="Kora", slug="kora")
        self.product_1 = Product.objects.create(
            name="Linen Shirt",
            slug="linen-shirt",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("1000.00"),
        )
        self.variant_1 = ProductVariant.objects.create(
            product=self.product_1,
            sku="LIN-1",
            color="Olive",
            size="M",
            price=Decimal("1000.00"),
            stock_qty=5,
        )
        self.product_2 = Product.objects.create(
            name="Cotton Cap",
            slug="cotton-cap",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("500.00"),
        )
        self.variant_2 = ProductVariant.objects.create(
            product=self.product_2,
            sku="CAP-1",
            color="Navy",
            size="OS",
            price=Decimal("500.00"),
            stock_qty=4,
        )
        self.inactive_product = Product.objects.create(
            name="Hidden",
            slug="hidden",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("300.00"),
            is_active=False,
        )
        self.inactive_variant = ProductVariant.objects.create(
            product=self.inactive_product,
            sku="HID-1",
            price=Decimal("300.00"),
            stock_qty=10,
        )

    def post_csrf(self, url, data=None):
        return self.client.post(url, data or {}, format="json", HTTP_X_CSRFTOKEN=self.csrf_token)

    def patch_csrf(self, url, data=None):
        return self.client.patch(url, data or {}, format="json", HTTP_X_CSRFTOKEN=self.csrf_token)

    def delete_csrf(self, url):
        return self.client.delete(url, HTTP_X_CSRFTOKEN=self.csrf_token)

    def login_as(self, user):
        resp = self.post_csrf(
            reverse("auth-login"),
            {"email": user.email, "password": "StrongPassword!123"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return resp

    def test_guest_cart_crud_and_stock_validation(self):
        # Cannot add inactive variant.
        bad = self.post_csrf(
            reverse("cart-items-add"),
            {"variant_id": str(self.inactive_variant.id), "quantity": 1},
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Add valid item creates guest cart cookie.
        added = self.post_csrf(
            reverse("cart-items-add"),
            {"variant_id": str(self.variant_1.id), "quantity": 2},
        )
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        self.assertIn(CART_COOKIE_NAME, added.cookies)
        self.assertEqual(added.data["subtotal"], "2000.00")
        self.assertEqual(added.data["shipping_fee"], "0.00")
        item_id = added.data["items"][0]["id"]

        # Exceeding stock is rejected.
        too_many = self.patch_csrf(reverse("cart-item-detail", args=[item_id]), {"quantity": 9})
        self.assertEqual(too_many.status_code, status.HTTP_400_BAD_REQUEST)

        # Updating quantity recalculates totals server-side (below free shipping threshold).
        updated = self.patch_csrf(reverse("cart-item-detail", args=[item_id]), {"quantity": 1})
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["subtotal"], "1000.00")
        self.assertEqual(updated.data["shipping_fee"], "99.00")
        self.assertEqual(updated.data["estimated_total"], "1099.00")

        removed = self.delete_csrf(reverse("cart-item-detail", args=[item_id]))
        self.assertEqual(removed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(removed.data["items"]), 0)

    def test_guest_cart_merges_into_user_cart_on_login_and_caps_stock(self):
        # User A already has 3 of variant_1 in their saved cart.
        user_cart = Cart.objects.create(user=self.user_a)
        CartItem.objects.create(cart=user_cart, variant=self.variant_1, quantity=3)

        # Guest adds 4 of variant_1 (combined 7 > stock 5 -> caps at 5) and 2 of variant_2.
        self.post_csrf(
            reverse("cart-items-add"),
            {"variant_id": str(self.variant_1.id), "quantity": 4},
        )
        self.post_csrf(
            reverse("cart-items-add"),
            {"variant_id": str(self.variant_2.id), "quantity": 2},
        )
        guest_token = self.client.cookies[CART_COOKIE_NAME].value

        login_resp = self.login_as(self.user_a)
        self.assertEqual(login_resp.cookies[CART_COOKIE_NAME].value, "")
        self.assertFalse(Cart.objects.filter(guest_token=guest_token).exists())

        cart_resp = self.client.get(reverse("cart-detail"))
        self.assertEqual(cart_resp.status_code, status.HTTP_200_OK)
        qty_by_variant = {i["variant_id"]: i["quantity"] for i in cart_resp.data["items"]}
        self.assertEqual(qty_by_variant[str(self.variant_1.id)], 5)
        self.assertEqual(qty_by_variant[str(self.variant_2.id)], 2)

    def test_cross_user_cart_and_wishlist_isolation(self):
        self.login_as(self.user_a)
        added = self.post_csrf(
            reverse("cart-items-add"),
            {"variant_id": str(self.variant_1.id), "quantity": 1},
        )
        item_a_id = added.data["items"][0]["id"]

        wish_add = self.post_csrf(
            reverse("wishlist-list-create"),
            {"product_id": str(self.product_1.id)},
        )
        self.assertEqual(wish_add.status_code, status.HTTP_201_CREATED)

        # Switch to User B.
        self.post_csrf(reverse("auth-logout"))
        self.login_as(self.user_b)

        self.assertEqual(
            self.patch_csrf(
                reverse("cart-item-detail", args=[item_a_id]), {"quantity": 2}
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.delete_csrf(reverse("cart-item-detail", args=[item_a_id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # User B wishlist is empty and cannot delete User A's wishlist item.
        wish_b = self.client.get(reverse("wishlist-list-create"))
        self.assertEqual(len(wish_b.data["items"]), 0)
        self.assertEqual(
            self.delete_csrf(reverse("wishlist-detail", args=[self.product_1.id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_cart_and_wishlist_query_counts(self):
        self.login_as(self.user_a)
        self.post_csrf(
            reverse("cart-items-add"), {"variant_id": str(self.variant_1.id), "quantity": 1}
        )
        self.post_csrf(
            reverse("cart-items-add"), {"variant_id": str(self.variant_2.id), "quantity": 1}
        )
        self.post_csrf(reverse("wishlist-list-create"), {"product_id": str(self.product_1.id)})
        self.post_csrf(reverse("wishlist-list-create"), {"product_id": str(self.product_2.id)})

        # Cart GET: user + cart + items (joined) + prefetched images = 4.
        with self.assertNumQueries(4):
            self.assertEqual(self.client.get(reverse("cart-detail")).status_code, 200)

        # Wishlist GET: user + items (joined/annotated) + prefetched images = 3.
        with self.assertNumQueries(3):
            self.assertEqual(self.client.get(reverse("wishlist-list-create")).status_code, 200)
