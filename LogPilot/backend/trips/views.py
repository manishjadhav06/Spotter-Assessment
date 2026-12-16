from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from trips.access import accessible_trips
from trips.models import Trip
from trips.permissions import TripAccessPermission
from trips.serializers import TripReadSerializer, TripWriteSerializer


class TripListCreateView(generics.ListCreateAPIView):
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return accessible_trips(self.request.user)

    def get_serializer_class(self):
        if self.request.method == "POST":
            return TripWriteSerializer
        return TripReadSerializer

    def perform_create(self, serializer):
        user = self.request.user
        driver = serializer.validated_data.get("driver")
        if user.role in (User.Role.DRIVER, User.Role.ADMIN):
            if driver is not None and driver.user_id != user.id:
                raise ValidationError(
                    {
                        "driver": (
                            "Drivers and administrators may only assign "
                            "trips to themselves."
                        )
                    }
                )
            driver = getattr(user, "driver_profile", None)
        serializer.save(created_by=user, driver=driver)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(
            {"trip_id": str(serializer.instance.pk)},
            status=status.HTTP_201_CREATED,
        )


class TripDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = (IsAuthenticated, TripAccessPermission)
    lookup_field = "pk"
    lookup_url_kwarg = "trip_id"

    def get_queryset(self):
        return accessible_trips(self.request.user)

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return TripWriteSerializer
        return TripReadSerializer

    def perform_update(self, serializer):
        user = self.request.user
        driver = serializer.validated_data.get(
            "driver",
            serializer.instance.driver,
        )
        if (
            user.role == User.Role.DRIVER
            and driver is None
        ):
            raise ValidationError(
                {"driver": "A driver-owned trip must stay assigned to you."}
            )
        if (
            user.role in (User.Role.DRIVER, User.Role.ADMIN)
            and driver is not None
            and driver.user_id != user.id
        ):
            raise ValidationError(
                {
                    "driver": (
                        "Drivers and administrators may only assign "
                        "trips to themselves."
                    )
                }
            )
        serializer.save()
