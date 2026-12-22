import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Address, User
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.orders.models import Coupon, Order, OrderStatusHistory, Payment, ReturnRequest

TEST_KEY_ID = "rzp_test_1234567890"
TEST_KEY_SECRET = "test_secret_abcdef"
TEST_WEBHOOK_SECRET = "test_webhook_secret_xyz"


def sign_payment(order_id: str, payment_id: str, secret: str = TEST_KEY_SECRET) -> str:
    payload = f"{order_id}|{payment_id}".encode()
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def sign_webhook(body_bytes: bytes, secret: str = TEST_WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()


class Phase3BOrdersPaymentsTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf_token = self.client.get(reverse("auth-csrf")).data["csrfToken"]

        self.user_a = User.objects.create_user(
            email="pay_a@example.com",
            full_name="Pay A",
            password="StrongPassword!123",
        )
        self.user_b = User.objects.create_user(
            email="pay_b@example.com",
            full_name="Pay B",
            password="StrongPassword!123",
        )
        self.address_a = Address.objects.create(
            user=self.user_a,
            label="Home",
            recipient_name="Pay A",
            phone="9999999999",
            line1="10 MG Road",
            city="Bengaluru",
            state="Karnataka",
            postal_code="560001",
            country="India",
            is_default=True,
        )
        self.category = Category.objects.create(name="Apparel", slug="apparel")
        self.brand = Brand.objects.create(name="Kora", slug="kora")
        self.product = Product.objects.create(
            name="Linen Jacket",
            slug="linen-jacket",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("2500.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="LIN-JKT-M",
            color="Olive",
            size="M",
            price=Decimal("2500.00"),
            stock_qty=5,
        )
        now = timezone.now()
        self.coupon = Coupon.objects.create(
            code="PAY10",
            discount_type=Coupon.DiscountType.FIXED,
            discount_value=Decimal("500.00"),
            min_order_amount=Decimal("1000.00"),
            usage_limit=5,
            starts_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=30),
        )

    def post_csrf(self, url, data=None):
        return self.client.post(url, data or {}, format="json", HTTP_X_CSRFTOKEN=self.csrf_token)

    def login_as(self, user):
        resp = self.post_csrf(
            reverse("auth-login"),
            {"email": user.email, "password": "StrongPassword!123"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def add_to_cart(self, quantity=1):
        resp = self.post_csrf(
            reverse("cart-items-add"),
            {"variant_id": str(self.variant.id), "quantity": quantity},
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    @override_settings(RAZORPAY_KEY_ID="", RAZORPAY_KEY_SECRET="")
    def test_razorpay_hidden_when_keys_empty(self):
        cfg = self.client.get(reverse("checkout-config"))
        self.assertEqual(cfg.status_code, status.HTTP_200_OK)
        self.assertFalse(cfg.data["razorpayEnabled"])

        self.login_as(self.user_a)
        self.add_to_cart(1)
        resp = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "idempotency_key": "empty-rzp-0001",
                "payment_method": "razorpay",
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(RAZORPAY_KEY_ID="rzp_live_12345", RAZORPAY_KEY_SECRET="live_secret")
    def test_razorpay_refuses_live_keys(self):
        cfg = self.client.get(reverse("checkout-config"))
        self.assertEqual(cfg.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)

    @override_settings(
        RAZORPAY_KEY_ID=TEST_KEY_ID,
        RAZORPAY_KEY_SECRET=TEST_KEY_SECRET,
        RAZORPAY_WEBHOOK_SECRET=TEST_WEBHOOK_SECRET,
    )
    @patch("apps.orders.payments.requests.post")
    def test_razorpay_verify_and_webhook_mark_paid_once(self, mock_post):
        mock_order = MagicMock(status_code=200)
        mock_order.json.return_value = {"id": "order_test_001"}
        mock_post.return_value = mock_order

        self.login_as(self.user_a)
        self.add_to_cart(1)
        placed = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "coupon_code": "PAY10",
                "idempotency_key": "rzp-key-0001",
                "payment_method": "razorpay",
                "total_amount": "1.00",
            },
        )
        self.assertEqual(placed.status_code, status.HTTP_201_CREATED)
        # Server calculated 2500 - 500 = 2000 (200000 paise), ignoring client total_amount.
        self.assertEqual(placed.data["razorpay"]["amount"], 200000)
        self.assertEqual(placed.data["order"]["status"], Order.Status.PENDING)
        order_number = placed.data["order"]["order_number"]

        # Bad signature rejected.
        bad_sig = self.post_csrf(
            reverse("razorpay-verify"),
            {
                "razorpay_order_id": "order_test_001",
                "razorpay_payment_id": "pay_test_001",
                "razorpay_signature": "bad-signature",
            },
        )
        self.assertEqual(bad_sig.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid callback marks order paid once.
        good_sig = sign_payment("order_test_001", "pay_test_001")
        ok = self.post_csrf(
            reverse("razorpay-verify"),
            {
                "razorpay_order_id": "order_test_001",
                "razorpay_payment_id": "pay_test_001",
                "razorpay_signature": good_sig,
            },
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertTrue(ok.data["newly_paid"])
        self.assertEqual(ok.data["order"]["status"], Order.Status.CONFIRMED)
        self.assertEqual(ok.data["order"]["payment_status"], Order.PaymentStatus.PAID)

        # Repeating callback does not re-confirm or duplicate history.
        repeat = self.post_csrf(
            reverse("razorpay-verify"),
            {
                "razorpay_order_id": "order_test_001",
                "razorpay_payment_id": "pay_test_001",
                "razorpay_signature": good_sig,
            },
        )
        self.assertEqual(repeat.status_code, status.HTTP_200_OK)
        self.assertFalse(repeat.data["newly_paid"])

        # Signed webhook arriving afterwards is also idempotent; bad webhook signature rejected.
        webhook_body = json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {"entity": {"id": "pay_test_001", "order_id": "order_test_001"}}
                },
            }
        ).encode("utf-8")
        bad_wh = self.client.post(
            reverse("razorpay-webhook"),
            data=webhook_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE="wrong",
        )
        self.assertEqual(bad_wh.status_code, status.HTTP_400_BAD_REQUEST)

        good_wh = self.client.post(
            reverse("razorpay-webhook"),
            data=webhook_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sign_webhook(webhook_body),
        )
        self.assertEqual(good_wh.status_code, status.HTTP_200_OK)
        order = Order.objects.get(order_number=order_number)
        self.assertEqual(order.status_history.filter(status=Order.Status.CONFIRMED).count(), 1)

        # Cancelling a paid order triggers exactly one test refund.
        mock_refund = MagicMock(status_code=200)
        mock_refund.json.return_value = {"id": "rfnd_test_001"}
        mock_post.return_value = mock_refund
        mock_post.reset_mock()

        cancelled = self.post_csrf(reverse("order-cancel", args=[order_number]))
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        self.assertEqual(cancelled.data["order"]["payment_status"], Order.PaymentStatus.REFUNDED)
        self.assertEqual(cancelled.data["order"]["refund_id"], "rfnd_test_001")
        self.assertEqual(mock_post.call_count, 1)

    @override_settings(
        RAZORPAY_KEY_ID=TEST_KEY_ID,
        RAZORPAY_KEY_SECRET=TEST_KEY_SECRET,
        RAZORPAY_WEBHOOK_SECRET=TEST_WEBHOOK_SECRET,
    )
    @patch("apps.orders.payments.requests.post")
    def test_failed_payment_retry_expiry_and_late_webhook_refund(self, mock_post):
        mock_order = MagicMock(status_code=200)
        mock_order.json.side_effect = [
            {"id": "order_retry_1"},
            {"id": "order_retry_2"},
            {"id": "rfnd_late_1"},
        ]
        mock_post.return_value = mock_order

        self.login_as(self.user_a)
        self.add_to_cart(2)
        placed = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "coupon_code": "PAY10",
                "idempotency_key": "retry-key-0001",
                "payment_method": "razorpay",
            },
        )
        order_number = placed.data["order"]["order_number"]
        self.variant.refresh_from_db()
        self.coupon.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 3)
        self.assertEqual(self.coupon.used_count, 1)

        # Mark failed -> user can retry within window.
        failed = self.post_csrf(
            reverse("razorpay-fail"),
            {"razorpay_order_id": "order_retry_1", "reason": "Popup closed"},
        )
        self.assertEqual(failed.data["order"]["payment_status"], Order.PaymentStatus.FAILED)

        retry = self.post_csrf(reverse("order-retry-payment", args=[order_number]))
        self.assertEqual(retry.status_code, status.HTTP_200_OK)
        self.assertEqual(retry.data["razorpay"]["order_id"], "order_retry_2")

        # Expire payment window and run release_expired_orders twice.
        Order.objects.filter(order_number=order_number).update(
            payment_expires_at=timezone.now() - timedelta(minutes=1)
        )
        call_command("release_expired_orders", verbosity=0)
        call_command("release_expired_orders", verbosity=0)
        self.variant.refresh_from_db()
        self.coupon.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 5)
        self.assertEqual(self.coupon.used_count, 0)
        self.assertEqual(
            Order.objects.get(order_number=order_number).status, Order.Status.CANCELLED
        )

        # Late webhook payment arrives after expiry -> refunds automatically, stays CANCELLED.
        late_body = json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {"entity": {"id": "pay_late_1", "order_id": "order_retry_2"}}
                },
            }
        ).encode("utf-8")
        wh_resp = self.client.post(
            reverse("razorpay-webhook"),
            data=late_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sign_webhook(late_body),
        )
        self.assertEqual(wh_resp.status_code, status.HTTP_200_OK)
        order = Order.objects.get(order_number=order_number)
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.REFUNDED)
        self.assertEqual(
            Payment.objects.get(provider_order_id="order_retry_2").refund_id, "rfnd_late_1"
        )

    def test_invoice_pdf_owner_only_and_returns_rules(self):
        self.login_as(self.user_a)
        self.add_to_cart(2)
        placed = self.post_csrf(
            reverse("checkout-place-order"),
            {
                "address_id": str(self.address_a.id),
                "idempotency_key": "inv-ret-0001",
                "payment_method": "cod",
            },
        )
        order_number = placed.data["order"]["order_number"]
        order = Order.objects.get(order_number=order_number)
        order_item = order.items.first()

        # Invoice PDF works for owner and starts with %PDF-.
        pdf_resp = self.client.get(reverse("order-invoice", args=[order_number]))
        self.assertEqual(pdf_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(pdf_resp["Content-Type"], "application/pdf")
        self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))

        # Return rejected while order is only confirmed (not delivered).
        not_delivered = self.post_csrf(
            reverse("order-returns", args=[order_number]),
            {"order_item_id": str(order_item.id), "quantity": 1, "reason": "Too big"},
        )
        self.assertEqual(not_delivered.status_code, status.HTTP_400_BAD_REQUEST)

        # Mark delivered inside window -> return allowed with qty limit.
        order.status = Order.Status.DELIVERED
        order.save(update_fields=["status"])
        OrderStatusHistory.objects.create(
            order=order, status=Order.Status.DELIVERED, note="Delivered"
        )

        ok_ret = self.post_csrf(
            reverse("order-returns", args=[order_number]),
            {"order_item_id": str(order_item.id), "quantity": 1, "reason": "Too big"},
        )
        self.assertEqual(ok_ret.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(ok_ret.data["return_request"]["status_history"]), 1)

        # Requesting 2 more exceeds remaining qty (1).
        over_qty = self.post_csrf(
            reverse("order-returns", args=[order_number]),
            {"order_item_id": str(order_item.id), "quantity": 2, "reason": "Damaged"},
        )
        self.assertEqual(over_qty.status_code, status.HTTP_400_BAD_REQUEST)

        # Rejected return does not consume quota; expired window rejects return.
        ReturnRequest.objects.filter(pk=ok_ret.data["return_request"]["id"]).update(
            status=ReturnRequest.Status.REJECTED
        )
        OrderStatusHistory.objects.filter(order=order, status=Order.Status.DELIVERED).update(
            created_at=timezone.now() - timedelta(days=20)
        )
        expired_ret = self.post_csrf(
            reverse("order-returns", args=[order_number]),
            {"order_item_id": str(order_item.id), "quantity": 1, "reason": "Late return"},
        )
        self.assertEqual(expired_ret.status_code, status.HTTP_400_BAD_REQUEST)

        # User B cannot download User A's invoice or request returns.
        self.post_csrf(reverse("auth-logout"))
        self.login_as(self.user_b)
        self.assertEqual(
            self.client.get(reverse("order-invoice", args=[order_number])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.post_csrf(
                reverse("order-returns", args=[order_number]),
                {"order_item_id": str(order_item.id), "quantity": 1, "reason": "Sneaky"},
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
