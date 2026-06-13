from __future__ import annotations

from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "order_id", "user_id", "amount", "method", "status", "created_at")
    search_fields = ("id", "order_id", "user_id", "transaction_ref")
    list_filter = ("status", "method")
