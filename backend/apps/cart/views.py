from django.http import Http404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import enforce_csrf
from apps.catalog.serializers import build_media_url

from .serializers import AddCartItemSerializer, AddWishlistSerializer, UpdateCartItemSerializer
from .services import (
    add_item_to_cart,
    add_wishlist_item,
    clear_cart_items,
    get_cart_for_request,
    get_wishlist_queryset,
    remove_cart_item,
    remove_wishlist_item,
    serialize_cart_payload,
    set_cart_cookie,
    update_cart_item_quantity,
)


def _check_guest_csrf(request) -> None:
    if not (request.user and request.user.is_authenticated):
        enforce_csrf(request)


class CartDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        cart, _ = get_cart_for_request(request, create=False)
        return Response(serialize_cart_payload(cart, request=request))


class CartItemsView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        _check_guest_csrf(request)
        serializer = AddCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart, new_guest_token = get_cart_for_request(request, create=True)
        add_item_to_cart(
            cart=cart,
            variant_id=serializer.validated_data["variant_id"],
            quantity=serializer.validated_data["quantity"],
        )
        response = Response(
            serialize_cart_payload(cart, request=request),
            status=status.HTTP_201_CREATED,
        )
        if new_guest_token:
            set_cart_cookie(response, new_guest_token)
        return response


class CartItemDetailView(APIView):
    permission_classes = [AllowAny]

    def patch(self, request, item_id):
        _check_guest_csrf(request)
        cart, _ = get_cart_for_request(request, create=False)
        if cart is None:
            raise Http404("Cart item not found.")
        serializer = UpdateCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        update_cart_item_quantity(cart, item_id, serializer.validated_data["quantity"])
        return Response(serialize_cart_payload(cart, request=request))

    def delete(self, request, item_id):
        _check_guest_csrf(request)
        cart, _ = get_cart_for_request(request, create=False)
        if cart is None:
            raise Http404("Cart item not found.")
        remove_cart_item(cart, item_id)
        return Response(serialize_cart_payload(cart, request=request))


class CartClearView(APIView):
    permission_classes = [AllowAny]

    def delete(self, request):
        _check_guest_csrf(request)
        cart, _ = get_cart_for_request(request, create=False)
        if cart is not None:
            clear_cart_items(cart)
        return Response(serialize_cart_payload(cart, request=request))


class WishlistListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        items = get_wishlist_queryset(request.user)
        payload = []
        for item in items:
            product = item.product
            images = getattr(product, "prefetched_images", [])
            price = item.min_price if item.min_price else product.base_price
            payload.append(
                {
                    "id": str(item.id),
                    "product_id": str(product.id),
                    "product_name": product.name,
                    "product_slug": product.slug,
                    "brand_name": product.brand.name if product.brand else None,
                    "category_name": product.category.name,
                    "price": str(price),
                    "in_stock": (item.total_stock or 0) > 0,
                    "image_url": build_media_url(request, images[0].image) if images else None,
                    "created_at": item.created_at,
                }
            )
        return Response({"items": payload})

    def post(self, request):
        serializer = AddWishlistSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = add_wishlist_item(request.user, serializer.validated_data["product_id"])
        return Response(
            {"id": str(item.id), "product_id": str(item.product_id)},
            status=status.HTTP_201_CREATED,
        )


class WishlistDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, product_id):
        remove_wishlist_item(request.user, product_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
