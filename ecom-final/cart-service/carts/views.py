from __future__ import annotations

import os
from decimal import Decimal

import httpx
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CartItem
from .serializers import (
    CartItemCreateSerializer,
    CartItemSerializer,
    CartItemUpdateSerializer,
    CartSummarySerializer,
)


PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:8001")


def fetch_product(product_id: str) -> dict:
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(f"{PRODUCT_SERVICE_URL}/products/{product_id}/")
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as error:
        detail = error.response.json().get("detail", error.response.text)
        raise ValueError(detail) from error
    except Exception as error:
        raise ValueError(f"Product lookup failed: {error}") from error


def build_summary(user_id: str):
    items = list(CartItem.objects.filter(user_id=user_id))
    total = sum((item.line_total for item in items), Decimal("0.00"))
    return {
        "user_id": user_id,
        "items": items,
        "item_count": len(items),
        "total": total,
    }


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class CartDetailView(APIView):
    def get(self, request, user_id: str):
        summary = build_summary(user_id)
        return Response(CartSummarySerializer(summary).data)

    def delete(self, request, user_id: str):
        CartItem.objects.filter(user_id=user_id).delete()
        summary = build_summary(user_id)
        return Response(CartSummarySerializer(summary).data)


class CartItemListCreateView(APIView):
    def post(self, request, user_id: str):
        serializer = CartItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        try:
            product = fetch_product(payload["product_id"])
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            item, created = CartItem.objects.select_for_update().get_or_create(
                user_id=user_id,
                product_id=payload["product_id"],
                defaults={
                    "product_name": product["name"],
                    "unit_price": product["price"],
                    "quantity": payload["quantity"],
                },
            )
            if not created:
                item.quantity += payload["quantity"]
                item.product_name = product["name"]
                item.unit_price = product["price"]
                item.updated_at = timezone.now()
                item.save(update_fields=["quantity", "product_name", "unit_price", "updated_at"])

        summary = build_summary(user_id)
        return Response(CartSummarySerializer(summary).data, status=status.HTTP_201_CREATED)


class CartItemDetailView(APIView):
    def put(self, request, user_id: str, item_id: str):
        serializer = CartItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = get_object_or_404(CartItem, id=item_id, user_id=user_id)
        item.quantity = serializer.validated_data["quantity"]
        item.updated_at = timezone.now()
        item.save(update_fields=["quantity", "updated_at"])
        return Response(CartSummarySerializer(build_summary(user_id)).data)

    def delete(self, request, user_id: str, item_id: str):
        CartItem.objects.filter(id=item_id, user_id=user_id).delete()
        return Response(CartSummarySerializer(build_summary(user_id)).data)
