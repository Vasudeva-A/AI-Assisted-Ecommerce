from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.orders.models import Order, ReturnRequest
from apps.orders.payments import maybe_release_expired_orders

from .catalog_views import DashboardPagination
from .models import AuditLog
from .permissions import IsAdminOnly, IsAdminOrStaff
from .serializers import (
    AdminOrderDetailSerializer,
    AdminOrderListSerializer,
    AdminOrderUpdateSerializer,
    AdminReturnSerializer,
    AdminReturnUpdateSerializer,
    AuditLogSerializer,
)
from .services import admin_update_order, admin_update_return, get_overview_data
from .utils import build_csv_response


class AdminOverviewView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        data = get_overview_data(
            date_from_raw=request.query_params.get("date_from"),
            date_to_raw=request.query_params.get("date_to"),
        )
        return Response(data)


class AdminOrderListView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        maybe_release_expired_orders()
        queryset = (
            Order.objects.select_related("user")
            .annotate(item_count=Coalesce(Sum("items__quantity"), 0))
            .order_by("-created_at")
        )
        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(order_number__icontains=search)
                | Q(user__email__icontains=search)
                | Q(user__full_name__icontains=search)
            )
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        if request.query_params.get("export") == "csv":
            rows = [
                [
                    o.order_number,
                    o.user.email,
                    o.user.full_name,
                    o.status,
                    o.payment_method,
                    o.payment_status,
                    str(o.total_amount),
                    o.coupon_code_snapshot,
                    o.tracking_number,
                    o.created_at.isoformat(),
                ]
                for o in queryset[:5000]
            ]
            return build_csv_response(
                "orders.csv",
                [
                    "Order Number",
                    "Customer Email",
                    "Customer Name",
                    "Status",
                    "Payment Method",
                    "Payment Status",
                    "Total Amount",
                    "Coupon",
                    "Tracking Number",
                    "Created At",
                ],
                rows,
            )

        paginator = DashboardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AdminOrderListSerializer(page, many=True).data)


class AdminOrderDetailView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, _request, order_number: str):
        order = get_object_or_404(
            Order.objects.select_related("user").prefetch_related(
                "items", "status_history__changed_by"
            ),
            order_number=order_number,
        )
        return Response({"order": AdminOrderDetailSerializer(order).data})

    def patch(self, request, order_number: str):
        serializer = AdminOrderUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("status") == Order.Status.CANCELLED:
            existing = get_object_or_404(Order, order_number=order_number)
            if (
                existing.payment_status == Order.PaymentStatus.PAID
                and existing.payment_method == Order.PaymentMethod.RAZORPAY
                and request.user.role != User.Role.ADMIN
            ):
                return Response(
                    {"detail": "Only admins can cancel and refund paid orders."},
                    status=403,
                )
        order = admin_update_order(request, order_number, serializer.validated_data)
        return Response({"order": AdminOrderDetailSerializer(order).data})


class AdminReturnListView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        queryset = (
            ReturnRequest.objects.select_related("order", "order_item", "user")
            .prefetch_related("status_history__changed_by")
            .order_by("-created_at")
        )
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(order__order_number__icontains=search)
                | Q(user__email__icontains=search)
                | Q(order_item__product_name_snapshot__icontains=search)
            )

        paginator = DashboardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AdminReturnSerializer(page, many=True).data)


class AdminReturnDetailView(APIView):
    permission_classes = [IsAdminOrStaff]

    def patch(self, request, return_id):
        serializer = AdminReturnUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if (
            serializer.validated_data["status"] == ReturnRequest.Status.REFUNDED
            and request.user.role != User.Role.ADMIN
        ):
            return Response(
                {"detail": "Only admins can issue refunds."},
                status=403,
            )
        ret = admin_update_return(request, return_id, serializer.validated_data)
        return Response({"return_request": AdminReturnSerializer(ret).data})


class AdminAuditLogListView(APIView):
    permission_classes = [IsAdminOnly]

    def get(self, request):
        queryset = AuditLog.objects.select_related("actor").order_by("-created_at")
        target_type = (request.query_params.get("target_type") or "").strip()
        if target_type:
            queryset = queryset.filter(target_type=target_type)
        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(action__icontains=search)
                | Q(target_id__icontains=search)
                | Q(actor__email__icontains=search)
            )

        if request.query_params.get("export") == "csv":
            rows = [
                [
                    log.created_at.isoformat(),
                    log.actor.email if log.actor else "system",
                    log.action,
                    log.target_type,
                    log.target_id,
                    log.ip_address,
                    str(log.changes),
                ]
                for log in queryset[:5000]
            ]
            return build_csv_response(
                "audit-logs.csv",
                ["Timestamp", "Actor", "Action", "Target Type", "Target ID", "IP", "Changes"],
                rows,
            )

        paginator = DashboardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AuditLogSerializer(page, many=True).data)
