from rest_framework.permissions import BasePermission

from accounts.models import User


class IsAdminRole(BasePermission):
    message = "Administrator access is required."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class IsDispatcherOrAdmin(BasePermission):
    message = "Dispatcher or administrator access is required."

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role
            in (User.Role.DISPATCHER, User.Role.ADMIN)
        )
