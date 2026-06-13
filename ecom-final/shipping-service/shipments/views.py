from __future__ import annotations

import os
from uuid import uuid4

import requests
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Shipment, ShipmentStatus
from .serializers import ShipmentCreateSerializer, ShipmentSerializer, ShipmentStatusUpdateSerializer


ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://localhost:8003")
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


def mark_order_shipped(order_id: str) -> dict:
    return service_request("POST", f"{ORDER_SERVICE_URL}/orders/{order_id}/mark-shipped/").json()


def build_shipment_data(shipment: Shipment) -> dict:
    return ShipmentSerializer(shipment).data


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class ShipmentListView(APIView):
    def get(self, request):
        order_id = request.query_params.get("order_id")
        queryset = Shipment.objects.all()
        if order_id:
            queryset = queryset.filter(order_id=order_id)
        return Response(ShipmentSerializer(queryset, many=True).data)


class ShipmentDetailView(APIView):
    def get(self, request, shipment_id: str):
        shipment = get_object_or_404(Shipment, id=shipment_id)
        return Response(ShipmentSerializer(shipment).data)


class ShipmentCreateView(APIView):
    def post(self, request):
        serializer = ShipmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        try:
            order = fetch_order(payload["order_id"])
        except Exception as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)

        if order.get("status") not in {"paid", "confirmed"}:
            return Response({"detail": "Order is not ready for shipping"}, status=status.HTTP_400_BAD_REQUEST)

        shipment = Shipment.objects.create(
            order_id=payload["order_id"],
            recipient_name=payload.get("recipient_name", ""),
            destination_address=payload.get("destination_address", ""),
            carrier=payload.get("carrier", ""),
            tracking_number=f"TRK-{uuid4().hex[:12].upper()}",
            status=ShipmentStatus.PREPARING,
            note=payload.get("note") or "",
        )
        return Response(build_shipment_data(shipment), status=status.HTTP_201_CREATED)


class ShipmentStatusUpdateView(APIView):
    def patch(self, request, shipment_id: str):
        shipment = get_object_or_404(Shipment, id=shipment_id)
        serializer = ShipmentStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        shipment.status = serializer.validated_data["status"]
        shipment.updated_at = timezone.now()
        shipment.save(update_fields=["status", "updated_at"])

        if shipment.status == ShipmentStatus.SHIPPED:
            try:
                mark_order_shipped(shipment.order_id)
            except Exception as error:
                return Response({"detail": f"Order update failed: {error}"}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(ShipmentSerializer(shipment).data)
