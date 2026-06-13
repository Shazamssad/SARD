from __future__ import annotations

import hashlib
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import RefreshToken, Role, User


DEFAULT_ROLES = [
    {"code": "admin", "name": "Administrator", "description": "Full system access", "permissions": ["*"]},
    {"code": "staff", "name": "Staff", "description": "Operational access", "permissions": ["users:read", "users:update"]},
    {"code": "customer", "name": "Customer", "description": "Standard customer access", "permissions": ["profile:read", "profile:update"]},
]


def normalize_email(email: str) -> str:
    return email.strip().lower()


@transaction.atomic
def ensure_default_roles() -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for role_data in DEFAULT_ROLES:
        role, _ = Role.objects.get_or_create(
            code=role_data["code"],
            defaults={
                "name": role_data["name"],
                "description": role_data["description"],
                "permissions": role_data["permissions"],
            },
        )
        roles[role.code] = role
    return roles


def get_role_by_code(code: str) -> Role | None:
    return Role.objects.filter(code=code).first()


def get_role_or_404(role_id) -> Role:
    return Role.objects.get(id=role_id)


def list_roles() -> list[Role]:
    return list(Role.objects.all().order_by("code"))


@transaction.atomic
def create_role(data: dict[str, Any]) -> Role:
    return Role.objects.create(**data)


@transaction.atomic
def update_role(role: Role, data: dict[str, Any]) -> Role:
    for field, value in data.items():
        setattr(role, field, value)
    role.save()
    return role


def delete_role(role: Role) -> None:
    role.delete()


def get_user_by_id(user_id) -> User:
    return User.objects.select_related("role").get(id=user_id)


def get_user_by_email(email: str) -> User | None:
    return User.objects.select_related("role").filter(email=normalize_email(email)).first()


def list_users(search: str | None = None, role_code: str | None = None, is_active: bool | None = None) -> list[User]:
    queryset = User.objects.select_related("role").all().order_by("-created_at")
    if search:
        queryset = queryset.filter(
            Q(full_name__icontains=search) | Q(email__icontains=search) | Q(phone_number__icontains=search)
        )
    if role_code:
        queryset = queryset.filter(role__code=role_code)
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    return list(queryset)


@transaction.atomic
def create_user(data: dict[str, Any]) -> User:
    role_code = data.pop("role_code", "customer")
    ensure_default_roles()
    return User.objects.create_user(role_code=role_code, **data)


@transaction.atomic
def update_user(user: User, data: dict[str, Any]) -> User:
    role_code = data.pop("role_code", None)
    if role_code:
        role = get_role_by_code(role_code)
        if role is None:
            role = ensure_default_roles().get(role_code)
        if role is None:
            role = Role.objects.create(
                code=role_code,
                name=role_code.replace("_", " ").title(),
                description=f"{role_code.title()} role",
                permissions=[],
            )
        user.role = role

    password = data.pop("password", None)
    for field, value in data.items():
        setattr(user, field, value)
    if password:
        user.set_password(password)
    user.save()
    return user


def delete_user(user: User) -> None:
    user.delete()


def token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@transaction.atomic
def create_refresh_token_record(
    *,
    user: User,
    raw_token: str,
    token_type: str,
    expires_at,
    jti: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> RefreshToken:
    return RefreshToken.objects.create(
        user=user,
        token_type=token_type,
        jti=jti,
        token_hash=token_hash(raw_token),
        expires_at=expires_at,
        metadata=metadata or {},
    )


def get_active_token_by_hash(raw_token: str, token_type: str | None = None) -> RefreshToken | None:
    queryset = RefreshToken.objects.select_related("user", "user__role").filter(token_hash=token_hash(raw_token))
    if token_type:
        queryset = queryset.filter(token_type=token_type)
    token = queryset.first()
    if token and token.is_active_record:
        return token
    return None


def get_active_token_by_jti(jti: str, token_type: str | None = None) -> RefreshToken | None:
    queryset = RefreshToken.objects.select_related("user", "user__role").filter(jti=jti)
    if token_type:
        queryset = queryset.filter(token_type=token_type)
    token = queryset.first()
    if token and token.is_active_record:
        return token
    return None


@transaction.atomic
def revoke_token(token: RefreshToken) -> RefreshToken:
    token.revoked_at = timezone.now()
    token.save(update_fields=["revoked_at"])
    return token


def revoke_user_refresh_tokens(user: User) -> int:
    return RefreshToken.objects.filter(
        user=user,
        token_type=RefreshToken.TokenType.REFRESH,
        revoked_at__isnull=True,
    ).update(revoked_at=timezone.now())


def revoke_user_password_reset_tokens(user: User) -> int:
    return RefreshToken.objects.filter(
        user=user,
        token_type=RefreshToken.TokenType.PASSWORD_RESET,
        revoked_at__isnull=True,
    ).update(revoked_at=timezone.now())


def update_user_last_login(user: User) -> None:
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
