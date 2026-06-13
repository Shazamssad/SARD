from __future__ import annotations

import os
import random
from decimal import Decimal

import requests
from django.core.management.base import BaseCommand

from orders.models import Order, OrderItem


PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:8001")


def fetch_products(limit: int = 50) -> list[dict]:
    try:
        resp = requests.get(f"{PRODUCT_SERVICE_URL}/products/?limit={limit}", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        # Accept if API returns paginated dict or plain list
        if isinstance(data, dict) and "results" in data:
            return data["results"]
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return []


class Command(BaseCommand):
    help = "Seed sample orders into order-service (uses product-service for product data)"

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=5, help="Number of orders to create")
        parser.add_argument("--user-id", type=str, default="demo@example.com", help="User id/email to associate with orders")

    def handle(self, *args, **options):
        count = options.get("count", 5)
        user_id = options.get("user_id")
        products = fetch_products(limit=100)
        if not products:
            self.stdout.write(self.style.ERROR("No products found from product-service; run seed_products first or check PRODUCT_SERVICE_URL"))
            return

        created = 0
        for i in range(count):
            # choose 1-3 random products
            chosen = random.sample(products, k=min(len(products), random.randint(1, 3)))
            order = Order.objects.create(user_id=user_id)
            for p in chosen:
                pid = str(p.get("id"))
                name = p.get("name") or p.get("title") or "Product"
                price_raw = p.get("price") or 0
                try:
                    unit_price = Decimal(str(price_raw))
                except Exception:
                    unit_price = Decimal("0.00")
                qty = random.randint(1, min(3, int(p.get("stock", 1) or 1)))
                line_total = unit_price * qty
                OrderItem.objects.create(order=order, product_id=pid, product_name=name, quantity=qty, unit_price=unit_price, line_total=line_total)
            order.recalculate_total()
            created += 1
            self.stdout.write(f"Created order {order.id} with {order.items.count()} items (user={user_id})")

        self.stdout.write(self.style.SUCCESS(f"Seeding complete — {created} orders created"))
