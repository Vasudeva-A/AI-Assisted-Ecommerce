from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.catalog.models import Product
from apps.orders.models import Order, OrderItem

from .models import Review


def get_visible_product(slug: str) -> Product:
    return get_object_or_404(
        Product.objects.filter(is_active=True, category__is_active=True).filter(
            Q(brand__isnull=True) | Q(brand__is_active=True)
        ),
        slug=slug,
    )


def find_delivered_order_item(user, product: Product) -> OrderItem | None:
    return (
        OrderItem.objects.filter(
            order__user=user,
            order__status=Order.Status.DELIVERED,
            variant__product=product,
        )
        .order_by("-order__created_at")
        .first()
    )


def get_product_reviews_summary(product: Product) -> tuple[float, int, dict[int, int]]:
    stats = Review.objects.filter(product=product, is_approved=True).aggregate(
        average_rating=Avg("rating"),
        review_count=Count("id"),
    )
    breakdown = {rating: 0 for rating in range(1, 6)}
    rows = (
        Review.objects.filter(product=product, is_approved=True)
        .values("rating")
        .annotate(count=Count("id"))
    )
    for row in rows:
        breakdown[row["rating"]] = row["count"]
    avg_val = round(float(stats["average_rating"] or 0), 2)
    return avg_val, stats["review_count"] or 0, breakdown


def create_verified_review(user, product: Product, data: dict) -> Review:
    delivered_item = find_delivered_order_item(user, product)
    if delivered_item is None:
        raise PermissionDenied("Only customers with a delivered order can review this product.")

    if Review.objects.filter(product=product, user=user).exists():
        raise ValidationError({"detail": "You have already reviewed this product."})

    return Review.objects.create(
        product=product,
        user=user,
        order_item=delivered_item,
        rating=data["rating"],
        title=(data.get("title") or "").strip(),
        comment=data["comment"],
        is_verified_purchase=True,
        is_approved=True,
    )


def update_user_review(user, review_id, data: dict) -> Review:
    review = get_object_or_404(Review.objects.select_related("user"), pk=review_id, user=user)
    review.rating = data["rating"]
    review.title = (data.get("title") or "").strip()
    review.comment = data["comment"]
    review.save(update_fields=["rating", "title", "comment", "updated_at"])
    return review


def delete_user_review(user, review_id) -> None:
    review = get_object_or_404(Review, pk=review_id, user=user)
    review.delete()
