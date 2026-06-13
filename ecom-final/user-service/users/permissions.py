from __future__ import annotations

from rest_framework.permissions import BasePermission, SAFE_METHODS


def _is_admin(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and (user.is_superuser or getattr(getattr(user, "role", None), "code", None) == "admin")
    )


class IsActiveUser(BasePermission):
    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_active)


class IsAdminRole(BasePermission):
    def has_permission(self, request, view) -> bool:
        return _is_admin(request.user)


class IsSelfOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj) -> bool:
        return _is_admin(request.user) or str(getattr(obj, "id", "")) == str(getattr(request.user, "id", ""))


class ReadOnlyOrAdmin(BasePermission):
    def has_permission(self, request, view) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return _is_admin(request.user)
