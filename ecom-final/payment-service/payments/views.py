from __future__ import annotations

import os
from decimal import Decimal
from uuid import uuid4

import requests
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Payment, PaymentStatus
from .serializers import (
    PaymentCreateSerializer,
    PaymentSerializer,
    PaymentStatusUpdateSerializer,
)


ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:8002")
REQUEST_TIMEOUT = float(os.getenv("SERVICE_REQUEST_TIMEOUT", "10"))


def service_request(method: str, url: str, **kwargs):
    try:
        response = requests.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
        response.raise_for_status()
        return response
    except requests.Timeout as error:
        raise RuntimeError(f"Request to {url} timed out") from error
    except requests.RequestException as error:
        if error.response is not None:
            try:
                payload = error.response.json()
                message = payload.get("detail", error.response.text)
            except Exception:
                message = error.response.text
        else:
            message = str(error)
        raise RuntimeError(message) from error


def fetch_order(order_id: str) -> dict:
    return service_request("GET", f"{ORDER_SERVICE_URL}/orders/{order_id}/").json()


def mark_order_paid(order_id: str) -> dict:
    return service_request("POST", f"{ORDER_SERVICE_URL}/orders/{order_id}/mark-paid/").json()


def build_payment_payload(payment: Payment) -> dict:
    return PaymentSerializer(payment).data


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class PaymentListView(APIView):
    def get(self, request):
        order_id = request.query_params.get("order_id")
        queryset = Payment.objects.all()
        if order_id:
            queryset = queryset.filter(order_id=order_id)
        return Response(PaymentSerializer(queryset, many=True).data)


class PaymentDetailView(APIView):
    def get(self, request, payment_id: str):
        payment = get_object_or_404(Payment, id=payment_id)
        return Response(PaymentSerializer(payment).data)


class PaymentCreateView(APIView):
    def post(self, request):
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        try:
            order = fetch_order(payload["order_id"])
        except Exception as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)

        order_total = Decimal(str(order["total_amount"]))
        amount = Decimal(str(payload["amount"]))
        if order_total != amount:
            return Response({"detail": "Payment amount does not match order total"}, status=status.HTTP_400_BAD_REQUEST)

        payment = Payment.objects.create(
            order_id=payload["order_id"],
            user_id=payload["user_id"],
            amount=amount,
            method=payload["method"],
            status=PaymentStatus.SUCCEEDED,
            transaction_ref=payload.get("transaction_ref") or f"txn_{uuid4().hex[:12]}",
            gateway_ref=f"gw_{uuid4().hex[:12]}",
        )

        try:
            mark_order_paid(payload["order_id"])
        except Exception as error:
            payment.status = PaymentStatus.FAILED
            payment.updated_at = timezone.now()
            payment.save(update_fields=["status", "updated_at"])
            return Response({"detail": f"Order update failed: {error}"}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(build_payment_payload(payment), status=status.HTTP_201_CREATED)


class PaymentRefundView(APIView):
    def post(self, request, payment_id: str):
        payment = get_object_or_404(Payment, id=payment_id)
        serializer = PaymentStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if serializer.validated_data["status"] != PaymentStatus.REFUNDED:
            return Response({"detail": "Refund endpoint only accepts refunded status"}, status=status.HTTP_400_BAD_REQUEST)

        payment.status = PaymentStatus.REFUNDED
        payment.updated_at = timezone.now()
        payment.save(update_fields=["status", "updated_at"])
        return Response(PaymentSerializer(payment).data)
