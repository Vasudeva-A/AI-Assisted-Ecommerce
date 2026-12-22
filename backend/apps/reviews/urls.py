from django.urls import path

from .views import ProductReviewsView, ReviewDetailView

urlpatterns = [
    path(
        "catalog/products/<slug:slug>/reviews/",
        ProductReviewsView.as_view(),
        name="product-reviews",
    ),
    path("reviews/<uuid:review_id>/", ReviewDetailView.as_view(), name="review-detail"),
]
