from __future__ import annotations

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from products.models import Category, Product


SAMPLE_CATEGORIES = [
    {"name": "Books", "slug": "books", "description": "Books and literature"},
    {"name": "Electronics", "slug": "electronics", "description": "Electronic devices"},
    {"name": "Fashion", "slug": "fashion", "description": "Clothing and accessories"},
]

SAMPLE_PRODUCTS = [
    {"name": "The Pragmatic Programmer", "category": "Books", "price": "39.99", "stock": 10},
    {"name": "Clean Code", "category": "Books", "price": "34.50", "stock": 8},
    {"name": "Noise Cancelling Headphones", "category": "Electronics", "price": "89.99", "stock": 15},
    {"name": "Smartphone X", "category": "Electronics", "price": "499.00", "stock": 5},
    {"name": "Classic White T-Shirt", "category": "Fashion", "price": "12.00", "stock": 50},
    {"name": "Running Shoes", "category": "Fashion", "price": "69.99", "stock": 20},
]


class Command(BaseCommand):
    help = "Seed sample categories and products into product-service"

    def handle(self, *args, **options):
        created_cats = 0
        for c in SAMPLE_CATEGORIES:
            cat, created = Category.objects.get_or_create(slug=c["slug"], defaults={"name": c["name"], "description": c.get("description", "")})
            if created:
                created_cats += 1
                self.stdout.write(f"Created category: {cat.name}")

        created_prods = 0
        for p in SAMPLE_PRODUCTS:
            cat = Category.objects.filter(name__iexact=p["category"]).first()
            if not cat:
                self.stdout.write(self.style.WARNING(f"Skipping product, category not found: {p['name']} ({p['category']})"))
                continue
            slug = slugify(p["name"])[:200]
            prod, created = Product.objects.get_or_create(slug=slug, defaults={
                "name": p["name"],
                "description": p.get("description", ""),
                "price": p["price"],
                "stock": p.get("stock", 0),
                "category": cat,
            })
            if created:
                created_prods += 1
                self.stdout.write(f"Created product: {prod.name} ({cat.name})")

        self.stdout.write(self.style.SUCCESS(f"Seeding complete — {created_cats} categories, {created_prods} products created"))
