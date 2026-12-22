from decimal import Decimal

from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.catalog.models import Brand, Category, Product, ProductVariant
from apps.orders.models import Order, OrderItem


class ReviewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf_token = self.client.get(reverse("auth-csrf")).data["csrfToken"]

        self.buyer = User.objects.create_user(
            email="reviewer@example.com",
            full_name="Verified Buyer",
            password="StrongPassword!123",
        )
        self.other = User.objects.create_user(
            email="other_user@example.com",
            full_name="Other User",
            password="StrongPassword!123",
        )
        self.category = Category.objects.create(name="Apparel", slug="apparel")
        self.brand = Brand.objects.create(name="Kora", slug="kora")
        self.product = Product.objects.create(
            name="Merino Knit",
            slug="merino-knit",
            category=self.category,
            brand=self.brand,
            base_price=Decimal("2200.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="MRN-1",
            price=Decimal("2200.00"),
            stock_qty=5,
        )
        self.delivered_order = Order.objects.create(
            order_number="KM-TEST-DELIV",
            user=self.buyer,
            shipping_address_snapshot={"city": "Bengaluru"},
            status=Order.Status.DELIVERED,
            subtotal=Decimal("2200.00"),
            total_amount=Decimal("2200.00"),
        )
        OrderItem.objects.create(
            order=self.delivered_order,
            variant=self.variant,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.variant.sku,
            unit_price=Decimal("2200.00"),
            quantity=1,
            line_total=Decimal("2200.00"),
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

    def test_verified_buyer_review_lifecycle_and_permissions(self):
        reviews_url = reverse("product-reviews", args=[self.product.slug])

        # Non-buyer cannot post review.
        self.login_as(self.other)
        blocked = self.post_csrf(
            reviews_url, {"rating": 5, "title": "Fake", "comment": "Never bought it."}
        )
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)

        # Verified buyer can review once.
        self.post_csrf(reverse("auth-logout"))
        self.login_as(self.buyer)
        listing_before = self.client.get(reviews_url)
        self.assertTrue(listing_before.data["can_review"])

        created = self.post_csrf(
            reviews_url,
            {"rating": 4, "title": "Warm and soft", "comment": "Fits true to size."},
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        review_id = created.data["review"]["id"]

        duplicate = self.post_csrf(
            reviews_url, {"rating": 5, "title": "Again", "comment": "Duplicate attempt."}
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

        # Average rating and breakdown match.
        listing_after = self.client.get(reviews_url)
        self.assertEqual(listing_after.data["average_rating"], 4.0)
        self.assertEqual(listing_after.data["review_count"], 1)
        self.assertEqual(listing_after.data["rating_breakdown"][4], 1)
        self.assertFalse(listing_after.data["can_review"])

        # Edit own review updates average.
        detail_url = reverse("review-detail", args=[review_id])
        edited = self.patch_csrf(
            detail_url, {"rating": 5, "title": "Even better", "comment": "Washed great."}
        )
        self.assertEqual(edited.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(reviews_url).data["average_rating"], 5.0)

        # Other user cannot edit or delete buyer's review.
        self.post_csrf(reverse("auth-logout"))
        self.login_as(self.other)
        self.assertEqual(
            self.patch_csrf(detail_url, {"rating": 1, "comment": "Hijack"}).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.delete_csrf(detail_url).status_code, status.HTTP_404_NOT_FOUND)

        # Owner can delete.
        self.post_csrf(reverse("auth-logout"))
        self.login_as(self.buyer)
        self.assertEqual(self.delete_csrf(detail_url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get(reviews_url).data["review_count"], 0)
