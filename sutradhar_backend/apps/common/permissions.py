from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsEditorOrReadOnly(BasePermission):
    """Any authenticated user may read; only analyst+ roles may write."""

    message = "Your role is read-only. Analyst, city authority or admin access is required."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return getattr(user, "role", None) in {"ANALYST", "CITY_AUTHORITY", "ADMIN"}


class IsCityAuthorityOrAdmin(BasePermission):
    message = "City authority or admin access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and getattr(user, "role", None) in {"CITY_AUTHORITY", "ADMIN"}
        )


class IsAnalystOrAdmin(BasePermission):
    message = "Analyst or admin access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and getattr(user, "role", None) in {"ANALYST", "ADMIN"}
        )