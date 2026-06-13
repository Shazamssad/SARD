from __future__ import annotations

from django.core.management.base import BaseCommand

from users.repositories import ensure_default_roles, get_user_by_email, create_user


SAMPLE_USERS = [
    {"email": "admin@example.com", "full_name": "Admin User", "phone_number": "+10000000001", "password": "adminpass", "role_code": "admin"},
    {"email": "staff@example.com", "full_name": "Staff User", "phone_number": "+10000000002", "password": "staffpass", "role_code": "staff"},
    {"email": "alice@example.com", "full_name": "Alice Customer", "phone_number": "+10000000003", "password": "alicepass", "role_code": "customer"},
    {"email": "bob@example.com", "full_name": "Bob Customer", "phone_number": "+10000000004", "password": "bobpass", "role_code": "customer"},
]


class Command(BaseCommand):
    help = "Seed sample users into the user-service database"

    def handle(self, *args, **options):
        ensure_default_roles()
        created = 0
        for u in SAMPLE_USERS:
            exists = get_user_by_email(u["email"])
            if exists:
                self.stdout.write(f"User already exists: {u['email']}")
                continue
            create_user({
                "email": u["email"],
                "full_name": u["full_name"],
                "phone_number": u["phone_number"],
                "password": u["password"],
                "role_code": u["role_code"],
            })
            created += 1
            self.stdout.write(f"Created user: {u['email']}")

        self.stdout.write(self.style.SUCCESS(f"Seeding complete — {created} users created"))
