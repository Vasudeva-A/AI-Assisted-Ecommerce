from django.urls import path

from .views import (
    CheckoutConfigView,
    CheckoutPreviewView,
    OrderCancelView,
    OrderDetailView,
    OrderInvoiceView,
    OrderListView,
    OrderRetryPaymentView,
    OrderReturnView,
    PlaceOrderView,
    RazorpayFailView,
    RazorpayVerifyView,
    RazorpayWebhookView,
)

urlpatterns = [
    path("checkout/config/", CheckoutConfigView.as_view(), name="checkout-config"),
    path("checkout/preview/", CheckoutPreviewView.as_view(), name="checkout-preview"),
    path("checkout/orders/", PlaceOrderView.as_view(), name="checkout-place-order"),
    path("payments/razorpay/verify/", RazorpayVerifyView.as_view(), name="razorpay-verify"),
    path("payments/razorpay/fail/", RazorpayFailView.as_view(), name="razorpay-fail"),
    path("payments/razorpay/webhook/", RazorpayWebhookView.as_view(), name="razorpay-webhook"),
    path("orders/", OrderListView.as_view(), name="order-list"),
    path("orders/<str:order_number>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:order_number>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
    path(
        "orders/<str:order_number>/retry-payment/",
        OrderRetryPaymentView.as_view(),
        name="order-retry-payment",
    ),
    path("orders/<str:order_number>/invoice/", OrderInvoiceView.as_view(), name="order-invoice"),
    path("orders/<str:order_number>/returns/", OrderReturnView.as_view(), name="order-returns"),
]
