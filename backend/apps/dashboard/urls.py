from django.urls import path

from .catalog_views import (
    AdminBrandDetailView,
    AdminBrandListCreateView,
    AdminCategoryDetailView,
    AdminCategoryListCreateView,
    AdminProductDetailView,
    AdminProductImageDeleteView,
    AdminProductImageUploadView,
    AdminProductListCreateView,
    AdminVariantCreateView,
    AdminVariantDetailView,
)
from .control_views import (
    AdminBannerDetailView,
    AdminBannerListCreateView,
    AdminCouponDetailView,
    AdminCouponListCreateView,
    AdminReviewDetailView,
    AdminReviewListView,
    AdminSiteSettingsView,
    AdminUserDetailView,
    AdminUserListView,
)
from .views import (
    AdminAuditLogListView,
    AdminOrderDetailView,
    AdminOrderListView,
    AdminOverviewView,
    AdminReturnDetailView,
    AdminReturnListView,
)

urlpatterns = [
    path("overview/", AdminOverviewView.as_view(), name="dashboard-overview"),
    path("products/", AdminProductListCreateView.as_view(), name="dashboard-products"),
    path(
        "products/<uuid:product_id>/",
        AdminProductDetailView.as_view(),
        name="dashboard-product-detail",
    ),
    path(
        "products/<uuid:product_id>/variants/",
        AdminVariantCreateView.as_view(),
        name="dashboard-variant-create",
    ),
    path(
        "variants/<uuid:variant_id>/",
        AdminVariantDetailView.as_view(),
        name="dashboard-variant-detail",
    ),
    path(
        "products/<uuid:product_id>/images/",
        AdminProductImageUploadView.as_view(),
        name="dashboard-image-upload",
    ),
    path(
        "images/<uuid:image_id>/",
        AdminProductImageDeleteView.as_view(),
        name="dashboard-image-delete",
    ),
    path("categories/", AdminCategoryListCreateView.as_view(), name="dashboard-categories"),
    path(
        "categories/<uuid:category_id>/",
        AdminCategoryDetailView.as_view(),
        name="dashboard-category-detail",
    ),
    path("brands/", AdminBrandListCreateView.as_view(), name="dashboard-brands"),
    path(
        "brands/<uuid:brand_id>/",
        AdminBrandDetailView.as_view(),
        name="dashboard-brand-detail",
    ),
    path("orders/", AdminOrderListView.as_view(), name="dashboard-orders"),
    path(
        "orders/<str:order_number>/",
        AdminOrderDetailView.as_view(),
        name="dashboard-order-detail",
    ),
    path("returns/", AdminReturnListView.as_view(), name="dashboard-returns"),
    path(
        "returns/<uuid:return_id>/",
        AdminReturnDetailView.as_view(),
        name="dashboard-return-detail",
    ),
    path("audit-logs/", AdminAuditLogListView.as_view(), name="dashboard-audit-logs"),
    path("users/", AdminUserListView.as_view(), name="dashboard-users"),
    path("users/<uuid:user_id>/", AdminUserDetailView.as_view(), name="dashboard-user-detail"),
    path("coupons/", AdminCouponListCreateView.as_view(), name="dashboard-coupons"),
    path(
        "coupons/<uuid:coupon_id>/",
        AdminCouponDetailView.as_view(),
        name="dashboard-coupon-detail",
    ),
    path("reviews/", AdminReviewListView.as_view(), name="dashboard-reviews"),
    path(
        "reviews/<uuid:review_id>/",
        AdminReviewDetailView.as_view(),
        name="dashboard-review-detail",
    ),
    path("banners/", AdminBannerListCreateView.as_view(), name="dashboard-banners"),
    path(
        "banners/<uuid:banner_id>/",
        AdminBannerDetailView.as_view(),
        name="dashboard-banner-detail",
    ),
    path("settings/", AdminSiteSettingsView.as_view(), name="dashboard-settings"),
]
