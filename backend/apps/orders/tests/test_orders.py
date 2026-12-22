from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Address, User
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.orders.models import Coupon, Order


class OrdersAndCheckoutTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf_token = self.client.get(reverse("auth-csrf")).data["csrfToken"]

        self.user_a = User.objects.create_user(
            email="buyer_a@example.com",
            full_name="Buyer A",
            password="StrongPassword!123",
        )
        self.user_b = User.objects.create_user(
            email="buyer_b@example.com",
            full_name="Buyer B",
            password="StrongPassword!123",
        )
        self.address_a = Address.objects.create(
            user=self.user_a,
            label="Home",
            recipient_name="Buyer A",
            phone="9999999999",
            line1="10 MG Road",
            city="Bengaluru",
            state="Karnataka",
            postal_code="560001",
            country="India",
            is_default=True,
        )
        self.address_b = Address.objects.create(
            user=self.user_b,
            label="Home",
            recipient_name="Buyer B",
            phone="8888888888",
            line1="22 Park St",
            city="Kolkata",
            state="West Bengal",
            postal_code="700016",
            country="India",
            is_default=True,
        )

        self.category = Category.objects.create(name="Apparel", slug="apparel")
        self.brand = Brand.objects.create(name="Kora", slug="kora")
        self.product = Product.objects.create(
            name="Linen Overshirt",
            slug="linen-overshirt",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("2000.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="LIN-M",
            color="Olive",
            size="M",
            price=Decimal("2000.00"),
            stock_qty=5,
        )

        now = timezone.now()
        self.percent_coupon = Coupon.objects.create(
            code="SAVE10",
            discount_type=Coupon.DiscountType.PERCENT,
            discount_value=Decimal("10.00"),
            min_order_amount=Decimal("1000.00"),
            max_discount_amount=Decimal("300.00"),
            usage_limit=2,
            starts_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=10),
        )
        self.expired_coupon = Coupon.objects.create(
            code="OLD50",
            discount_type=Coupon.DiscountType.PERCENT,
            discount_value=Decimal("50.00"),
            min_order_amount=Decimal("0.00"),
            starts_at=now - timedelta(days=10),
            expires_at=now - timedelta(days=1),
        )
        self.min_order_coupon = Coupon.objects.create(
            code="BIG500",
            discount_type=Coupon.DiscountType.FIXED,
            discount_value=Decimal("500.00"),
            min_order_amount=Decimal("5000.00"),
            starts_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=10),
        )

    def post_csrf(self, url, data=None):
        return self.client.post(url, data or {}, format="json", HTTP_X_CSRFTOKEN=self.csrf_token)

    def login_as(self, user):
        resp = self.post_csrf(
            reverse("auth-login"),
            {"email": user.email, "password": "StrongPassword!123"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def add_to_cart(self, variant, quantity=1):
        resp = self.post_csrf(
            reverse("cart-items-add"),
            {"variant_id": str(variant.id), "quantity": quantity},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_coupon_validation_rules(self):
        self.login_as(self.user_a)
        self.add_to_cart(self.variant, quantity=2)

        # Case-insensitive valid coupon capped by max_discount_amount (10% of 4000 = 400 -> 300).
        ok = self.post_csrf(reverse("checkout-preview"), {"coupon_code": "save10"})
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertEqual(ok.data["subtotal"], "4000.00")
        self.assertEqual(ok.data["discount_amount"], "300.00")
        self.assertEqual(ok.data["shipping_fee"], "0.00")
        self.assertEqual(ok.data["total_amount"], "3700.00")

        # Expired coupon fails.
        exp = self.post_csrf(reverse("checkout-preview"), {"coupon_code": "OLD50"})
        self.assertEqual(exp.status_code, status.HTTP_400_BAD_REQUEST)

        # Minimum order amount fails.
        low = self.post_csrf(reverse("checkout-preview"), {"coupon_code": "BIG500"})
        self.assertEqual(low.status_code, status.HTTP_400_BAD_REQUEST)

        # Usage limit exhausted fails.
        self.percent_coupon.used_count = 2
        self.percent_coupon.save(update_fields=["used_count"])
        limit = self.post_csrf(reverse("checkout-preview"), {"coupon_code": "SAVE10"})
        self.assertEqual(limit.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cod_checkout_snapshots_idempotency_and_server_pricing(self):
        self.login_as(self.user_a)
        self.add_to_cart(self.variant, quantity=2)

        # Tampered client-side totals/prices must be ignored.
        payload = {
            "address_id": str(self.address_a.id),
            "coupon_code": "SAVE10",
            "idempotency_key": "checkout-key-0001",
            "subtotal": "1.00",
            "total_amount": "1.00",
            "discount_amount": "999.00",
        }
        first = self.post_csrf(reverse("checkout-place-order"), payload)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertFalse(first.data["duplicate"])
        self.assertEqual(first.data["order"]["total_amount"], "3700.00")
        order_number = first.data["order"]["order_number"]

        # Stock and coupon usage updated exactly once.
        self.variant.refresh_from_db()
        self.percent_coupon.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 3)
        self.assertEqual(self.percent_coupon.used_count, 1)

        # Retry/double click with same idempotency_key returns existing order without duplicating.
        retry = self.post_csrf(reverse("checkout-place-order"), payload)
        self.assertEqual(retry.status_code, status.HTTP_200_OK)
        self.assertTrue(retry.data["duplicate"])
        self.assertEqual(retry.data["order"]["order_number"], order_number)
        self.assertEqual(Order.objects.count(), 1)
        self.variant.refresh_from_db()
        self.percent_coupon.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 3)
        self.assertEqual(self.percent_coupon.used_count, 1)

        # Mutating product price/name and address later must not change order snapshots.
        self.product.name = "Renamed Shirt"
        self.product.save(update_fields=["name"])
        self.variant.price = Decimal("9999.00")
        self.variant.save(update_fields=["price"])
        self.address_a.city = "New City"
        self.address_a.save(update_fields=["city"])

        detail = self.client.get(reverse("order-detail", args=[order_number]))
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(
            detail.data["order"]["items"][0]["product_name_snapshot"], "Linen Overshirt"
        )
        self.assertEqual(detail.data["order"]["items"][0]["unit_price"], "2000.00")
        self.assertEqual(detail.data["order"]["shipping_address_snapshot"]["city"], "Bengaluru")

    def test_overselling_prevented_and_rolls_back_atomically(self):
        self.login_as(self.user_a)
        self.add_to_cart(self.variant, quantity=4)

        # Drop stock after item is already in cart to simulate a race condition.
        self.variant.stock_qty = 2
        self.variant.save(update_fields=["stock_qty"])

        resp = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "coupon_code": "SAVE10",
                "idempotency_key": "race-key-0001",
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)
        self.variant.refresh_from_db()
        self.percent_coupon.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 2)
        self.assertEqual(self.percent_coupon.used_count, 0)

    def test_cancel_order_restores_stock_and_coupon_exactly_once(self):
        self.login_as(self.user_a)
        self.add_to_cart(self.variant, quantity=2)
        placed = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "coupon_code": "SAVE10",
                "idempotency_key": "cancel-key-0001",
            },
        )
        order_number = placed.data["order"]["order_number"]
        self.variant.refresh_from_db()
        self.percent_coupon.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 3)
        self.assertEqual(self.percent_coupon.used_count, 1)

        cancel_url = reverse("order-cancel", args=[order_number])
        first_cancel = self.post_csrf(cancel_url, {"reason": "Changed mind"})
        self.assertEqual(first_cancel.status_code, status.HTTP_200_OK)
        self.assertEqual(first_cancel.data["order"]["status"], Order.Status.CANCELLED)

        # Second cancel fails and must NOT restore stock/coupon a second time.
        second_cancel = self.post_csrf(cancel_url)
        self.assertEqual(second_cancel.status_code, status.HTTP_400_BAD_REQUEST)

        self.variant.refresh_from_db()
        self.percent_coupon.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 5)
        self.assertEqual(self.percent_coupon.used_count, 0)

        # Shipped order cannot be cancelled.
        Order.objects.filter(order_number=order_number).update(status=Order.Status.SHIPPED)
        shipped_cancel = self.post_csrf(cancel_url)
        self.assertEqual(shipped_cancel.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cross_user_order_and_address_isolation(self):
        self.login_as(self.user_a)
        self.add_to_cart(self.variant, quantity=1)

        # Cannot place an order with User B's address.
        stolen_addr = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_b.id),
                "idempotency_key": "stolen-addr-0001",
            },
        )
        self.assertEqual(stolen_addr.status_code, status.HTTP_404_NOT_FOUND)

        placed = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "idempotency_key": "own-addr-0001",
            },
        )
        order_number = placed.data["order"]["order_number"]

        # Switch to User B.
        self.post_csrf(reverse("auth-logout"))
        self.login_as(self.user_b)

        list_b = self.client.get(reverse("order-list"))
        self.assertEqual(list_b.data["count"], 0)
        self.assertEqual(
            self.client.get(reverse("order-detail", args=[order_number])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.post_csrf(reverse("order-cancel", args=[order_number])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_order_list_and_detail_query_counts(self):
        self.login_as(self.user_a)
        self.add_to_cart(self.variant, quantity=1)
        placed = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "idempotency_key": "perf-order-0001",
            },
        )
        order_number = placed.data["order"]["order_number"]

        # Order list: user + COUNT + SELECT orders (annotated) = 3.
        with self.assertNumQueries(3):
            self.assertEqual(self.client.get(reverse("order-list")).status_code, 200)

        # Order detail: user + order + items + status_history + payments + return_requests = 6.
        with self.assertNumQueries(6):
            self.assertEqual(
                self.client.get(reverse("order-detail", args=[order_number])).status_code, 200
            )
