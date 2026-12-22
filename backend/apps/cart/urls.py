from django.urls import path

from .views import (
    CartClearView,
    CartDetailView,
    CartItemDetailView,
    CartItemsView,
    WishlistDetailView,
    WishlistListCreateView,
)

urlpatterns = [
    path("cart/", CartDetailView.as_view(), name="cart-detail"),
    path("cart/items/", CartItemsView.as_view(), name="cart-items-add"),
    path("cart/items/<uuid:item_id>/", CartItemDetailView.as_view(), name="cart-item-detail"),
    path("cart/clear/", CartClearView.as_view(), name="cart-clear"),
    path("wishlist/", WishlistListCreateView.as_view(), name="wishlist-list-create"),
    path("wishlist/<uuid:product_id>/", WishlistDetailView.as_view(), name="wishlist-detail"),
]
