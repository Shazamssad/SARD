from __future__ import annotations

import uuid

from django.db import models


class CartItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.CharField(max_length=64, db_index=True)
    product_id = models.CharField(max_length=64, db_index=True)
    product_name = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user_id", "product_id"], name="unique_user_product_cart_item")
        ]

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self) -> str:
        return f"{self.user_id}:{self.product_id}"


class Cart(models.Model):
    """A lightweight Cart model keyed by `user_id`.

    Cart items are stored in `CartItem` and are associated by `user_id`.
    This model provides convenience helpers for totals and clearing the cart.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"Cart:{self.user_id}"

    @property
    def items(self):
        return CartItem.objects.filter(user_id=self.user_id)

    @property
    def item_count(self) -> int:
        return self.items.count()

    @property
    def total(self):
        from decimal import Decimal

        total = sum((item.line_total for item in self.items), Decimal("0.00"))
        return total

    def clear(self) -> None:
        CartItem.objects.filter(user_id=self.user_id).delete()
