from rest_framework.permissions import BasePermission

from apps.accounts.models import User


class IsAdminOrStaff(BasePermission):
    message = "Admin or staff permissions are required."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated or not user.is_active:
            return False
        return user.role in (User.Role.ADMIN, User.Role.STAFF)


class IsAdminOnly(BasePermission):
    message = "Admin permissions are required for this action."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated or not user.is_active:
            return False
        return user.role == User.Role.ADMIN
