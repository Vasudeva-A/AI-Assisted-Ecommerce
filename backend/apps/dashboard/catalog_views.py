from django.db.models import Count, ProtectedError, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Brand, Category, Product, ProductImage, ProductVariant

from .permissions import IsAdminOrStaff
from .serializers import (
    AdminBrandSerializer,
    AdminCategorySerializer,
    AdminProductDetailSerializer,
    AdminProductImageSerializer,
    AdminProductImageUploadSerializer,
    AdminProductListSerializer,
    AdminProductVariantSerializer,
    AdminProductWriteSerializer,
)
from .utils import record_audit_log


class DashboardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class AdminProductListCreateView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request):
        queryset = (
            Product.objects.select_related("category", "brand")
            .annotate(
                variant_count=Count("variants", distinct=True),
                total_stock=Coalesce(Sum("variants__stock_qty"), 0),
            )
            .order_by("-updated_at")
        )
        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(Q(name__icontains=search) | Q(slug__icontains=search))
        is_active = (request.query_params.get("is_active") or "").strip().lower()
        if is_active == "true":
            queryset = queryset.filter(is_active=True)
        elif is_active == "false":
            queryset = queryset.filter(is_active=False)

        paginator = DashboardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AdminProductListSerializer(page, many=True).data)

    def post(self, request):
        serializer = AdminProductWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.save()
        record_audit_log(
            request,
            action="product.create",
            target_type="product",
            target_id=str(product.id),
            changes={"name": product.name, "slug": product.slug},
        )
        detail = (
            Product.objects.select_related("category", "brand")
            .prefetch_related("variants", "images")
            .get(pk=product.pk)
        )
        return Response(
            {"product": AdminProductDetailSerializer(detail, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )


class AdminProductDetailView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request, product_id):
        product = get_object_or_404(
            Product.objects.select_related("category", "brand").prefetch_related(
                "variants", "images"
            ),
            pk=product_id,
        )
        return Response(
            {"product": AdminProductDetailSerializer(product, context={"request": request}).data}
        )

    def patch(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id)
        before = {
            "name": product.name,
            "is_active": product.is_active,
            "base_price": str(product.base_price),
        }
        serializer = AdminProductWriteSerializer(product, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        product = serializer.save()
        after = {
            "name": product.name,
            "is_active": product.is_active,
            "base_price": str(product.base_price),
        }
        record_audit_log(
            request,
            action="product.update",
            target_type="product",
            target_id=str(product.id),
            changes={"before": before, "after": after},
        )
        detail = (
            Product.objects.select_related("category", "brand")
            .prefetch_related("variants", "images")
            .get(pk=product.pk)
        )
        return Response(
            {"product": AdminProductDetailSerializer(detail, context={"request": request}).data}
        )

    def delete(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id)
        name = product.name
        product.delete()
        record_audit_log(
            request,
            action="product.delete",
            target_type="product",
            target_id=str(product_id),
            changes={"name": name},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminVariantCreateView(APIView):
    permission_classes = [IsAdminOrStaff]

    def post(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id)
        serializer = AdminProductVariantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        variant = serializer.save(product=product)
        record_audit_log(
            request,
            action="variant.create",
            target_type="product_variant",
            target_id=str(variant.id),
            changes={"sku": variant.sku, "stock_qty": variant.stock_qty},
        )
        return Response(
            {"variant": AdminProductVariantSerializer(variant).data},
            status=status.HTTP_201_CREATED,
        )


class AdminVariantDetailView(APIView):
    permission_classes = [IsAdminOrStaff]

    def patch(self, request, variant_id):
        variant = get_object_or_404(ProductVariant, pk=variant_id)
        old_stock = variant.stock_qty
        old_price = str(variant.price)
        serializer = AdminProductVariantSerializer(variant, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        variant = serializer.save()
        record_audit_log(
            request,
            action="variant.update",
            target_type="product_variant",
            target_id=str(variant.id),
            changes={
                "sku": variant.sku,
                "stock_qty": {"from": old_stock, "to": variant.stock_qty},
                "price": {"from": old_price, "to": str(variant.price)},
            },
        )
        return Response({"variant": AdminProductVariantSerializer(variant).data})

    def delete(self, request, variant_id):
        variant = get_object_or_404(ProductVariant, pk=variant_id)
        sku = variant.sku
        variant.delete()
        record_audit_log(
            request,
            action="variant.delete",
            target_type="product_variant",
            target_id=str(variant_id),
            changes={"sku": sku},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminProductImageUploadView(APIView):
    permission_classes = [IsAdminOrStaff]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, product_id):
        product = get_object_or_404(Product, pk=product_id)
        serializer = AdminProductImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        is_primary = serializer.validated_data.get("is_primary", False)
        if is_primary:
            ProductImage.objects.filter(product=product, is_primary=True).update(is_primary=False)
        image_obj = ProductImage.objects.create(
            product=product,
            image=serializer.validated_data["image"],
            alt_text=serializer.validated_data.get("alt_text", ""),
            is_primary=is_primary,
            sort_order=serializer.validated_data.get("sort_order", 0),
        )
        record_audit_log(
            request,
            action="product_image.upload",
            target_type="product",
            target_id=str(product.id),
            changes={"image_id": str(image_obj.id), "is_primary": is_primary},
        )
        return Response(
            {"image": AdminProductImageSerializer(image_obj, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )


class AdminProductImageDeleteView(APIView):
    permission_classes = [IsAdminOrStaff]

    def delete(self, request, image_id):
        image_obj = get_object_or_404(ProductImage, pk=image_id)
        product_id = str(image_obj.product_id)
        if image_obj.image:
            image_obj.image.delete(save=False)
        image_obj.delete()
        record_audit_log(
            request,
            action="product_image.delete",
            target_type="product",
            target_id=product_id,
            changes={"image_id": str(image_id)},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminCategoryListCreateView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, _request):
        categories = (
            Category.objects.select_related("parent")
            .annotate(product_count=Count("products"))
            .order_by("sort_order", "name")
        )
        return Response({"categories": AdminCategorySerializer(categories, many=True).data})

    def post(self, request):
        serializer = AdminCategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        record_audit_log(
            request,
            action="category.create",
            target_type="category",
            target_id=str(category.id),
            changes={"name": category.name, "slug": category.slug},
        )
        return Response(
            {"category": AdminCategorySerializer(category).data},
            status=status.HTTP_201_CREATED,
        )


class AdminCategoryDetailView(APIView):
    permission_classes = [IsAdminOrStaff]

    def patch(self, request, category_id):
        category = get_object_or_404(Category, pk=category_id)
        serializer = AdminCategorySerializer(category, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        record_audit_log(
            request,
            action="category.update",
            target_type="category",
            target_id=str(category.id),
            changes={"name": category.name, "is_active": category.is_active},
        )
        return Response({"category": AdminCategorySerializer(category).data})

    def delete(self, request, category_id):
        category = get_object_or_404(Category, pk=category_id)
        name = category.name
        try:
            category.delete()
        except ProtectedError:
            return Response(
                {"detail": "Cannot delete category that still has products."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        record_audit_log(
            request,
            action="category.delete",
            target_type="category",
            target_id=str(category_id),
            changes={"name": name},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminBrandListCreateView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, _request):
        brands = Brand.objects.annotate(product_count=Count("products")).order_by("name")
        return Response({"brands": AdminBrandSerializer(brands, many=True).data})

    def post(self, request):
        serializer = AdminBrandSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        brand = serializer.save()
        record_audit_log(
            request,
            action="brand.create",
            target_type="brand",
            target_id=str(brand.id),
            changes={"name": brand.name, "slug": brand.slug},
        )
        return Response(
            {"brand": AdminBrandSerializer(brand).data},
            status=status.HTTP_201_CREATED,
        )


class AdminBrandDetailView(APIView):
    permission_classes = [IsAdminOrStaff]

    def patch(self, request, brand_id):
        brand = get_object_or_404(Brand, pk=brand_id)
        serializer = AdminBrandSerializer(brand, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        brand = serializer.save()
        record_audit_log(
            request,
            action="brand.update",
            target_type="brand",
            target_id=str(brand.id),
            changes={"name": brand.name, "is_active": brand.is_active},
        )
        return Response({"brand": AdminBrandSerializer(brand).data})

    def delete(self, request, brand_id):
        brand = get_object_or_404(Brand, pk=brand_id)
        name = brand.name
        try:
            brand.delete()
        except ProtectedError:
            return Response(
                {"detail": "Cannot delete brand that still has products."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        record_audit_log(
            request,
            action="brand.delete",
            target_type="brand",
            target_id=str(brand_id),
            changes={"name": name},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
