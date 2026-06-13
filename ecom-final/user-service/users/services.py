from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any

from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken as JWTRefreshToken

from .models import RefreshToken, Role, User
from .repositories import (
    create_refresh_token_record,
    create_role,
    create_user as repo_create_user,
    delete_role,
    delete_user,
    ensure_default_roles,
    get_active_token_by_hash,
    get_active_token_by_jti,
    get_role_or_404,
    get_user_by_email,
    get_user_by_id,
    list_roles,
    list_users,
    normalize_email,
    revoke_token,
    revoke_user_password_reset_tokens,
    revoke_user_refresh_tokens,
    token_hash,
    update_role,
    update_user,
    update_user_last_login,
)


def serialize_role(role: Role) -> dict[str, Any]:
    return {
        "id": str(role.id),
        "code": role.code,
        "name": role.name,
        "description": role.description,
        "permissions": role.permissions,
        "is_active": role.is_active,
        "created_at": role.created_at.isoformat(),
        "updated_at": role.updated_at.isoformat(),
    }


def serialize_user(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "full_name": user.full_name,
        "email": user.email,
        "phone_number": user.phone_number,
        "is_active": user.is_active,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
        "is_email_verified": user.is_email_verified,
        "role": serialize_role(user.role),
        "created_at": user.created_at.isoformat(),
        "updated_at": user.updated_at.isoformat(),
        "last_login": user.last_login.isoformat() if user.last_login else None,
    }


def build_request_metadata(request) -> dict[str, Any]:
    if request is None:
        return {}
    meta = request.META
    forwarded_for = meta.get("HTTP_X_FORWARDED_FOR", "")
    ip_address = forwarded_for.split(",")[0].strip() if forwarded_for else meta.get("REMOTE_ADDR", "")
    return {
        "ip_address": ip_address,
        "user_agent": meta.get("HTTP_USER_AGENT", ""),
    }


def issue_token_pair(user: User, request=None) -> dict[str, Any]:
    refresh = JWTRefreshToken.for_user(user)
    raw_refresh = str(refresh)
    expires_at = datetime.fromtimestamp(int(refresh["exp"]), tz=dt_timezone.utc)
    create_refresh_token_record(
        user=user,
        raw_token=raw_refresh,
        token_type=RefreshToken.TokenType.REFRESH,
        expires_at=expires_at,
        jti=str(refresh["jti"]),
        metadata=build_request_metadata(request),
    )
    update_user_last_login(user)
    return {
        "access": str(refresh.access_token),
        "refresh": raw_refresh,
        "token_type": "Bearer",
        "user": serialize_user(user),
    }


def authenticate_user(email: str, password: str) -> User:
    user = get_user_by_email(normalize_email(email))
    if user is None or not user.check_password(password) or not user.is_active:
        raise ValueError("Invalid credentials")
    return user


def register_user(data: dict[str, Any], request=None) -> dict[str, Any]:
    ensure_default_roles()
    payload = dict(data)
    payload["role_code"] = "customer"
    user = repo_create_user(payload)
    return issue_token_pair(user, request=request)


def login_user(email: str, password: str, request=None) -> dict[str, Any]:
    return issue_token_pair(authenticate_user(email, password), request=request)


def validate_refresh_jwt(raw_refresh_token: str):
    jwt_token = JWTRefreshToken(raw_refresh_token)
    record = get_active_token_by_jti(str(jwt_token["jti"]), token_type=RefreshToken.TokenType.REFRESH)
    if record is None or record.token_hash != token_hash(raw_refresh_token):
        raise ValueError("Invalid or revoked refresh token")
    return jwt_token, record


def refresh_user_token(raw_refresh_token: str, request=None) -> dict[str, Any]:
    _, record = validate_refresh_jwt(raw_refresh_token)
    user = record.user
    revoke_token(record)
    return issue_token_pair(user, request=request)


def logout_user(raw_refresh_token: str) -> None:
    _, record = validate_refresh_jwt(raw_refresh_token)
    revoke_token(record)


def change_password(user: User, current_password: str, new_password: str) -> None:
    if not user.check_password(current_password):
        raise ValueError("Current password is incorrect")
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_user_refresh_tokens(user)


def create_password_reset_token(email: str, request=None) -> str | None:
    user = get_user_by_email(normalize_email(email))
    if user is None or not user.is_active:
        return None
    revoke_user_password_reset_tokens(user)
    raw_token = secrets.token_urlsafe(48)
    create_refresh_token_record(
        user=user,
        raw_token=raw_token,
        token_type=RefreshToken.TokenType.PASSWORD_RESET,
        expires_at=timezone.now() + timedelta(hours=1),
        metadata=build_request_metadata(request),
    )
    return raw_token


def reset_password(reset_token: str, new_password: str) -> User:
    token = get_active_token_by_hash(reset_token, token_type=RefreshToken.TokenType.PASSWORD_RESET)
    if token is None:
        raise ValueError("Invalid or expired reset token")
    user = token.user
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_token(token)
    revoke_user_refresh_tokens(user)
    revoke_user_password_reset_tokens(user)
    return user


def get_profile(user: User) -> dict[str, Any]:
    return serialize_user(user)


def update_profile(user: User, data: dict[str, Any]) -> dict[str, Any]:
    return serialize_user(update_user(user, data))


def admin_list_users(search: str | None = None, role_code: str | None = None, is_active: bool | None = None) -> list[dict[str, Any]]:
    return [serialize_user(user) for user in list_users(search=search, role_code=role_code, is_active=is_active)]


def admin_get_user(user_id) -> dict[str, Any]:
    return serialize_user(get_user_by_id(user_id))


def admin_create_user(data: dict[str, Any]) -> dict[str, Any]:
    ensure_default_roles()
    return serialize_user(repo_create_user(data))


def admin_update_user(user_id, data: dict[str, Any]) -> dict[str, Any]:
    return serialize_user(update_user(get_user_by_id(user_id), data))


def admin_delete_user(user_id) -> None:
    delete_user(get_user_by_id(user_id))


def admin_list_roles() -> list[dict[str, Any]]:
    ensure_default_roles()
    return [serialize_role(role) for role in list_roles()]


def admin_get_role(role_id) -> dict[str, Any]:
    return serialize_role(get_role_or_404(role_id))


def admin_create_role(data: dict[str, Any]) -> dict[str, Any]:
    return serialize_role(create_role(data))


def admin_update_role(role_id, data: dict[str, Any]) -> dict[str, Any]:
    return serialize_role(update_role(get_role_or_404(role_id), data))


def admin_delete_role(role_id) -> None:
    delete_role(get_role_or_404(role_id))
