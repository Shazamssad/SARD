from __future__ import annotations

from django.contrib import admin

from .models import CartItem


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("user_id", "product_id", "product_name", "quantity", "unit_price", "created_at")
    search_fields = ("user_id", "product_id", "product_name")
