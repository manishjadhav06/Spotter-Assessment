from rest_framework import serializers

from accounts.models import DriverProfile
from accounts.serializers import DriverProfileSerializer
from hos_engine.serializers import HosAnalysisSerializer
from route_engine.serializers import RouteSerializer
from trips.models import Stop, Trip


class StopSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stop
        fields = [
            "id",
            "stop_type",
            "sequence",
            "name",
            "address",
            "latitude",
            "longitude",
            "miles_from_start",
            "arrival_at",
            "departure_at",
            "duration_minutes",
            "created_at",
        ]
        read_only_fields = fields


class TripWriteSerializer(serializers.ModelSerializer):
    trip_id = serializers.UUIDField(source="id", read_only=True)
    status = serializers.ChoiceField(
        choices=(
            Trip.Status.PLANNED,
            Trip.Status.IN_PROGRESS,
            Trip.Status.COMPLETED,
        ),
        required=False,
    )
    driver = serializers.PrimaryKeyRelatedField(
        queryset=DriverProfile.objects.select_related("user").all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Trip
        fields = [
            "trip_id",
            "current_location",
            "pickup_location",
            "dropoff_location",
            "shipping_document_numbers",
            "shipper_commodity",
            "cycle_hours_used",
            "status",
            "driver",
        ]


class TripReadSerializer(serializers.ModelSerializer):
    driver = DriverProfileSerializer(read_only=True)
    stops = StopSerializer(many=True, read_only=True)
    route = RouteSerializer(read_only=True)
    hos_analysis = HosAnalysisSerializer(read_only=True)

    class Meta:
        model = Trip
        fields = [
            "id",
            "created_by",
            "driver",
            "current_location",
            "pickup_location",
            "dropoff_location",
            "shipping_document_numbers",
            "shipper_commodity",
            "cycle_hours_used",
            "status",
            "route",
            "hos_analysis",
            "stops",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
