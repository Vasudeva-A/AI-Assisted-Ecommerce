from django.urls import path

from .views import (
    BrandListView,
    CategoryListView,
    HomeCatalogView,
    ProductDetailView,
    ProductListView,
)

urlpatterns = [
    path("home/", HomeCatalogView.as_view(), name="catalog-home"),
    path("categories/", CategoryListView.as_view(), name="catalog-categories"),
    path("brands/", BrandListView.as_view(), name="catalog-brands"),
    path("products/", ProductListView.as_view(), name="catalog-product-list"),
    path("products/<slug:slug>/", ProductDetailView.as_view(), name="catalog-product-detail"),
]
