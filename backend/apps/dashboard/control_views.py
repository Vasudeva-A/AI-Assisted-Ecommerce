from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.tokens import blacklist_all_user_tokens
from apps.orders.models import Coupon
from apps.reviews.models import Review

from .catalog_views import DashboardPagination
from .control_serializers import (
    AdminBannerSerializer,
    AdminCouponSerializer,
    AdminReviewModerationSerializer,
    AdminReviewSerializer,
    AdminUserListSerializer,
    AdminUserUpdateSerializer,
    SiteSettingSerializer,
    annotate_user_order_counts,
)
from .models import Banner
from .permissions import IsAdminOnly, IsAdminOrStaff
from .settings_service import get_site_settings, invalidate_site_settings_cache
from .utils import record_audit_log


class AdminUserListView(APIView):
    permission_classes = [IsAdminOnly]

    def get(self, request):
        queryset = annotate_user_order_counts(User.objects.all()).order_by("-created_at")
        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(Q(email__icontains=search) | Q(full_name__icontains=search))
        role = (request.query_params.get("role") or "").strip()
        if role:
            queryset = queryset.filter(role=role)
        is_active = (request.query_params.get("is_active") or "").strip().lower()
        if is_active == "true":
            queryset = queryset.filter(is_active=True)
        elif is_active == "false":
            queryset = queryset.filter(is_active=False)

        paginator = DashboardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AdminUserListSerializer(page, many=True).data)


class AdminUserDetailView(APIView):
    permission_classes = [IsAdminOnly]

    def get(self, _request, user_id):
        user = get_object_or_404(annotate_user_order_counts(User.objects.all()), pk=user_id)
        return Response({"user": AdminUserListSerializer(user).data})

    def patch(self, request, user_id):
        target = get_object_or_404(User, pk=user_id)
        serializer = AdminUserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_role = serializer.validated_data.get("role", target.role)
        new_active = serializer.validated_data.get("is_active", target.is_active)

        if target.pk == request.user.pk:
            if not new_active:
                raise ValidationError({"is_active": "You cannot deactivate your own account."})
            if new_role != User.Role.ADMIN:
                raise ValidationError({"role": "You cannot demote yourself from admin."})

        # Ensure at least one active admin always remains in the system.
        removing_admin_access = target.role == User.Role.ADMIN and (
            not new_active or new_role != User.Role.ADMIN
        )
        if removing_admin_access:
            other_active_admin_exists = (
                User.objects.filter(role=User.Role.ADMIN, is_active=True)
                .exclude(pk=target.pk)
                .exists()
            )
            if not other_active_admin_exists:
                raise ValidationError(
                    {"detail": "Cannot deactivate or demote the last active admin."}
                )

        changes = {}
        with transaction.atomic():
            if new_role != target.role:
                changes["role"] = {"from": target.role, "to": new_role}
                target.role = new_role
                target.is_staff = new_role in (User.Role.ADMIN, User.Role.STAFF)
            if new_active != target.is_active:
                changes["is_active"] = {"from": target.is_active, "to": new_active}
                target.is_active = new_active
            if changes:
                target.save(update_fields=["role", "is_staff", "is_active", "updated_at"])
                if not new_active:
                    blacklist_all_user_tokens(target)

        if changes:
            record_audit_log(
                request,
                action="user.update",
                target_type="user",
                target_id=str(target.id),
                changes=changes,
            )

        refreshed = annotate_user_order_counts(User.objects.all()).get(pk=target.pk)
        return Response({"user": AdminUserListSerializer(refreshed).data})


class AdminCouponListCreateView(APIView):
    permission_classes = [IsAdminOnly]

    def get(self, request):
        queryset = Coupon.objects.all().order_by("-created_at")
        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(code__icontains=search)
        is_active = (request.query_params.get("is_active") or "").strip().lower()
        if is_active == "true":
            queryset = queryset.filter(is_active=True)
        elif is_active == "false":
            queryset = queryset.filter(is_active=False)

        paginator = DashboardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AdminCouponSerializer(page, many=True).data)

    def post(self, request):
        serializer = AdminCouponSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coupon = serializer.save()
        record_audit_log(
            request,
            action="coupon.create",
            target_type="coupon",
            target_id=str(coupon.id),
            changes={"code": coupon.code, "discount_value": str(coupon.discount_value)},
        )
        return Response(
            {"coupon": AdminCouponSerializer(coupon).data}, status=status.HTTP_201_CREATED
        )


