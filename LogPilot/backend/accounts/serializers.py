from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from accounts.models import DriverProfile, User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "name", "role", "is_active", "date_joined"]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        validators=[validate_password],
    )

    class Meta:
        model = User
        fields = ["id", "name", "email", "password"]
        read_only_fields = ["id"]

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class DriverProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    def validate_home_terminal_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as error:
            raise serializers.ValidationError(
                "Enter a valid IANA home-terminal timezone."
            ) from error
        return value

    def update(self, instance, validated_data):
        if "current_cycle_hours" in validated_data:
            validated_data["cycle_updated_at"] = timezone.now()
        return super().update(instance, validated_data)

    class Meta:
        model = DriverProfile
        fields = [
            "id",
            "user",
            "truck_number",
            "trailer_number",
            "carrier_name",
            "carrier_address",
            "home_terminal_timezone",
            "hos_day_start",
            "current_cycle_hours",
            "cycle_updated_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "user",
            "cycle_updated_at",
            "created_at",
            "updated_at",
        ]
