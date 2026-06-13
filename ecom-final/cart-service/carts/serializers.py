from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from .models import CartItem


class CartItemCreateSerializer(serializers.Serializer):
    product_id = serializers.CharField()
    quantity = serializers.IntegerField(min_value=1)


class CartItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class CartItemSerializer(serializers.ModelSerializer):
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = [
            "id",
            "user_id",
            "product_id",
            "product_name",
            "quantity",
            "unit_price",
            "line_total",
            "created_at",
            "updated_at",
        ]

    def get_line_total(self, obj) -> Decimal:
        return obj.line_total


class CartSummarySerializer(serializers.Serializer):
    user_id = serializers.CharField()
    items = CartItemSerializer(many=True)
    item_count = serializers.IntegerField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
