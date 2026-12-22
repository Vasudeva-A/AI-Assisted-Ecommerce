import io
import os
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.dashboard.models import AuditLog
from apps.dashboard.utils import csv_safe_cell
from apps.orders.models import Order, OrderItem, Payment, ReturnRequest


def make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (12, 12), color=(40, 80, 90)).save(buf, format="PNG")
    return buf.getvalue()


class DashboardPhase4ATests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf_token = self.client.get(reverse("auth-csrf")).data["csrfToken"]

        self.customer = User.objects.create_user(
            email="cust@example.com",
            full_name="=cmd|' /C calc'!A0",
            password="StrongPassword!123",
            role=User.Role.CUSTOMER,
        )
        self.admin = User.objects.create_superuser(
            email="admin@example.com",
            full_name="Store Admin",
            password="StrongAdminPassword!123",
        )
        self.category = Category.objects.create(name="Apparel", slug="apparel")
        self.brand = Brand.objects.create(name="Kora", slug="kora")
        self.product = Product.objects.create(
            name="Linen Shirt",
            slug="linen-shirt",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("2000.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="LIN-001",
            color="Olive",
            size="M",
            price=Decimal("2000.00"),
            stock_qty=3,
            low_stock_threshold=5,
        )

    def post_csrf(self, url, data=None, fmt="json"):
        return self.client.post(url, data or {}, format=fmt, HTTP_X_CSRFTOKEN=self.csrf_token)

    def patch_csrf(self, url, data=None):
        return self.client.patch(url, data or {}, format="json", HTTP_X_CSRFTOKEN=self.csrf_token)

    def login_as(self, user, password):
        resp = self.post_csrf(reverse("auth-login"), {"email": user.email, "password": password})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_admin_permissions_enforced_on_api(self):
        protected_urls = [
            reverse("dashboard-overview"),
            reverse("dashboard-products"),
            reverse("dashboard-categories"),
            reverse("dashboard-brands"),
            reverse("dashboard-orders"),
            reverse("dashboard-returns"),
            reverse("dashboard-audit-logs"),
        ]
        # Anonymous -> 401
        for url in protected_urls:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Customer -> 403
        self.login_as(self.customer, "StrongPassword!123")
        for url in protected_urls:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

        # Admin -> 200
        self.post_csrf(reverse("auth-logout"))
        self.login_as(self.admin, "StrongAdminPassword!123")
        for url in protected_urls:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

    def test_overview_counts_only_valid_sales_and_low_stock(self):
        Order.objects.create(
            order_number="KM-VALID",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.CONFIRMED,
            subtotal=Decimal("2000.00"),
            total_amount=Decimal("2000.00"),
        )
        Order.objects.create(
            order_number="KM-CANCELLED",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.CANCELLED,
            subtotal=Decimal("5000.00"),
            total_amount=Decimal("5000.00"),
        )
        Order.objects.create(
            order_number="KM-PENDING",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.PENDING,
            payment_method=Order.PaymentMethod.RAZORPAY,
            subtotal=Decimal("3000.00"),
            total_amount=Decimal("3000.00"),
        )
        Order.objects.create(
            order_number="KM-REFUNDED",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.DELIVERED,
            payment_status=Order.PaymentStatus.REFUNDED,
            subtotal=Decimal("4000.00"),
            total_amount=Decimal("4000.00"),
        )

        self.login_as(self.admin, "StrongAdminPassword!123")
        resp = self.client.get(reverse("dashboard-overview"))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["kpis"]["gross_sales"], "2000.00")
        self.assertEqual(resp.data["kpis"]["valid_order_count"], 1)
        self.assertEqual(resp.data["kpis"]["low_stock_count"], 1)

    def test_order_transitions_cod_paid_on_delivery_and_csv_safety(self):
        order = Order.objects.create(
            order_number="KM-TRANS-1",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.CONFIRMED,
            payment_method=Order.PaymentMethod.COD,
            payment_status=Order.PaymentStatus.PENDING,
            subtotal=Decimal("2000.00"),
            total_amount=Decimal("2000.00"),
        )
        self.login_as(self.admin, "StrongAdminPassword!123")
        url = reverse("dashboard-order-detail", args=[order.order_number])

        # Skipping straight to delivered is forbidden.
        skip = self.patch_csrf(url, {"status": "delivered"})
        self.assertEqual(skip.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid sequence: confirmed -> packed -> shipped -> delivered marks COD paid.
        self.assertEqual(self.patch_csrf(url, {"status": "packed"}).status_code, 200)
        self.assertEqual(
            self.patch_csrf(url, {"status": "shipped", "tracking_number": "TRK123"}).status_code,
            200,
        )
        delivered = self.patch_csrf(url, {"status": "delivered"})
        self.assertEqual(delivered.status_code, 200)
        self.assertEqual(delivered.data["order"]["payment_status"], "paid")
        self.assertGreaterEqual(AuditLog.objects.filter(target_id="KM-TRANS-1").count(), 3)

        # Terminal state cannot move back.
        self.assertEqual(self.patch_csrf(url, {"status": "cancelled"}).status_code, 400)

        # CSV export neutralizes formula injection (=, +, -, @).
        self.assertEqual(csv_safe_cell("=SUM(A1)"), "'=SUM(A1)")
        csv_resp = self.client.get(reverse("dashboard-orders"), {"export": "csv"})
        self.assertEqual(csv_resp.status_code, status.HTTP_200_OK)
        self.assertIn("'=cmd|", csv_resp.content.decode("utf-8"))

    def test_return_restock_good_only_once_and_refund_cap(self):
        order = Order.objects.create(
            order_number="KM-RET-ADM",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.DELIVERED,
            payment_method=Order.PaymentMethod.COD,
            payment_status=Order.PaymentStatus.PAID,
            subtotal=Decimal("4000.00"),
            discount_amount=Decimal("500.00"),
            total_amount=Decimal("3500.00"),
        )
        order_item = OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.variant.sku,
            unit_price=Decimal("2000.00"),
            quantity=2,
            line_total=Decimal("4000.00"),
        )
        ret = ReturnRequest.objects.create(
            order=order,
            order_item=order_item,
            user=self.customer,
            quantity=1,
            reason="Too small",
            status=ReturnRequest.Status.REQUESTED,
        )
        self.login_as(self.admin, "StrongAdminPassword!123")
        ret_url = reverse("dashboard-return-detail", args=[ret.id])

        # Cannot jump directly to refunded.
        self.assertEqual(self.patch_csrf(ret_url, {"status": "refunded"}).status_code, 400)

        # Approve -> receive (good) restocks exactly once.
        self.assertEqual(self.patch_csrf(ret_url, {"status": "approved"}).status_code, 200)
        recv = self.patch_csrf(ret_url, {"status": "received", "condition": "good"})
        self.assertEqual(recv.status_code, 200)
        self.assertTrue(recv.data["return_request"]["restocked"])
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 4)

        # Duplicate receive rejected and does not double-restock.
        self.assertEqual(
            self.patch_csrf(ret_url, {"status": "received", "condition": "good"}).status_code, 400
        )
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 4)

        # Refund exceeding paid total (3500) is rejected.
        over = self.patch_csrf(ret_url, {"status": "refunded", "refund_amount": "4000.00"})
        self.assertEqual(over.status_code, status.HTTP_400_BAD_REQUEST)

        ok_ref = self.patch_csrf(ret_url, {"status": "refunded", "refund_amount": "1500.00"})
        self.assertEqual(ok_ref.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_ref.data["return_request"]["refund_amount"], "1500.00")

        # Damaged return must NOT restock.
        ret2 = ReturnRequest.objects.create(
            order=order,
            order_item=order_item,
            user=self.customer,
            quantity=1,
            reason="Torn",
            status=ReturnRequest.Status.APPROVED,
        )
        recv_dmg = self.patch_csrf(
            reverse("dashboard-return-detail", args=[ret2.id]),
            {"status": "received", "condition": "damaged"},
        )
        self.assertEqual(recv_dmg.status_code, status.HTTP_200_OK)
        self.assertFalse(recv_dmg.data["return_request"]["restocked"])
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 4)

    def test_catalog_crud_image_upload_and_audit_log(self):
        temp_media = tempfile.mkdtemp()
        try:
            with override_settings(MEDIA_ROOT=temp_media):
                self.login_as(self.admin, "StrongAdminPassword!123")
                prod = self.post_csrf(
                    reverse("dashboard-products"),
                    {
                        "name": "Canvas Cap",
                        "slug": "canvas-cap",
                        "category": str(self.category.id),
                        "brand": str(self.brand.id),
                        "base_price": "990.00",
                    },
                )
                self.assertEqual(prod.status_code, status.HTTP_201_CREATED)
                prod_id = prod.data["product"]["id"]

                png = SimpleUploadedFile("cap.png", make_png(), content_type="image/png")
                img_resp = self.post_csrf(
                    reverse("dashboard-image-upload", args=[prod_id]),
                    {"image": png, "is_primary": True},
                    fmt="multipart",
                )
                self.assertEqual(img_resp.status_code, status.HTTP_201_CREATED)

                # Category with products cannot be deleted.
                del_cat = self.client.delete(
                    reverse("dashboard-category-detail", args=[self.category.id]),
                    HTTP_X_CSRFTOKEN=self.csrf_token,
                )
                self.assertEqual(del_cat.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertTrue(AuditLog.objects.filter(action="product.create").exists())
                self.assertTrue(AuditLog.objects.filter(action="product_image.upload").exists())
        finally:
            shutil.rmtree(temp_media, ignore_errors=True)

    def test_in_app_expired_order_release_and_query_counts(self):
        exp_order = Order.objects.create(
            order_number="KM-EXP-APP",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.PENDING,
            payment_method=Order.PaymentMethod.RAZORPAY,
            payment_status=Order.PaymentStatus.PENDING,
            subtotal=Decimal("2000.00"),
            total_amount=Decimal("2000.00"),
            payment_expires_at=timezone.now() - timedelta(minutes=5),
        )
        OrderItem.objects.create(
            order=exp_order,
            variant=self.variant,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.variant.sku,
            unit_price=Decimal("2000.00"),
            quantity=1,
            line_total=Decimal("2000.00"),
        )
        Payment.objects.create(
            order=exp_order,
            provider=Order.PaymentMethod.RAZORPAY,
            provider_order_id="order_exp_app_1",
            amount=Decimal("2000.00"),
            status=Payment.Status.CREATED,
        )

        # Calling checkout config triggers the throttled in-app expiry release.
        self.client.get(reverse("checkout-config"))
        exp_order.refresh_from_db()
        self.variant.refresh_from_db()
        self.assertEqual(exp_order.status, Order.Status.CANCELLED)
        self.assertEqual(self.variant.stock_qty, 4)

        # Query counts: admin orders list = user + COUNT + SELECT = 3 (constant).
        self.login_as(self.admin, "StrongAdminPassword!123")
        with self.assertNumQueries(3):
            self.assertEqual(self.client.get(reverse("dashboard-orders")).status_code, 200)

        AuditLog.objects.create(
            actor=self.admin,
            action="product.update",
            target_type="product",
            target_id=str(self.product.id),
        )
        with self.assertNumQueries(3):
            self.assertEqual(self.client.get(reverse("dashboard-audit-logs")).status_code, 200)

    def test_create_admin_command_uses_env_and_rejects_duplicate(self):
        with patch.dict(
            os.environ,
            {
                "ADMIN_EMAIL": "newadmin@example.com",
                "ADMIN_NAME": "First Admin",
                "ADMIN_PASSWORD": "VeryStrongAdmin!987",
            },
        ):
            call_command("create_admin", verbosity=0)
            self.assertTrue(
                User.objects.filter(email="newadmin@example.com", role="admin").exists()
            )
            with self.assertRaises(CommandError):
                call_command("create_admin", verbosity=0)
