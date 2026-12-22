from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .pagination import CatalogPagination
from .serializers import (
    BrandSerializer,
    CategorySummarySerializer,
    ProductDetailSerializer,
    ProductListSerializer,
)
from .services import (
    build_product_list_queryset,
    get_active_brands,
    get_active_categories,
    get_home_data,
    get_product_detail,
)


class HomeCatalogView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from apps.dashboard.settings_service import (
            get_active_banners,
            get_public_site_settings_dict,
        )

        from .serializers import build_media_url

        data = get_home_data()
        context = {"request": request}
        banners = [
            {
                "id": str(b.id),
                "title": b.title,
                "subtitle": b.subtitle,
                "image_url": build_media_url(request, b.image),
                "link_url": b.link_url,
            }
            for b in get_active_banners()
        ]
        return Response(
            {
                "banners": banners,
                "site_settings": get_public_site_settings_dict(),
                "categories": CategorySummarySerializer(
                    data["categories"], many=True, context=context
                ).data,
                "brands": BrandSerializer(data["brands"], many=True, context=context).data,
                "featured_products": ProductListSerializer(
                    data["featured_products"], many=True, context=context
                ).data,
                "newest_products": ProductListSerializer(
                    data["newest_products"], many=True, context=context
                ).data,
            }
        )


class CategoryListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        categories = get_active_categories()
        return Response(
            {
                "categories": CategorySummarySerializer(
                    categories, many=True, context={"request": request}
                ).data
            }
        )


class BrandListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        brands = get_active_brands()
        return Response(
            {"brands": BrandSerializer(brands, many=True, context={"request": request}).data}
        )


class ProductListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        queryset = build_product_list_queryset(request.query_params)
        paginator = CatalogPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ProductListSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)


class ProductDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug: str):
        product, related = get_product_detail(slug)
        context = {"request": request}
        return Response(
            {
                "product": ProductDetailSerializer(product, context=context).data,
                "related_products": ProductListSerializer(related, many=True, context=context).data,
            }
        )
