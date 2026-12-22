import io
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Address, User
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.dashboard.models import AuditLog, SiteSetting
from apps.orders.models import Order, OrderItem, ReturnRequest
from apps.reviews.models import Review


def make_banner_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (400, 160), color=(31, 58, 61)).save(buf, format="PNG")
    return buf.getvalue()


class DashboardPhase4BTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf_token = self.client.get(reverse("auth-csrf")).data["csrfToken"]

        self.admin = User.objects.create_superuser(
            email="adm4b@example.com",
            full_name="Admin 4B",
            password="StrongAdminPassword!123",
        )
        self.staff = User.objects.create_user(
            email="staff4b@example.com",
            full_name="Staff 4B",
            password="StrongStaffPassword!123",
            role=User.Role.STAFF,
            is_staff=True,
        )
        self.customer = User.objects.create_user(
            email="cust4b@example.com",
            full_name="Customer 4B",
            password="StrongPassword!123",
            role=User.Role.CUSTOMER,
        )
        self.address = Address.objects.create(
            user=self.customer,
            label="Home",
            recipient_name="Customer 4B",
            phone="9999999999",
            line1="1 Main St",
            city="Bengaluru",
            state="Karnataka",
            postal_code="560001",
            country="India",
            is_default=True,
        )
        self.category = Category.objects.create(name="Apparel", slug="apparel")
        self.brand = Brand.objects.create(name="Kora", slug="kora")
        self.product = Product.objects.create(
            name="Linen Shirt",
            slug="linen-shirt",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("1000.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="LSH-1",
            price=Decimal("1000.00"),
            stock_qty=5,
        )

    def post_csrf(self, url, data=None, fmt="json"):
        return self.client.post(url, data or {}, format=fmt, HTTP_X_CSRFTOKEN=self.csrf_token)

    def patch_csrf(self, url, data=None, fmt="json"):
        return self.client.patch(url, data or {}, format=fmt, HTTP_X_CSRFTOKEN=self.csrf_token)

    def login_as(self, user, password):
        resp = self.post_csrf(reverse("auth-login"), {"email": user.email, "password": password})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_staff_vs_admin_permissions_including_refunds(self):
        order = Order.objects.create(
            order_number="KM-RBAC-1",
            user=self.customer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.CONFIRMED,
            payment_method=Order.PaymentMethod.RAZORPAY,
            payment_status=Order.PaymentStatus.PAID,
            subtotal=Decimal("1000.00"),
            total_amount=Decimal("1000.00"),
        )
        order_item = OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.variant.sku,
            unit_price=Decimal("1000.00"),
            quantity=1,
            line_total=Decimal("1000.00"),
        )
        ret = ReturnRequest.objects.create(
            order=order,
            order_item=order_item,
            user=self.customer,
            quantity=1,
            reason="Size issue",
            status=ReturnRequest.Status.RECEIVED,
        )

        self.login_as(self.staff, "StrongStaffPassword!123")
        # Staff CAN handle catalog, orders (non-refund), returns (non-refund), and reviews.
        for allowed_url in [
            reverse("dashboard-overview"),
            reverse("dashboard-products"),
            reverse("dashboard-orders"),
            reverse("dashboard-returns"),
            reverse("dashboard-reviews"),
        ]:
            self.assertEqual(self.client.get(allowed_url).status_code, status.HTTP_200_OK)

        # Staff CANNOT access admin-only resources.
        for blocked_url in [
            reverse("dashboard-users"),
            reverse("dashboard-coupons"),
            reverse("dashboard-banners"),
            reverse("dashboard-settings"),
            reverse("dashboard-audit-logs"),
        ]:
            self.assertEqual(self.client.get(blocked_url).status_code, status.HTTP_403_FORBIDDEN)

        # Staff CANNOT issue return refunds or cancel paid Razorpay orders (refund).
        staff_refund = self.patch_csrf(
            reverse("dashboard-return-detail", args=[ret.id]),
            {"status": "refunded", "refund_amount": "500.00"},
        )
        self.assertEqual(staff_refund.status_code, status.HTTP_403_FORBIDDEN)

        staff_cancel_paid = self.patch_csrf(
            reverse("dashboard-order-detail", args=[order.order_number]),
            {"status": "cancelled"},
        )
        self.assertEqual(staff_cancel_paid.status_code, status.HTTP_403_FORBIDDEN)

    def test_self_and_last_admin_protection(self):
        self.login_as(self.admin, "StrongAdminPassword!123")
        admin_url = reverse("dashboard-user-detail", args=[self.admin.id])

        self.assertEqual(
            self.patch_csrf(admin_url, {"is_active": False}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.patch_csrf(admin_url, {"role": "staff"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Promote staff to admin, then demote back cleanly.
        staff_url = reverse("dashboard-user-detail", args=[self.staff.id])
        self.assertEqual(self.patch_csrf(staff_url, {"role": "admin"}).status_code, 200)
        self.assertEqual(self.patch_csrf(staff_url, {"role": "staff"}).status_code, 200)

        # Deactivating customer works and is audited.
        cust_url = reverse("dashboard-user-detail", args=[self.customer.id])
        self.assertEqual(self.patch_csrf(cust_url, {"is_active": False}).status_code, 200)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)
        self.assertTrue(AuditLog.objects.filter(action="user.update").exists())

    def test_coupons_reviews_moderation_and_snapshot_preservation(self):
        now = timezone.now()
        order = Order.objects.create(
            order_number="KM-SNAP-CPN",
            user=self.customer,
            coupon_code_snapshot="LAUNCH10",
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.DELIVERED,
            subtotal=Decimal("1000.00"),
            discount_amount=Decimal("100.00"),
            total_amount=Decimal("900.00"),
        )
        review = Review.objects.create(
            product=self.product,
            user=self.customer,
            rating=5,
            title="Spam link",
            comment="Buy elsewhere",
            is_approved=True,
        )

        self.login_as(self.admin, "StrongAdminPassword!123")
        created_cpn = self.post_csrf(
            reverse("dashboard-coupons"),
            {
                "code": "LAUNCH10",
                "discount_type": "percent",
                "discount_value": "10.00",
                "min_order_amount": "500.00",
                "starts_at": (now - timedelta(days=1)).isoformat(),
                "expires_at": (now + timedelta(days=30)).isoformat(),
            },
        )
        self.assertEqual(created_cpn.status_code, status.HTTP_201_CREATED)
        cpn_id = created_cpn.data["coupon"]["id"]

        # Disabling and changing coupon never alters past order snapshots.
        self.assertEqual(
            self.patch_csrf(
                reverse("dashboard-coupon-detail", args=[cpn_id]),
                {"is_active": False, "discount_value": "25.00"},
            ).status_code,
            200,
        )
        order.refresh_from_db()
        self.assertEqual(order.coupon_code_snapshot, "LAUNCH10")
        self.assertEqual(order.discount_amount, Decimal("100.00"))

        # Hiding review requires a reason; hidden reviews vanish from public list & rating.
        rev_url = reverse("dashboard-review-detail", args=[review.id])
        self.assertEqual(self.patch_csrf(rev_url, {"is_approved": False}).status_code, 400)
        self.assertEqual(
            self.patch_csrf(
                rev_url, {"is_approved": False, "moderation_reason": "External spam"}
            ).status_code,
            200,
        )
        public_reviews = self.client.get(reverse("product-reviews", args=[self.product.slug]))
        self.assertEqual(public_reviews.data["review_count"], 0)
        self.assertEqual(public_reviews.data["average_rating"], 0)

        # Restoring brings it back.
        self.assertEqual(self.patch_csrf(rev_url, {"is_approved": True}).status_code, 200)
        public_after = self.client.get(reverse("product-reviews", args=[self.product.slug]))
        self.assertEqual(public_after.data["review_count"], 1)
        self.assertEqual(public_after.data["average_rating"], 5.0)

    def test_banners_link_validation_and_dynamic_site_settings(self):
        temp_media = tempfile.mkdtemp()
        try:
            with override_settings(MEDIA_ROOT=temp_media):
                self.login_as(self.admin, "StrongAdminPassword!123")

                bad_link = self.post_csrf(
                    reverse("dashboard-banners"),
                    {
                        "title": "Evil",
                        "link_url": "javascript:alert(1)",
                        "image": SimpleUploadedFile(
                            "b.png", make_banner_png(), content_type="image/png"
                        ),
                    },
                    fmt="multipart",
                )
                self.assertEqual(bad_link.status_code, status.HTTP_400_BAD_REQUEST)

                good = self.post_csrf(
                    reverse("dashboard-banners"),
                    {
                        "title": "Summer Linen",
                        "subtitle": "New collection live",
                        "link_url": "/products?category=apparel",
                        "image": SimpleUploadedFile(
                            "ok.png", make_banner_png(), content_type="image/png"
                        ),
                    },
                    fmt="multipart",
                )
                self.assertEqual(good.status_code, status.HTTP_201_CREATED)

                # Update site settings and verify cart shipping fee uses DB values immediately.
                self.assertEqual(
                    self.patch_csrf(
                        reverse("dashboard-settings"),
                        {
                            "store_name": "Kora Studio",
                            "shipping_fee": "150.00",
                            "free_shipping_threshold": "5000.00",
                            "return_window_days": 30,
                        },
                    ).status_code,
                    200,
                )
                self.assertFalse(hasattr(SiteSetting.objects.get(pk="default"), "secret_key"))

                home = self.client.get(reverse("catalog-home"))
                self.assertEqual(len(home.data["banners"]), 1)
                self.assertEqual(home.data["site_settings"]["store_name"], "Kora Studio")
                self.assertEqual(home.data["site_settings"]["shipping_fee"], "150.00")

                # Add 1000 INR item -> shipping fee should now be 150.00 (not hardcoded 99.00).
                cart_resp = self.post_csrf(
                    reverse("cart-items-add"),
                    {"variant_id": str(self.variant.id), "quantity": 1},
                )
                self.assertEqual(cart_resp.data["shipping_fee"], "150.00")
                self.assertEqual(cart_resp.data["free_shipping_threshold"], "5000.00")

                # Query counts: admin users, coupons, reviews = 3 queries each.
                with self.assertNumQueries(3):
                    self.assertEqual(self.client.get(reverse("dashboard-users")).status_code, 200)
                Review.objects.create(
                    product=self.product,
                    user=self.customer,
                    rating=4,
                    comment="Solid shirt",
                )
                with self.assertNumQueries(3):
                    self.assertEqual(self.client.get(reverse("dashboard-reviews")).status_code, 200)
        finally:
            shutil.rmtree(temp_media, ignore_errors=True)
