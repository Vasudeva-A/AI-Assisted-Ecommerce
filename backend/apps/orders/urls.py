from django.urls import path

from .views import (
    CheckoutPreviewView,
    OrderCancelView,
    OrderDetailView,
    OrderListView,
    PlaceOrderView,
)

urlpatterns = [
    path("checkout/preview/", CheckoutPreviewView.as_view(), name="checkout-preview"),
    path("checkout/orders/", PlaceOrderView.as_view(), name="checkout-place-order"),
    path("orders/", OrderListView.as_view(), name="order-list"),
    path("orders/<str:order_number>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:order_number>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
]
