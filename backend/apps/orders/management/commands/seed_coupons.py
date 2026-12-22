from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.orders.models import Coupon


class Command(BaseCommand):
    help = "Seed sample coupons (safe to run multiple times)."

    def handle(self, *args, **options):
        now = timezone.now()
        coupons = [
            {
                "code": "WELCOME10",
                "discount_type": Coupon.DiscountType.PERCENT,
                "discount_value": Decimal("10.00"),
                "min_order_amount": Decimal("1000.00"),
                "max_discount_amount": Decimal("500.00"),
                "usage_limit": None,
                "starts_at": now - timedelta(days=1),
                "expires_at": now + timedelta(days=180),
                "is_active": True,
            },
            {
                "code": "FLAT300",
                "discount_type": Coupon.DiscountType.FIXED,
                "discount_value": Decimal("300.00"),
                "min_order_amount": Decimal("2000.00"),
                "max_discount_amount": None,
                "usage_limit": 100,
                "starts_at": now - timedelta(days=1),
                "expires_at": now + timedelta(days=90),
                "is_active": True,
            },
            {
                "code": "EXPIRED50",
                "discount_type": Coupon.DiscountType.PERCENT,
                "discount_value": Decimal("50.00"),
                "min_order_amount": Decimal("0.00"),
                "max_discount_amount": Decimal("1000.00"),
                "usage_limit": None,
                "starts_at": now - timedelta(days=30),
                "expires_at": now - timedelta(days=1),
                "is_active": True,
            },
        ]
        for item in coupons:
            code = item.pop("code")
            Coupon.objects.update_or_create(code=code, defaults=item)

        self.stdout.write(self.style.SUCCESS(f"Seeded {Coupon.objects.count()} coupons."))