class AdminCouponDetailView(APIView):
    permission_classes = [IsAdminOnly]

    def patch(self, request, coupon_id):
        coupon = get_object_or_404(Coupon, pk=coupon_id)
        before = {"is_active": coupon.is_active, "discount_value": str(coupon.discount_value)}
        serializer = AdminCouponSerializer(coupon, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        coupon = serializer.save()
        record_audit_log(
            request,
            action="coupon.update",
            target_type="coupon",
            target_id=str(coupon.id),
            changes={
                "code": coupon.code,
                "before": before,
                "after": {
                    "is_active": coupon.is_active,
                    "discount_value": str(coupon.discount_value),
                },
            },
        )
        return Response({"coupon": AdminCouponSerializer(coupon).data})


class AdminReviewListView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        queryset = Review.objects.select_related("product", "user").order_by("-created_at")
        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(product__name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(comment__icontains=search)
            )
        is_approved = (request.query_params.get("is_approved") or "").strip().lower()
        if is_approved == "true":
            queryset = queryset.filter(is_approved=True)
        elif is_approved == "false":
            queryset = queryset.filter(is_approved=False)

        paginator = DashboardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AdminReviewSerializer(page, many=True).data)


class AdminReviewDetailView(APIView):
    permission_classes = [IsAdminOrStaff]

    def patch(self, request, review_id):
        review = get_object_or_404(Review.objects.select_related("product", "user"), pk=review_id)
        serializer = AdminReviewModerationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        old_approved = review.is_approved
        review.is_approved = serializer.validated_data["is_approved"]
        review.moderation_reason = (
            serializer.validated_data.get("moderation_reason") or ""
        ).strip()
        review.save(update_fields=["is_approved", "moderation_reason", "updated_at"])
        record_audit_log(
            request,
            action="review.moderate",
            target_type="review",
            target_id=str(review.id),
            changes={
                "is_approved": {"from": old_approved, "to": review.is_approved},
                "reason": review.moderation_reason,
            },
        )
        return Response({"review": AdminReviewSerializer(review).data})


class AdminBannerListCreateView(APIView):
    permission_classes = [IsAdminOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        banners = Banner.objects.all().order_by("sort_order", "-created_at")
        return Response(
            {
                "banners": AdminBannerSerializer(
                    banners, many=True, context={"request": request}
                ).data
            }
        )

    def post(self, request):
        serializer = AdminBannerSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        banner = serializer.save()
        record_audit_log(
            request,
            action="banner.create",
            target_type="banner",
            target_id=str(banner.id),
            changes={"title": banner.title, "link_url": banner.link_url},
        )
        return Response(
            {"banner": AdminBannerSerializer(banner, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )


class AdminBannerDetailView(APIView):
    permission_classes = [IsAdminOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def patch(self, request, banner_id):
        banner = get_object_or_404(Banner, pk=banner_id)
        serializer = AdminBannerSerializer(
            banner, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        banner = serializer.save()
        record_audit_log(
            request,
            action="banner.update",
            target_type="banner",
            target_id=str(banner.id),
            changes={"title": banner.title, "is_active": banner.is_active},
        )
        return Response(
            {"banner": AdminBannerSerializer(banner, context={"request": request}).data}
        )

    def delete(self, request, banner_id):
        banner = get_object_or_404(Banner, pk=banner_id)
        title = banner.title
        if banner.image:
            banner.image.delete(save=False)
        banner.delete()
        record_audit_log(
            request,
            action="banner.delete",
            target_type="banner",
            target_id=str(banner_id),
            changes={"title": title},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminSiteSettingsView(APIView):
    permission_classes = [IsAdminOnly]

    def get(self, _request):
        setting = get_site_settings()
        return Response({"settings": SiteSettingSerializer(setting).data})

    def put(self, request):
        return self._update(request, partial=False)

    def patch(self, request):
        return self._update(request, partial=True)

    def _update(self, request, *, partial: bool):
        setting = get_site_settings()
        before = {
            "store_name": setting.store_name,
            "shipping_fee": str(setting.shipping_fee),
            "free_shipping_threshold": str(setting.free_shipping_threshold),
            "return_window_days": setting.return_window_days,
        }
        serializer = SiteSettingSerializer(setting, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        setting = serializer.save()
        invalidate_site_settings_cache()
        record_audit_log(
            request,
            action="settings.update",
            target_type="site_setting",
            target_id=setting.key,
            changes={
                "before": before,
                "after": {
                    "store_name": setting.store_name,
                    "shipping_fee": str(setting.shipping_fee),
                    "free_shipping_threshold": str(setting.free_shipping_threshold),
                    "return_window_days": setting.return_window_days,
                },
            },
        )
        return Response({"settings": SiteSettingSerializer(setting).data})
