from __future__ import annotations

from django.urls import path

from .views import (
    CheckoutView,
    HealthView,
    OrderCancelView,
    OrderDetailView,
    OrderListView,
    OrderMarkPaidView,
    OrderMarkShippedView,
)


urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("orders/checkout/", CheckoutView.as_view(), name="checkout"),
    path("orders/", OrderListView.as_view(), name="order-list"),
    path("orders/<uuid:order_id>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<uuid:order_id>/mark-paid/", OrderMarkPaidView.as_view(), name="order-mark-paid"),
    path("orders/<uuid:order_id>/mark-shipped/", OrderMarkShippedView.as_view(), name="order-mark-shipped"),
    path("orders/<uuid:order_id>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
]
