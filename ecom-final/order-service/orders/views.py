from __future__ import annotations

from decimal import Decimal
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Order, OrderItem, OrderStatus
from .serializers import CheckoutSerializer, OrderSerializer


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class CheckoutView(APIView):
    """Simplified checkout: accepts `user_id` and `items` payload and creates an order.

    This avoids external service calls during startup so the service can run for demo.
    """

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        items = payload.get("items", [])
        if not items:
            return Response({"detail": "no items"}, status=status.HTTP_400_BAD_REQUEST)

        total = Decimal("0")
        with transaction.atomic():
            order = Order.objects.create(
                user_id=payload["user_id"],
                shipping_address=payload.get("shipping_address", ""),
                contact_name=payload.get("contact_name", ""),
                contact_phone=payload.get("contact_phone", ""),
                status=OrderStatus.CONFIRMED,
                total_amount=Decimal("0"),
            )

            for it in items:
                qty = int(it.get("quantity", 1))
                unit_price = Decimal(str(it.get("unit_price", "0")))
                line_total = unit_price * qty
                OrderItem.objects.create(
                    order=order,
                    product_id=it.get("product_id"),
                    product_name=it.get("product_name", ""),
                    quantity=qty,
                    unit_price=unit_price,
                    line_total=line_total,
                )
                total += line_total

            order.total_amount = total
            order.save(update_fields=["total_amount"])

        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderListView(APIView):
    def get(self, request):
        user_id = request.query_params.get("user_id")
        qs = Order.objects.all()
        if user_id:
            qs = qs.filter(user_id=user_id)
        return Response(OrderSerializer(qs, many=True).data)


class OrderDetailView(APIView):
    def get(self, request, order_id: str):
        order = get_object_or_404(Order, id=order_id)
        return Response(OrderSerializer(order).data)


class OrderMarkPaidView(APIView):
    def post(self, request, order_id: str):
        order = get_object_or_404(Order, id=order_id)
        order.status = OrderStatus.PAID
        order.updated_at = timezone.now()
        order.save(update_fields=["status", "updated_at"])
        return Response(OrderSerializer(order).data)


class OrderMarkShippedView(APIView):
    def post(self, request, order_id: str):
        order = get_object_or_404(Order, id=order_id)
        order.status = OrderStatus.SHIPPED
        order.updated_at = timezone.now()
        order.save(update_fields=["status", "updated_at"])
        return Response(OrderSerializer(order).data)


class OrderCancelView(APIView):
    def post(self, request, order_id: str):
        order = get_object_or_404(Order, id=order_id)
        if order.status == OrderStatus.CANCELLED:
            return Response(OrderSerializer(order).data)
        order.status = OrderStatus.CANCELLED
        order.updated_at = timezone.now()
        order.save(update_fields=["status", "updated_at"])
        return Response(OrderSerializer(order).data)
