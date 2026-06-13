from __future__ import annotations

from rest_framework import serializers

from .models import Payment, PaymentMethod, PaymentStatus


class PaymentCreateSerializer(serializers.Serializer):
    order_id = serializers.CharField()
    user_id = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    transaction_ref = serializers.CharField(required=False, allow_blank=True)


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "order_id",
            "user_id",
            "amount",
            "method",
            "status",
            "transaction_ref",
            "gateway_ref",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PaymentStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=PaymentStatus.choices)
