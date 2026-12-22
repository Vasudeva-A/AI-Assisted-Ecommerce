import re
from datetime import timedelta
from decimal import Decimal

from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.dashboard.models import AuditLog
from apps.orders.models import Coupon, Order, ReturnRequest


class EndToEndShoppingFlowTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.customer_client = APIClient(enforce_csrf_checks=True)
        self.customer_csrf = self.customer_client.get(reverse("auth-csrf")).data["csrfToken"]

        self.admin_user = User.objects.create_superuser(
            email="e2e_admin@example.com",
            full_name="E2E Admin",
            password="AdminStrongPassword!123",
        )
        self.admin_client = APIClient(enforce_csrf_checks=True)
        self.admin_csrf = self.admin_client.get(reverse("auth-csrf")).data["csrfToken"]

        self.category = Category.objects.create(name="Apparel", slug="apparel")
        self.brand = Brand.objects.create(name="Kora Studio", slug="kora-studio")
        self.product = Product.objects.create(
            name="Everyday Linen Shirt",
            slug="everyday-linen-shirt",
            category=self.category,
            brand=self.brand,
            description="Breathable linen shirt.",
            base_price=Decimal("2000.00"),
            is_active=True,
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="KRS-LIN-E2E-M",
            color="White",
            size="M",
            price=Decimal("2000.00"),
            stock_qty=5,
            low_stock_threshold=2,
            is_active=True,
        )
        now = timezone.now()
        self.coupon = Coupon.objects.create(
            code="E2E10",
            discount_type=Coupon.DiscountType.PERCENT,
            discount_value=Decimal("10.00"),
            min_order_amount=Decimal("1000.00"),
            max_discount_amount=Decimal("500.00"),
            starts_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=14),
            is_active=True,
        )

    def _post(self, client, csrf, url, data=None):
        return client.post(url, data or {}, format="json", HTTP_X_CSRFTOKEN=csrf)

    def _patch(self, client, csrf, url, data=None):
        return client.patch(url, data or {}, format="json", HTTP_X_CSRFTOKEN=csrf)

    def test_full_journey_register_verify_shop_checkout_deliver_return_review(self):
        # 1. Register customer and capture console verification token.
        reg = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("auth-register"),
            {
                "full_name": "E2E Shopper",
                "email": "e2e_shopper@example.com",
                "password": "ShopperPassword!123",
                "password_confirm": "ShopperPassword!123",
            },
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(mail.outbox), 1)
        token_match = re.search(r"token=([A-Za-z0-9_-]+)", mail.outbox[0].body)
        self.assertIsNotNone(token_match)

        # 2. Verify email and refresh CSRF token after login.
        verify = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("auth-verify-email"),
            {"token": token_match.group(1)},
        )
        self.assertEqual(verify.status_code, status.HTTP_200_OK)
        self.assertTrue(User.objects.get(email="e2e_shopper@example.com").is_email_verified)

        # 3. Add shipping address.
        addr = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("account-address-list"),
            {
                "label": "Home",
                "recipient_name": "E2E Shopper",
                "phone": "9876543210",
                "line1": "12 Anna Salai",
                "city": "Chennai",
                "state": "Tamil Nadu",
                "postal_code": "600002",
                "country": "India",
                "is_default": True,
            },
        )
        self.assertEqual(addr.status_code, status.HTTP_201_CREATED)
        address_id = addr.data["address"]["id"]

        # 4. Browse catalog and add 2 units to cart.
        listing = self.customer_client.get(reverse("catalog-product-list"), {"q": "Linen"})
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["count"], 1)

        add_cart = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("cart-items-add"),
            {"variant_id": str(self.variant.id), "quantity": 2},
        )
        self.assertEqual(add_cart.status_code, status.HTTP_201_CREATED)

        # 5. Preview checkout and place COD order with coupon.
        preview = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("checkout-preview"),
            {"coupon_code": "E2E10"},
        )
        self.assertEqual(preview.status_code, status.HTTP_200_OK)
        self.assertEqual(preview.data["discount_amount"], "400.00")

        placed = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("checkout-place-order"),
            {
                "address_id": address_id,
                "coupon_code": "E2E10",
                "idempotency_key": "e2e-flow-order-1",
                "payment_method": "cod",
            },
        )
        self.assertEqual(placed.status_code, status.HTTP_201_CREATED)
        order_number = placed.data["order"]["order_number"]
        order_item_id = placed.data["order"]["items"][0]["id"]
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 3)

        # 6. Admin signs in and advances order: confirmed -> packed -> shipped -> delivered.
        admin_login = self._post(
            self.admin_client,
            self.admin_csrf,
            reverse("auth-login"),
            {"email": "e2e_admin@example.com", "password": "AdminStrongPassword!123"},
        )
        self.assertEqual(admin_login.status_code, status.HTTP_200_OK)
        self.admin_csrf = self.admin_client.get(reverse("auth-csrf")).data["csrfToken"]

        for next_status in ("packed", "shipped", "delivered"):
            upd = self._patch(
                self.admin_client,
                self.admin_csrf,
                reverse("dashboard-order-detail", args=[order_number]),
                {"status": next_status, "note": f"E2E step {next_status}"},
            )
            self.assertEqual(upd.status_code, status.HTTP_200_OK)

        order = Order.objects.get(order_number=order_number)
        self.assertEqual(order.status, Order.Status.DELIVERED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)

        # 7. Customer requests partial return (1 of 2 items).
        ret_req = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("order-returns", args=[order_number]),
            {"order_item_id": order_item_id, "quantity": 1, "reason": "Ordered extra"},
        )
        self.assertEqual(ret_req.status_code, status.HTTP_201_CREATED)
        return_id = ret_req.data["return_request"]["id"]

        # 8. Admin approves -> receives (good condition, restocks once) -> refunds.
        self.assertEqual(
            self._patch(
                self.admin_client,
                self.admin_csrf,
                reverse("dashboard-return-detail", args=[return_id]),
                {"status": ReturnRequest.Status.APPROVED},
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self._patch(
                self.admin_client,
                self.admin_csrf,
                reverse("dashboard-return-detail", args=[return_id]),
                {"status": ReturnRequest.Status.RECEIVED, "condition": "good"},
            ).status_code,
            status.HTTP_200_OK,
        )
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 4)

        refund_res = self._patch(
            self.admin_client,
            self.admin_csrf,
            reverse("dashboard-return-detail", args=[return_id]),
            {"status": ReturnRequest.Status.REFUNDED, "refund_amount": "1800.00"},
        )
        self.assertEqual(refund_res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(target_id=return_id).exists())

        # 9. Customer submits verified-buyer review; public endpoint exposes updated rating.
        review = self._post(
            self.customer_client,
            self.customer_csrf,
            reverse("product-reviews", args=[self.product.slug]),
            {"rating": 5, "title": "Great fit", "comment": "Soft fabric and fast delivery."},
        )
        self.assertEqual(review.status_code, status.HTTP_201_CREATED)

        public_reviews = self.customer_client.get(
            reverse("product-reviews", args=[self.product.slug])
        )
        self.assertEqual(public_reviews.status_code, status.HTTP_200_OK)
        self.assertEqual(public_reviews.data["review_count"], 1)
        self.assertEqual(public_reviews.data["average_rating"], 5.0)
