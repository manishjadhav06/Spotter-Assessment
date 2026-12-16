from datetime import time

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts.models import DriverProfile
from trips.models import Trip


class DailyLog(models.Model):
    trip = models.ForeignKey(
        Trip,
        on_delete=models.CASCADE,
        related_name="daily_logs",
    )
    driver = models.ForeignKey(
        DriverProfile,
        on_delete=models.PROTECT,
        related_name="daily_logs",
        null=True,
        blank=True,
    )
    log_date = models.DateField()
    timezone_name = models.CharField(max_length=64, default="UTC")
    day_start = models.TimeField(default=time(5, 30))
    driver_name = models.CharField(max_length=150, blank=True)
    carrier_name = models.CharField(max_length=150, blank=True)
    carrier_address = models.CharField(max_length=255, blank=True)
    truck_number = models.CharField(max_length=50, blank=True)
    trailer_number = models.CharField(max_length=50, blank=True)
    shipping_document_numbers = models.CharField(max_length=255, blank=True)
    shipper_commodity = models.CharField(max_length=255, blank=True)
    total_miles = models.DecimalField(
        max_digits=9,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    odometer_start_miles = models.DecimalField(
        max_digits=10,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    odometer_end_miles = models.DecimalField(
        max_digits=10,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    total_drive_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(25)],
    )
    total_on_duty_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(25)],
    )
    total_off_duty_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(25)],
    )
    total_sleeper_hours = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(25)],
    )
    cycle_hours_remaining = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(70)],
    )
    cycle_recap = models.JSONField(default=dict, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["log_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["trip", "log_date"],
                name="unique_daily_log_date_per_trip",
            ),
        ]

    def __str__(self):
        return f"Daily log for trip {self.trip_id} on {self.log_date}"


class DutyEvent(models.Model):
    class Status(models.TextChoices):
        OFF_DUTY = "off_duty", "Off duty"
        SLEEPER = "sleeper", "Sleeper berth"
        DRIVING = "driving", "Driving"
        ON_DUTY = "on_duty", "On duty, not driving"

    daily_log = models.ForeignKey(
        DailyLog,
        on_delete=models.CASCADE,
        related_name="duty_events",
    )
    sequence = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    location = models.CharField(max_length=255, blank=True)
    location_is_manual = models.BooleanField(default=False)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["daily_log", "sequence"],
                name="unique_duty_event_sequence_per_log",
            ),
            models.CheckConstraint(
                condition=models.Q(end_at__gt=models.F("start_at")),
                name="duty_event_end_after_start",
            ),
        ]

    def __str__(self):
        return f"{self.get_status_display()} event for log {self.daily_log_id}"


class LogExport(models.Model):
    class Format(models.TextChoices):
        PDF = "pdf", "PDF"
        PNG = "png", "PNG"

    daily_log = models.ForeignKey(
        DailyLog,
        on_delete=models.CASCADE,
        related_name="exports",
    )
    format = models.CharField(max_length=10, choices=Format.choices)
    file = models.FileField(upload_to="eld-exports/%Y/%m/%d/", blank=True)
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="log_exports",
        null=True,
        blank=True,
    )
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self):
        return f"{self.get_format_display()} export for log {self.daily_log_id}"
