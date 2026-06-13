from __future__ import annotations

from django.db.models import Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Product
from .serializers import (
    CategorySerializer,
    ProductListSerializer,
    ProductDetailSerializer,
    ProductCreateSerializer,
    ProductUpdateSerializer,
    StockChangeSerializer,
)


class HealthView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"status": "ok", "service": "product-service"})


class ProductListCreateView(generics.ListCreateAPIView):
    """List products with search and pagination. Create product (staff only)."""
    queryset = Product.objects.select_related("category").all()
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        qs = Product.objects.select_related("category").filter(is_active=True)
        q = self.request.query_params.get("q") or self.request.query_params.get("search")
        category = self.request.query_params.get("category")
        ordering = self.request.query_params.get("ordering", "-created_at")

        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))
        if category:
            qs = qs.filter(category__slug__iexact=category)

        return qs.order_by(ordering)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ProductCreateSerializer
        return ProductListSerializer

    def create(self, request, *args, **kwargs):
        if not request.user or not request.user.is_staff:
            return Response({"detail": "Only staff can create products"}, status=status.HTTP_403_FORBIDDEN)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.save()
        return Response(ProductDetailSerializer(product).data, status=status.HTTP_201_CREATED)


class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Product.objects.select_related("category").all()

    def get_serializer_class(self):
        if self.request.method in {"PUT", "PATCH"}:
            return ProductUpdateSerializer
        return ProductDetailSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            instance.view_count = instance.view_count + 1
            instance.save(update_fields=["view_count"])
        except Exception:
            pass
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        if not request.user or not request.user.is_staff:
            return Response({"detail": "Only staff can update products"}, status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if not request.user or not request.user.is_staff:
            return Response({"detail": "Only staff can delete products"}, status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)


class ReserveStockView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, pk):
        try:
            product = Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            return Response({"detail": "Product not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = StockChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        qty = serializer.validated_data["quantity"]
        if product.stock < qty:
            return Response({"detail": "Insufficient stock"}, status=status.HTTP_409_CONFLICT)
        product.stock -= qty
        product.save(update_fields=["stock"])
        return Response(ProductDetailSerializer(product).data)


class RestockView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, pk):
        try:
            product = Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            return Response({"detail": "Product not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = StockChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product.stock += serializer.validated_data["quantity"]
        product.save(update_fields=["stock"])
        return Response(ProductDetailSerializer(product).data)


class TopProductsView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        limit = int(request.query_params.get("limit", 5))
        products = Product.objects.filter(is_active=True).order_by("-view_count")[:limit]
        serializer = ProductListSerializer(products, many=True)
        return Response({"products": serializer.data})
