from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from trips.models import Trip


class HosAnalysis(models.Model):
    trip = models.OneToOneField(
        Trip,
        on_delete=models.CASCADE,
        related_name="hos_analysis",
    )
    planned_driving_hours = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    longest_duty_window_hours = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(14)],
    )
    cycle_hours_used = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(70)],
    )
    remaining_driving_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=11,
        validators=[MinValueValidator(0), MaxValueValidator(11)],
    )
    remaining_cycle_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(70)],
    )
    total_elapsed_hours = models.DecimalField(
        max_digits=9,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    required_break_count = models.PositiveSmallIntegerField(default=0)
    required_overnight_rest_count = models.PositiveSmallIntegerField(default=0)
    cycle_restart_count = models.PositiveSmallIntegerField(default=0)
    schedule = models.JSONField(default=list, blank=True)
    is_compliant = models.BooleanField(default=False)
    violations = models.JSONField(default=list, blank=True)
    analyzed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-analyzed_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(cycle_hours_used__gte=0)
                    & Q(cycle_hours_used__lte=70)
                ),
                name="hos_cycle_hours_used_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(remaining_cycle_hours__gte=0)
                    & Q(remaining_cycle_hours__lte=70)
                ),
                name="hos_cycle_hours_remaining_in_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(remaining_driving_hours__gte=0)
                    & Q(remaining_driving_hours__lte=11)
                ),
                name="hos_driving_hours_remaining_in_range",
            ),
            models.CheckConstraint(
                condition=Q(longest_duty_window_hours__lte=14),
                name="hos_duty_window_at_most_14_hours",
            ),
        ]

    def __str__(self):
        return f"HOS analysis for trip {self.trip_id}"
