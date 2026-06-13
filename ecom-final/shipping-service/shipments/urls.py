from __future__ import annotations

from django.urls import path

from .views import (
    HealthView,
    ShipmentCreateView,
    ShipmentDetailView,
    ShipmentListView,
    ShipmentStatusUpdateView,
)


urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("shipments/", ShipmentListView.as_view(), name="shipment-list"),
    path("shipments/create/", ShipmentCreateView.as_view(), name="shipment-create"),
    path("shipments/<uuid:shipment_id>/", ShipmentDetailView.as_view(), name="shipment-detail"),
    path("shipments/<uuid:shipment_id>/status/", ShipmentStatusUpdateView.as_view(), name="shipment-status"),
]
