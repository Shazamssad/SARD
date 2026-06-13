from django.apps import AppConfig


class UsersConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "users"

    def ready(self):
        try:
            from django.db import connection
            if "users_role" in connection.introspection.table_names():
                from .repositories import ensure_default_roles
                ensure_default_roles()
        except Exception:
            # DB not ready or migrations not applied yet — skip role creation now
            return
