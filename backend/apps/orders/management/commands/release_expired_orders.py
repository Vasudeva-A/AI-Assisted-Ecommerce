from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.orders.models import Order, Payment
from apps.orders.services import cancel_user_order


class Command(BaseCommand):
    help = "Cancel expired unpaid Razorpay orders and release reserved stock and coupons."

    def handle(self, *args, **options):
        now = timezone.now()
        expired_orders = list(
            Order.objects.filter(
                payment_method=Order.PaymentMethod.RAZORPAY,
                status=Order.Status.PENDING,
                payment_status__in=(Order.PaymentStatus.PENDING, Order.PaymentStatus.FAILED),
                payment_expires_at__lte=now,
            ).select_related("user")
        )
        released = 0
        for order in expired_orders:
            try:
                cancel_user_order(
                    order.user,
                    order.order_number,
                    reason="Payment window expired; stock reservation released.",
                )
                Payment.objects.filter(
                    order=order,
                    status=Payment.Status.CREATED,
                ).update(
                    status=Payment.Status.FAILED,
                    failure_reason="Payment timed out.",
                    updated_at=now,
                )
                released += 1
            except Exception as exc:
                self.stderr.write(f"Failed to release {order.order_number}: {exc}")

        self.stdout.write(self.style.SUCCESS(f"Released {released} expired order(s)."))
