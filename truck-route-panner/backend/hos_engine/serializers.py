from rest_framework import serializers

from hos_engine.models import HosAnalysis


class HosAnalysisRequestSerializer(serializers.Serializer):
    current_shift_driving_hours = serializers.DecimalField(
        max_digits=4,
        decimal_places=2,
        min_value=0,
        max_value=11,
        required=False,
        default=0,
    )
    current_duty_window_hours = serializers.DecimalField(
        max_digits=4,
        decimal_places=2,
        min_value=0,
        max_value=14,
        required=False,
        default=0,
    )
    driving_hours_since_break = serializers.DecimalField(
        max_digits=4,
        decimal_places=2,
        min_value=0,
        max_value=8,
        required=False,
        allow_null=True,
        default=None,
    )
    allow_34_hour_restart = serializers.BooleanField(
        required=False,
        default=True,
    )


class HosAnalysisSerializer(serializers.ModelSerializer):
    remaining_hours = serializers.DecimalField(
        source="remaining_driving_hours",
        max_digits=4,
        decimal_places=2,
        read_only=True,
    )
    cycle_remaining = serializers.DecimalField(
        source="remaining_cycle_hours",
        max_digits=4,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = HosAnalysis
        fields = [
            "id",
            "planned_driving_hours",
            "longest_duty_window_hours",
            "cycle_hours_used",
            "remaining_driving_hours",
            "remaining_cycle_hours",
            "remaining_hours",
            "cycle_remaining",
            "total_elapsed_hours",
            "required_break_count",
            "required_overnight_rest_count",
            "cycle_restart_count",
            "schedule",
            "is_compliant",
            "violations",
            "analyzed_at",
        ]
        read_only_fields = fields
