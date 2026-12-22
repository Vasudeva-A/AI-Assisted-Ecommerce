import json

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .invoice import build_invoice_pdf
from .models import Order
from .payments import (
    create_razorpay_checkout_order,
    is_razorpay_enabled,
    mark_order_paid_once,
    mark_razorpay_payment_failed,
    maybe_release_expired_orders,
    retry_razorpay_payment,
    verify_razorpay_payment_signature,
    verify_razorpay_webhook_signature,
)
from .returns import create_return_request
from .serializers import (
    CancelOrderSerializer,
    CheckoutPreviewSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    PlaceOrderSerializer,
    RazorpayFailSerializer,
    RazorpayVerifySerializer,
    ReturnRequestCreateSerializer,
    ReturnRequestSerializer,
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


class CheckoutConfigView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, _request):
        maybe_release_expired_orders()
        try:
            razorpay_enabled = is_razorpay_enabled()
        except ImproperlyConfigured:
            return Response(
                {"detail": "Live payment keys are not permitted."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return Response({"codEnabled": True, "razorpayEnabled": razorpay_enabled})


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
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "checkout"

    def post(self, request):
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        method = serializer.validated_data["payment_method"]

        if method == Order.PaymentMethod.RAZORPAY:
            order, rzp_config, created = create_razorpay_checkout_order(
                request.user,
                address_id=serializer.validated_data["address_id"],
                idempotency_key=serializer.validated_data["idempotency_key"],
                coupon_code=serializer.validated_data.get("coupon_code", ""),
            )
            return Response(
                {
                    "order": OrderDetailSerializer(order).data,
                    "razorpay": rzp_config,
                    "duplicate": not created,
                },
                status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            )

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


class RazorpayVerifyView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "checkout"

    def post(self, request):
        serializer = RazorpayVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        provider_order_id = serializer.validated_data["razorpay_order_id"]
        provider_payment_id = serializer.validated_data["razorpay_payment_id"]
        signature = serializer.validated_data["razorpay_signature"]

        # Ensure the referenced order belongs to the authenticated user.
        order_ref = get_object_or_404(
            Order,
            payments__provider_order_id=provider_order_id,
            user=request.user,
        )
        if not verify_razorpay_payment_signature(provider_order_id, provider_payment_id, signature):
            return Response(
                {"detail": "Invalid payment signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        _updated_order, marked_paid = mark_order_paid_once(
            provider_order_id,
            provider_payment_id,
            source="checkout callback",
        )
        detail = get_user_order_detail(request.user, order_ref.order_number)
        return Response({"order": OrderDetailSerializer(detail).data, "newly_paid": marked_paid})


class RazorpayFailView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = RazorpayFailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = mark_razorpay_payment_failed(
            request.user,
            provider_order_id=serializer.validated_data["razorpay_order_id"],
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response({"order": OrderDetailSerializer(order).data})


@method_decorator(csrf_exempt, name="dispatch")
class RazorpayWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        signature = request.headers.get("X-Razorpay-Signature", "")
        if not verify_razorpay_webhook_signature(request.body, signature):
            return Response(
                {"detail": "Invalid webhook signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payload = json.loads(request.body.decode("utf-8"))
        except ValueError:
            return Response({"detail": "Invalid JSON."}, status=status.HTTP_400_BAD_REQUEST)

        event = payload.get("event", "")
        if event == "payment.captured":
            entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
            provider_order_id = entity.get("order_id")
            provider_payment_id = entity.get("id")
            if provider_order_id and provider_payment_id:
                mark_order_paid_once(
                    provider_order_id,
                    provider_payment_id,
                    source="webhook",
                    raw_meta={"event": event},
                )

        return Response({"status": "ok"})


class OrderRetryPaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_number: str):
        rzp_config = retry_razorpay_payment(request.user, order_number)
        return Response({"razorpay": rzp_config})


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


class OrderInvoiceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_number: str):
        order = get_user_order_detail(request.user, order_number)
        pdf_bytes = build_invoice_pdf(order)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="invoice-{order.order_number}.pdf"'
        return response


class OrderReturnView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_number: str):
        order = get_user_order_detail(request.user, order_number)
        return Response(
            {"returns": ReturnRequestSerializer(order.return_requests.all(), many=True).data}
        )

    def post(self, request, order_number: str):
        serializer = ReturnRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ret = create_return_request(
            request.user,
            order_number,
            order_item_id=serializer.validated_data["order_item_id"],
            quantity=serializer.validated_data["quantity"],
            reason=serializer.validated_data["reason"],
        )
        return Response(
            {"return_request": ReturnRequestSerializer(ret).data},
            status=status.HTTP_201_CREATED,
        )
