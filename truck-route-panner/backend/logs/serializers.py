from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rest_framework import serializers

from accounts.serializers import DriverProfileSerializer
from logs.models import DailyLog, DutyEvent, LogExport


class GenerateLogsRequestSerializer(serializers.Serializer):
    timezone_name = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=False,
    )

    def validate_timezone_name(self, value):
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as error:
            raise serializers.ValidationError(
                "Enter a valid IANA timezone name."
            ) from error
        return value


class DutyEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = DutyEvent
        fields = [
            "id",
            "sequence",
            "status",
            "start_at",
            "end_at",
            "location",
            "location_is_manual",
            "remarks",
        ]
        read_only_fields = fields


class DutyEventLocationUpdateSerializer(serializers.ModelSerializer):
    location = serializers.CharField(
        max_length=255,
        allow_blank=False,
        trim_whitespace=True,
    )

    class Meta:
        model = DutyEvent
        fields = ["location"]

    def update(self, instance, validated_data):
        instance.location = validated_data["location"]
        instance.location_is_manual = True
        instance.save(update_fields=["location", "location_is_manual"])
        return instance


class LogExportSerializer(serializers.ModelSerializer):
    class Meta:
        model = LogExport
        fields = ["id", "format", "file", "generated_at"]
        read_only_fields = fields


class DailyLogSerializer(serializers.ModelSerializer):
    driver = DriverProfileSerializer(read_only=True)
    duty_events = DutyEventSerializer(many=True, read_only=True)
    exports = LogExportSerializer(many=True, read_only=True)

    class Meta:
        model = DailyLog
        fields = [
            "id",
            "trip",
            "driver",
            "log_date",
            "timezone_name",
            "day_start",
            "driver_name",
            "carrier_name",
            "carrier_address",
            "truck_number",
            "trailer_number",
            "shipping_document_numbers",
            "shipper_commodity",
            "total_miles",
            "odometer_start_miles",
            "odometer_end_miles",
            "total_drive_hours",
            "total_on_duty_hours",
            "total_off_duty_hours",
            "total_sleeper_hours",
            "cycle_hours_remaining",
            "cycle_recap",
            "remarks",
            "duty_events",
            "exports",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
