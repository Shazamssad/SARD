from __future__ import annotations

from django.db.models.signals import post_migrate
from django.dispatch import receiver

from .models import Category, Product


@receiver(post_migrate)
def seed_products(sender, **kwargs):
    if sender.name != "products":
        return

    # Avoid seeding during early migrate phases when tables aren't created yet
    try:
        from django.db import connection
        if "products_category" not in connection.introspection.table_names():
            return
    except Exception:
        return

    categories = [
        ("11111111-1111-1111-1111-111111111111", "Electronics", "Phones, laptops, and accessories"),
        ("22222222-2222-2222-2222-222222222222", "Fashion", "Clothes and accessories"),
        ("33333333-3333-3333-3333-333333333333", "Home", "Home and kitchen goods"),
        ("44444444-4444-4444-4444-444444444444", "Beauty", "Personal care and beauty products"),
        ("55555555-5555-5555-5555-555555555555", "Sports", "Sports and outdoor gear"),
    ]
    products = [
        ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "Phone X", "Flagship smartphone", "12990000.00", 35, categories[0][0], True),
        ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb", "Laptop Air", "Lightweight productivity laptop", "21990000.00", 18, categories[0][0], True),
        ("cccccccc-cccc-cccc-cccc-cccccccccccc", "Headphone Pro", "Wireless noise-cancelling headphones", "3990000.00", 60, categories[0][0], True),
        ("dddddddd-dddd-dddd-dddd-dddddddddddd", "Sneaker 01", "Daily running sneaker", "1790000.00", 75, categories[1][0], True),
        ("eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee", "Winter Jacket", "Warm outdoor jacket", "2490000.00", 40, categories[1][0], True),
        ("ffffffff-ffff-ffff-ffff-ffffffffffff", "Coffee Set", "Ceramic cup set for home use", "490000.00", 120, categories[2][0], True),
        ("99999999-9999-9999-9999-999999999999", "Blender Max", "High-speed kitchen blender", "1590000.00", 25, categories[2][0], True),
        ("88888888-8888-8888-8888-888888888888", "Skin Cream", "Moisturizing cream", "350000.00", 140, categories[3][0], True),
        ("77777777-7777-7777-7777-777777777777", "Fitness Band", "Activity tracker with sleep monitoring", "890000.00", 55, categories[4][0], True),
        ("66666666-6666-6666-6666-666666666666", "Yoga Mat", "Non-slip yoga mat", "420000.00", 90, categories[4][0], True),
    ]

    from django.db import IntegrityError

    for category_id, name, description in categories:
        try:
            Category.objects.get_or_create(
                id=category_id,
                defaults={"name": name, "description": description},
            )
        except IntegrityError:
            # If a category with the same unique fields already exists, ignore
            continue

    for product_id, name, description, price, stock, category_id, is_active in products:
        try:
            Product.objects.get_or_create(
                id=product_id,
                defaults={
                    "name": name,
                    "description": description,
                    "price": price,
                    "stock": stock,
                    "category_id": category_id,
                    "is_active": is_active,
                },
            )
        except IntegrityError:
            # Ignore duplicate inserts if data already exists
            continue
