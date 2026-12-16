from django.db.models import Q

from accounts.models import User
from trips.models import Trip


def accessible_trips(user):
    queryset = Trip.objects.select_related(
        "created_by",
        "driver__user",
        "route",
        "hos_analysis",
    ).prefetch_related("stops")
    if user.role == User.Role.DRIVER:
        return queryset.filter(
            Q(driver__user=user)
            | Q(created_by=user, driver__isnull=True)
        ).distinct()
    if user.role == User.Role.ADMIN:
        return queryset.filter(
            Q(driver__user=user)
            | Q(created_by=user, driver__isnull=True)
        ).distinct()
    if user.role == User.Role.DISPATCHER:
        return queryset.filter(
            Q(created_by=user) | Q(driver__user=user)
        ).distinct()
    return queryset.none()


def can_manage_trip(user, trip):
    if user.role == User.Role.ADMIN:
        return (
            trip.driver_id is not None
            and trip.driver.user_id == user.id
        ) or (
            trip.driver_id is None
            and trip.created_by_id == user.id
        )
    return (
        user.role in (User.Role.DRIVER, User.Role.DISPATCHER)
        and trip.created_by_id == user.id
    )
