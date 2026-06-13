from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from .repositories import ensure_default_roles
from .services import create_password_reset_token


User = get_user_model()


class UserServiceTests(TestCase):
    def setUp(self):
        ensure_default_roles()
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            email="admin@example.com",
            password="AdminPass123!",
            full_name="Admin User",
            phone_number="0900000001",
        )

    def register_payload(self, **overrides):
        payload = {
            "full_name": "Customer One",
            "email": "customer@example.com",
            "phone_number": "0900000002",
            "password": "CustomerPass123!",
            "password_confirmation": "CustomerPass123!",
        }
        payload.update(overrides)
        return payload

    def auth_user(self):
        return User.objects.create_user(
            email="user@example.com",
            password="UserPass123!",
            full_name="Normal User",
            phone_number="0900000003",
            role_code="customer",
        )

    def login(self, email="customer@example.com", password="CustomerPass123!"):
        return self.client.post(reverse("login"), {"email": email, "password": password}, format="json")

    def test_register_login_refresh_and_logout(self):
        register_response = self.client.post(reverse("register"), self.register_payload(), format="json")
        self.assertEqual(register_response.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", register_response.data)
        self.assertIn("refresh", register_response.data)

        login_response = self.login()
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)

        refresh_response = self.client.post(
            reverse("refresh"),
            {"refresh": login_response.data["refresh"]},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)

        logout_response = self.client.post(
            reverse("logout"),
            {"refresh": refresh_response.data["refresh"]},
            format="json",
        )
        self.assertEqual(logout_response.status_code, status.HTTP_200_OK)

    def test_change_password_and_profile(self):
        user = self.auth_user()
        login_response = self.login(email=user.email, password="UserPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['access']}")

        change_response = self.client.post(
            reverse("change-password"),
            {
                "current_password": "UserPass123!",
                "new_password": "UserPass456!",
                "new_password_confirmation": "UserPass456!",
            },
            format="json",
        )
        self.assertEqual(change_response.status_code, status.HTTP_200_OK)

        me_response = self.client.get(reverse("me"))
        self.assertEqual(me_response.status_code, status.HTTP_200_OK)
        self.assertEqual(me_response.data["email"], user.email)

    def test_forgot_and_reset_password(self):
        user = self.auth_user()
        self.client.post(reverse("forgot-password"), {"email": user.email}, format="json")
        token = create_password_reset_token(user.email)
        self.assertIsNotNone(token)

        reset_response = self.client.post(
            reverse("reset-password"),
            {
                "token": token,
                "new_password": "ResetPass123!",
                "new_password_confirmation": "ResetPass123!",
            },
            format="json",
        )
        self.assertEqual(reset_response.status_code, status.HTTP_200_OK)

    def test_admin_user_management(self):
        login_response = self.login(email=self.admin.email, password="AdminPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['access']}")

        list_response = self.client.get(reverse("admin-user-list"))
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)

        create_response = self.client.post(
            reverse("admin-user-list"),
            {
                "full_name": "Managed User",
                "email": "managed@example.com",
                "phone_number": "0900000004",
                "role_code": "customer",
                "password": "ManagedPass123!",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)

        created_id = create_response.data["id"]
        detail_response = self.client.patch(
            reverse("admin-user-detail", kwargs={"pk": created_id}),
            {"full_name": "Managed User Updated", "is_active": False},
            format="json",
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

        delete_response = self.client.delete(reverse("admin-user-detail", kwargs={"pk": created_id}))
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)

    def test_admin_role_management(self):
        login_response = self.login(email=self.admin.email, password="AdminPass123!")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['access']}")

        create_response = self.client.post(
            reverse("admin-role-list"),
            {
                "code": "support",
                "name": "Support",
                "description": "Support team",
                "permissions": ["users:read"],
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)

        role_id = create_response.data["id"]
        detail_response = self.client.patch(
            reverse("admin-role-detail", kwargs={"pk": role_id}),
            {"name": "Support Team"},
            format="json",
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
