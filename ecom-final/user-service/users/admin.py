from django.contrib import admin
from users.models import User, Role, RefreshToken


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "is_active", "created_at"]
    list_filter = ["is_active", "created_at"]
    search_fields = ["code", "name"]


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["email", "full_name", "role", "is_active", "created_at"]
    list_filter = ["is_active", "is_staff", "created_at", "role"]
    search_fields = ["email", "full_name", "phone_number"]
    readonly_fields = ["id", "created_at", "updated_at"]


@admin.register(RefreshToken)
class RefreshTokenAdmin(admin.ModelAdmin):
    list_display = ["user", "token_type", "expires_at", "is_active_record"]
    list_filter = ["token_type", "created_at"]
    search_fields = ["user__email"]
    readonly_fields = ["id", "created_at"]
