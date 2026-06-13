from __future__ import annotations

from django.urls import path

from .views import (
    HealthView,
    PaymentCreateView,
    PaymentDetailView,
    PaymentListView,
    PaymentRefundView,
)


urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("payments/", PaymentListView.as_view(), name="payment-list"),
    path("payments/create/", PaymentCreateView.as_view(), name="payment-create"),
    path("payments/<uuid:payment_id>/", PaymentDetailView.as_view(), name="payment-detail"),
    path("payments/<uuid:payment_id>/refund/", PaymentRefundView.as_view(), name="payment-refund"),
]
