from __future__ import annotations

import uuid
from decimal import Decimal

from django.db import models, transaction


class OrderStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    CONFIRMED = "confirmed", "Confirmed"
    CANCELLED = "cancelled", "Cancelled"
    COMPLETED = "completed", "Completed"


class Order(models.Model):
    """An order placed by a user. Totals are computed from related OrderItem rows."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.CharField(max_length=64, db_index=True)
    shipping_address = models.CharField(max_length=500, blank=True)
    contact_name = models.CharField(max_length=255, blank=True)
    contact_phone = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=20, choices=OrderStatus.choices, default=OrderStatus.PENDING)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Order {self.id} ({self.status})"

    def recalculate_total(self) -> Decimal:
        """Recalculate total_amount from related items and persist the change."""
        items = self.items.all()
        total = sum((item.line_total for item in items), Decimal("0.00"))
        # Avoid unnecessary writes
        if self.total_amount != total:
            self.total_amount = total
            self.save(update_fields=["total_amount", "updated_at"])
        return total

    def mark_confirmed(self) -> None:
        if self.status != OrderStatus.PENDING:
            return
        self.status = OrderStatus.CONFIRMED
        self.save(update_fields=["status", "updated_at"])

    def mark_cancelled(self) -> None:
        if self.status in {OrderStatus.CANCELLED, OrderStatus.COMPLETED}:
            return
        self.status = OrderStatus.CANCELLED
        self.save(update_fields=["status", "updated_at"])

    def mark_completed(self) -> None:
        if self.status != OrderStatus.CONFIRMED:
            return
        self.status = OrderStatus.COMPLETED
        self.save(update_fields=["status", "updated_at"])


class OrderItem(models.Model):
    """An item within an order. `line_total` is kept in sync on save."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product_id = models.CharField(max_length=64, db_index=True)
    product_name = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        ordering = ["-id"]

    def __str__(self) -> str:
        return f"{self.order_id}:{self.product_id}"

    def save(self, *args, **kwargs):
        # Ensure line_total is correct
        self.line_total = (self.unit_price or Decimal("0.00")) * (self.quantity or 0)
        super().save(*args, **kwargs)
        # Recalculate parent order total in a transaction-safe way
        try:
            transaction.on_commit(lambda: self.order.recalculate_total())
        except Exception:
            # Fallback: recalc synchronously if on_commit not available
            try:
                self.order.recalculate_total()
            except Exception:
                pass
