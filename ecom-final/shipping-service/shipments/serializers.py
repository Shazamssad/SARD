from __future__ import annotations

from rest_framework import serializers

from .models import Shipment, ShipmentStatus


class ShipmentCreateSerializer(serializers.Serializer):
    order_id = serializers.CharField()
    recipient_name = serializers.CharField()
    destination_address = serializers.CharField()
    carrier = serializers.CharField()
    note = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class ShipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shipment
        fields = [
            "id",
            "order_id",
            "recipient_name",
            "destination_address",
            "carrier",
            "tracking_number",
            "status",
            "note",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ShipmentStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ShipmentStatus.choices)
