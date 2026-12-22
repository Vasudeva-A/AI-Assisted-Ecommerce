from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    CancelOrderSerializer,
    CheckoutPreviewSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    PlaceOrderSerializer,
)
from .services import (
    calculate_checkout_totals,
    cancel_user_order,
    get_user_order_detail,
    get_user_orders_queryset,
    place_cod_order,
    serialize_preview,
)


class OrderPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class CheckoutPreviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CheckoutPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        totals = calculate_checkout_totals(
            request.user,
            coupon_code=serializer.validated_data.get("coupon_code", ""),
        )
        return Response(serialize_preview(totals))


class PlaceOrderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order, created = place_cod_order(
            request.user,
            address_id=serializer.validated_data["address_id"],
            idempotency_key=serializer.validated_data["idempotency_key"],
            coupon_code=serializer.validated_data.get("coupon_code", ""),
        )
        return Response(
            {"order": OrderDetailSerializer(order).data, "duplicate": not created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class OrderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = get_user_orders_queryset(request.user)
        paginator = OrderPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(OrderListSerializer(page, many=True).data)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_number: str):
        order = get_user_order_detail(request.user, order_number)
        return Response({"order": OrderDetailSerializer(order).data})


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_number: str):
        serializer = CancelOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = cancel_user_order(
            request.user,
            order_number,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response({"order": OrderDetailSerializer(order).data})
