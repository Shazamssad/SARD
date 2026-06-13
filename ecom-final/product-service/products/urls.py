from __future__ import annotations

from django.urls import path

from .views import (
    HealthView,
    ProductListCreateView,
    ProductDetailView,
    ReserveStockView,
    RestockView,
    TopProductsView,
)


urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("products/", ProductListCreateView.as_view(), name="product-list"),
    path("products/<uuid:pk>/", ProductDetailView.as_view(), name="product-detail"),
    path("products/<uuid:pk>/reserve/", ReserveStockView.as_view(), name="product-reserve"),
    path("products/<uuid:pk>/restock/", RestockView.as_view(), name="product-restock"),
    path("products/top/", TopProductsView.as_view(), name="product-top"),
]
