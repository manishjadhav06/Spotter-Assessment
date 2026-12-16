from rest_framework.permissions import SAFE_METHODS, BasePermission

from trips.access import can_manage_trip


class TripAccessPermission(BasePermission):
    message = "You do not have permission to change this trip."

    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or can_manage_trip(
            request.user,
            obj,
        )
