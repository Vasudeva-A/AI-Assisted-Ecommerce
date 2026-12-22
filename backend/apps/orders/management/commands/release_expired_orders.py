from django.core.management.base import BaseCommand

from apps.orders.payments import release_expired_orders_now


class Command(BaseCommand):
    help = "Cancel expired unpaid Razorpay orders and release reserved stock and coupons."

    def handle(self, *args, **options):
        released = release_expired_orders_now()
        self.stdout.write(self.style.SUCCESS(f"Released {released} expired order(s)."))
