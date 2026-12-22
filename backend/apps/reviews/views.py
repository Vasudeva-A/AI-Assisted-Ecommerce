from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Review
from .serializers import ReviewCreateUpdateSerializer, ReviewSerializer
from .services import (
    create_verified_review,
    delete_user_review,
    find_delivered_order_item,
    get_product_reviews_summary,
    get_visible_product,
    update_user_review,
)


class ReviewPagination(PageNumberPagination):
    page_size = 5
    page_size_query_param = "page_size"
    max_page_size = 20


class ProductReviewsView(APIView):
    throttle_classes = [ScopedRateThrottle]

    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "review_write"
            return super().get_throttles()
        return []

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated()]

    def get(self, request, slug: str):
        product = get_visible_product(slug)
        avg_rating, total_count, breakdown = get_product_reviews_summary(product)

        queryset = (
            Review.objects.filter(product=product, is_approved=True)
            .select_related("user")
            .order_by("-created_at")
        )
        paginator = ReviewPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serialized = ReviewSerializer(page, many=True, context={"request": request}).data

        can_review = False
        user_review = None
        if request.user and request.user.is_authenticated:
            existing = (
                Review.objects.select_related("user")
                .filter(product=product, user=request.user)
                .first()
            )
            if existing is not None:
                user_review = ReviewSerializer(existing, context={"request": request}).data
            elif find_delivered_order_item(request.user, product) is not None:
                can_review = True

        response = paginator.get_paginated_response(serialized)
        response.data["average_rating"] = avg_rating
        response.data["review_count"] = total_count
        response.data["rating_breakdown"] = breakdown
        response.data["can_review"] = can_review
        response.data["user_review"] = user_review
        return response

    def post(self, request, slug: str):
        product = get_visible_product(slug)
        serializer = ReviewCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = create_verified_review(request.user, product, serializer.validated_data)
        return Response(
            {"review": ReviewSerializer(review, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )


class ReviewDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, review_id):
        serializer = ReviewCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = update_user_review(request.user, review_id, serializer.validated_data)
        return Response({"review": ReviewSerializer(review, context={"request": request}).data})

    def delete(self, request, review_id):
        delete_user_review(request.user, review_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
