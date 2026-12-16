from rest_framework import serializers

from route_engine.models import Route


class LocationSearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(
        min_length=2,
        max_length=200,
        trim_whitespace=True,
    )


class RouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Route
        fields = [
            "id",
            "provider",
            "geometry",
            "schedule_start_at",
            "schedule_timezone",
            "schedule_day_start",
            "distance_miles",
            "duration_hours",
            "estimated_departure_at",
            "estimated_arrival_at",
            "provider_response",
            "calculated_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
