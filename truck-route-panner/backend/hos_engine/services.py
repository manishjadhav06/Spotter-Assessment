from django.db import transaction

from hos_engine.engine import (
    PRE_TRIP_INSPECTION_HOURS,
    plan_trip_hos,
)
from hos_engine.models import HosAnalysis

from datetime import datetime, timedelta, timezone as datetime_timezone
from decimal import Decimal
from zoneinfo import ZoneInfo


METERS_PER_MILE = Decimal("1609.344")
SECONDS_PER_HOUR = Decimal("3600")
FUEL_STOP_INTERVAL_MILES = Decimal("1000")


class RouteNotReadyError(ValueError):
    pass


def _fuel_stop_driving_hours(route):
    segments = route.provider_response.get("segments", [])
    if not segments:
        return []

    route_miles = Decimal(str(route.distance_miles))
    elapsed_driving_hours = Decimal("0")
    stop_times = []
    target_miles = FUEL_STOP_INTERVAL_MILES

    while target_miles < route_miles:
        remaining_meters = target_miles * METERS_PER_MILE
        elapsed_driving_hours = Decimal("0")
        for segment in segments:
            segment_meters = Decimal(str(segment["distance_meters"]))
            segment_hours = (
                Decimal(str(segment["duration_seconds"]))
                / SECONDS_PER_HOUR
            )
            if remaining_meters <= segment_meters:
                if segment_meters:
                    stop_times.append(
                        elapsed_driving_hours
                        + segment_hours * remaining_meters / segment_meters
                    )
                break
            remaining_meters -= segment_meters
            elapsed_driving_hours += segment_hours
        target_miles += FUEL_STOP_INTERVAL_MILES

    return stop_times


def _append_day_end_off_duty(plan, route):
    schedule_start_at = (
        route.schedule_start_at or route.estimated_departure_at
    )
    if schedule_start_at is None:
        return
    if schedule_start_at.tzinfo is None:
        schedule_start_at = schedule_start_at.replace(
            tzinfo=datetime_timezone.utc
        )
    schedule_start_at = schedule_start_at.astimezone(
        datetime_timezone.utc
    )

    dropoff = next(
        event
        for event in plan["schedule"]
        if event["activity"] == "dropoff"
    )
    start_hour = Decimal(str(dropoff["end_hour"]))
    dropoff_end_at = schedule_start_at + timedelta(
        seconds=int(start_hour * SECONDS_PER_HOUR)
    )
    zone = ZoneInfo(route.schedule_timezone)
    local_dropoff_end = dropoff_end_at.astimezone(zone)
    local_time = local_dropoff_end.timetz().replace(tzinfo=None)
    if (
        local_time == route.schedule_day_start
        and local_dropoff_end.microsecond == 0
    ):
        return
    log_date = local_dropoff_end.date()
    if local_time < route.schedule_day_start:
        log_date -= timedelta(days=1)
    next_boundary = datetime.combine(
        log_date + timedelta(days=1),
        route.schedule_day_start,
        tzinfo=zone,
    ).astimezone(datetime_timezone.utc)
    duration_seconds = Decimal(
        str((next_boundary - dropoff_end_at).total_seconds())
    )
    if duration_seconds <= 0:
        return

    end_hour = Decimal(
        str((next_boundary - schedule_start_at).total_seconds())
    ) / SECONDS_PER_HOUR
    duration_hours = end_hour - start_hour
    plan["schedule"].append(
        {
            "activity": "off_duty_remainder",
            "duty_status": "off_duty",
            "start_hour": round(float(start_hour), 2),
            "end_hour": round(float(end_hour), 2),
            "duration_hours": round(float(duration_hours), 2),
            "shift_number": dropoff["shift_number"],
        }
    )
    plan["total_elapsed_hours"] = end_hour


@transaction.atomic
def calculate_trip_hos(
    trip,
    *,
    route=None,
    current_shift_driving_hours=0,
    current_duty_window_hours=0,
    driving_hours_since_break=None,
    allow_34_hour_restart=True,
):
    if route is None:
        route = getattr(trip, "route", None)
    if route is None or route.calculated_at is None:
        raise RouteNotReadyError(
            "A calculated route is required before HOS analysis."
        )

    driving_segments = None
    route_segments = route.provider_response.get("segments", [])
    if route_segments:
        driving_segments = [
            Decimal(str(segment["duration_seconds"])) / Decimal("3600")
            for segment in route_segments
        ]
    initial_off_duty_hours = Decimal("0")
    if route.schedule_start_at and route.estimated_departure_at:
        pre_trip_start = (
            route.estimated_departure_at
            - timedelta(
                seconds=float(PRE_TRIP_INSPECTION_HOURS * SECONDS_PER_HOUR)
            )
        )
        initial_off_duty_hours = max(
            Decimal("0"),
            Decimal(
                str(
                    (
                        pre_trip_start - route.schedule_start_at
                    ).total_seconds()
                )
            )
            / SECONDS_PER_HOUR,
        )
    plan = plan_trip_hos(
        driving_hours=route.duration_hours,
        cycle_hours_used=trip.cycle_hours_used,
        driving_segments=driving_segments,
        current_shift_driving_hours=current_shift_driving_hours,
        current_duty_window_hours=current_duty_window_hours,
        driving_hours_since_break=driving_hours_since_break,
        allow_34_hour_restart=allow_34_hour_restart,
        initial_off_duty_hours=initial_off_duty_hours,
        pre_trip_inspection_hours=PRE_TRIP_INSPECTION_HOURS,
        fuel_stop_driving_hours=_fuel_stop_driving_hours(route),
        include_day_end_off_duty=False,
    )
    _append_day_end_off_duty(plan, route)
    analysis, _ = HosAnalysis.objects.update_or_create(
        trip=trip,
        defaults=plan,
    )
    return analysis
