from __future__ import annotations

from django.contrib import admin

from .models import Shipment


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ("id", "order_id", "carrier", "status", "tracking_number", "created_at")
    search_fields = ("id", "order_id", "tracking_number", "recipient_name")
    list_filter = ("status", "carrier")
