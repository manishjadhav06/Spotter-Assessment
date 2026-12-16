from datetime import datetime, timedelta, timezone as datetime_timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.db import transaction

from hos_engine.models import HosAnalysis
from logs.models import DailyLog, DutyEvent
from route_engine.models import Route
from trips.models import Stop


SECONDS_PER_HOUR = Decimal("3600")
METERS_PER_MILE = Decimal("1609.344")
HOUR_QUANTUM = Decimal("0.01")
MILE_QUANTUM = Decimal("0.01")
MAX_LOG_DAYS = 366
CYCLE_MAX_HOURS = Decimal("70")

HOS_STATUS_MAP = {
    "off_duty": DutyEvent.Status.OFF_DUTY,
    "sleeper": DutyEvent.Status.SLEEPER,
    "driving": DutyEvent.Status.DRIVING,
    "on_duty": DutyEvent.Status.ON_DUTY,
}


class LogGenerationError(ValueError):
    pass


class LogsNotReadyError(LogGenerationError):
    pass


def _decimal(value, field_name):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise LogGenerationError(
            f"The HOS schedule contains an invalid {field_name}."
        ) from error
    if not result.is_finite():
        raise LogGenerationError(
            f"The HOS schedule contains an invalid {field_name}."
        )
    return result


def _quantized_hours(seconds):
    return (
        (Decimal(str(seconds)) / SECONDS_PER_HOUR).quantize(
            HOUR_QUANTUM,
            rounding=ROUND_HALF_UP,
        )
    )


def _offset_datetime(start, hours):
    seconds = (hours * SECONDS_PER_HOUR).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP,
    )
    return start + timedelta(seconds=int(seconds))


def _schedule_for_trip(trip, route, analysis, requested_timezone_name=None):
    if route is None or route.calculated_at is None:
        raise LogsNotReadyError(
            "Calculate a route before generating ELD logs."
        )
    if analysis is None:
        raise LogsNotReadyError(
            "Generate an HOS analysis before generating ELD logs."
        )
    if not analysis.is_compliant:
        raise LogGenerationError(
            "ELD logs cannot be generated for a non-compliant HOS plan."
        )
    if not route.estimated_departure_at:
        raise LogsNotReadyError(
            "The calculated route has no estimated departure time."
        )

    timezone_name = route.schedule_timezone or settings.TIME_ZONE
    if (
        requested_timezone_name
        and requested_timezone_name != timezone_name
    ):
        raise LogGenerationError(
            "ELD logs must use the route's saved home-terminal timezone."
        )
    try:
        zone = ZoneInfo(timezone_name)
    except (ValueError, TypeError, ZoneInfoNotFoundError) as error:
        raise LogGenerationError(
            "Enter a valid IANA timezone name."
        ) from error

    schedule = analysis.schedule
    if not isinstance(schedule, list) or not schedule:
        raise LogGenerationError(
            "The HOS analysis does not contain a duty schedule."
        )

    schedule_start_at = (
        route.schedule_start_at or route.estimated_departure_at
    )
    if schedule_start_at.tzinfo is None:
        schedule_start_at = schedule_start_at.replace(
            tzinfo=datetime_timezone.utc
        )
    schedule_start_at = schedule_start_at.astimezone(
        datetime_timezone.utc
    )
    day_start = route.schedule_day_start

    normalized = []
    previous_end_hour = Decimal("0")
    for event in schedule:
        if not isinstance(event, dict):
            raise LogGenerationError(
                "The HOS schedule contains an invalid event."
            )
        activity = event.get("activity")
        status_value = event.get("duty_status")
        if status_value not in HOS_STATUS_MAP:
            raise LogGenerationError(
                "The HOS schedule contains an unsupported duty status."
            )
        start_hour = _decimal(event.get("start_hour"), "event start time")
        end_hour = _decimal(event.get("end_hour"), "event end time")
        if start_hour < previous_end_hour or end_hour <= start_hour:
            raise LogGenerationError(
                "The HOS schedule contains overlapping or invalid event times."
            )
        if start_hour < 0:
            raise LogGenerationError(
                "The HOS schedule contains a negative event start time."
            )
        start_at = _offset_datetime(schedule_start_at, start_hour)
        end_at = _offset_datetime(schedule_start_at, end_hour)
        if end_at <= start_at:
            raise LogGenerationError(
                "The HOS schedule contains an event shorter than one second."
            )

        if activity in ("overnight_rest", "cycle_restart"):
            status = DutyEvent.Status.SLEEPER
        else:
            status = HOS_STATUS_MAP[status_value]
        normalized.append(
            {
                "activity": activity,
                "status": status,
                "start_at": start_at,
                "end_at": end_at,
                "route_leg_index": event.get("route_leg_index"),
                "hours": end_hour - start_hour,
            }
        )
        previous_end_hour = end_hour

    return (
        zone,
        schedule_start_at,
        day_start,
        timezone_name,
        normalized,
    )


def _route_segments(route):
    if not isinstance(route.provider_response, dict):
        return []
    segments = route.provider_response.get("segments", [])
    if not isinstance(segments, list):
        return []
    normalized = []
    for segment in segments:
        if not isinstance(segment, dict):
            continue
        try:
            distance_meters = _decimal(
                segment.get("distance_meters"),
                "route segment distance",
            )
            duration_seconds = _decimal(
                segment.get("duration_seconds"),
                "route segment duration",
            )
        except LogGenerationError:
            continue
        if distance_meters < 0 or duration_seconds < 0:
            continue
        normalized.append(
            {
                "distance_miles": distance_meters / METERS_PER_MILE,
                "duration_hours": duration_seconds / SECONDS_PER_HOUR,
            }
        )
    return normalized


def _event_miles(event, route, segments, total_driving_hours):
    if event["status"] != DutyEvent.Status.DRIVING:
        return Decimal("0")

    leg_index = event["route_leg_index"]
    if (
        isinstance(leg_index, int)
        and 0 <= leg_index < len(segments)
        and segments[leg_index]["duration_hours"] > 0
    ):
        segment = segments[leg_index]
        return (
            segment["distance_miles"]
            * event["hours"]
            / segment["duration_hours"]
        )
    if total_driving_hours > 0:
        return (
            route.distance_miles
            * event["hours"]
            / total_driving_hours
        )
    return Decimal("0")


def _day_bounds(log_date, zone, day_start_time):
    day_start = datetime.combine(log_date, day_start_time, tzinfo=zone)
    next_day_start = datetime.combine(
        log_date + timedelta(days=1),
        day_start_time,
        tzinfo=zone,
    )
    return (
        day_start.astimezone(datetime_timezone.utc),
        next_day_start.astimezone(datetime_timezone.utc),
    )


def _seconds_between(start_at, end_at):
    return Decimal(str((end_at - start_at).total_seconds()))


def _log_date_at(instant, zone, day_start):
    local = instant.astimezone(zone)
    if local.timetz().replace(tzinfo=None) < day_start:
        return local.date() - timedelta(days=1)
    return local.date()


def _local_dates(start_at, end_at, zone, day_start):
    first_date = _log_date_at(start_at, zone, day_start)
    last_instant = end_at - timedelta(microseconds=1)
    last_date = _log_date_at(last_instant, zone, day_start)
    number_of_days = (last_date - first_date).days + 1
    if number_of_days > MAX_LOG_DAYS:
        raise LogGenerationError(
            "The planned trip exceeds the 366-day log generation limit."
        )
    return [
        first_date + timedelta(days=offset)
        for offset in range(number_of_days)
    ]


def _stop_location(stops, stop_type, event_start):
    matching = [
        stop
        for stop in stops
        if stop.stop_type == stop_type and stop.arrival_at is not None
    ]
    if not matching:
        return ""
    nearest = min(
        matching,
        key=lambda stop: abs(
            (stop.arrival_at.astimezone(datetime_timezone.utc) - event_start)
            .total_seconds()
        ),
    )
    return nearest.address or nearest.name


def _previous_overnight_location(stops, event_start):
    matching = [
        stop
        for stop in stops
        if (
            stop.stop_type == Stop.Type.OVERNIGHT
            and stop.departure_at is not None
            and stop.departure_at <= event_start
        )
    ]
    if not matching:
        return ""
    latest = max(matching, key=lambda stop: stop.departure_at)
    return latest.address or latest.name


def _event_location(event, trip, stops):
    activity = event["activity"]
    if activity == "pre_trip_inspection":
        overnight_location = _previous_overnight_location(
            stops,
            event["start_at"],
        )
        if overnight_location:
            return overnight_location
        return trip.current_location
    if activity == "fuel_stop":
        return _stop_location(stops, Stop.Type.FUEL, event["start_at"])
    if activity == "pickup":
        return trip.pickup_location
    if activity == "dropoff":
        return trip.dropoff_location
    if activity == "rest_break":
        return _stop_location(stops, Stop.Type.BREAK, event["start_at"])
    if activity in ("overnight_rest", "cycle_restart"):
        return _stop_location(stops, Stop.Type.OVERNIGHT, event["start_at"])
    if activity == "driving":
        if event["route_leg_index"] == 0:
            return f"En route to {trip.pickup_location}"
        if event["route_leg_index"] == 1:
            return f"En route to {trip.dropoff_location}"
        return "En route"
    return ""


def _event_remarks(event):
    return {
        "pre_trip_inspection": "Pre-trip inspection",
        "fuel_stop": "Fuel stop",
        "off_duty_prior": "Off duty before trip",
        "off_duty_remainder": "Off duty remainder of day",
        "pickup": "Pickup",
        "dropoff": "Drop-off",
        "rest_break": "30-minute rest break",
        "overnight_rest": "10-hour daily rest",
        "cycle_restart": "34-hour cycle restart",
    }.get(event["activity"], "")


def _split_by_day(events, log_date, zone, day_start_time, trip, stops):
    day_start, day_end = _day_bounds(log_date, zone, day_start_time)
    cursor = day_start
    day_events = []
    daily_miles = Decimal("0")
    status_seconds = {status: Decimal("0") for status in HOS_STATUS_MAP.values()}

    for event in events:
        start_at = max(event["start_at"], day_start)
        end_at = min(event["end_at"], day_end)
        if end_at <= start_at:
            continue

        if start_at > cursor:
            gap_seconds = _seconds_between(cursor, start_at)
            day_events.append(
                {
                    "status": DutyEvent.Status.OFF_DUTY,
                    "start_at": cursor,
                    "end_at": start_at,
                    "location": "",
                    "remarks": "",
                    "miles": Decimal("0"),
                }
            )
            status_seconds[DutyEvent.Status.OFF_DUTY] += gap_seconds
        elif start_at < cursor:
            raise LogGenerationError(
                "The HOS schedule contains overlapping event times."
            )

        event_seconds = _seconds_between(event["start_at"], event["end_at"])
        clipped_seconds = _seconds_between(start_at, end_at)
        event_miles = event["miles"]
        if event_seconds > 0:
            clipped_miles = event_miles * clipped_seconds / event_seconds
        else:
            clipped_miles = Decimal("0")
        day_events.append(
            {
                "status": event["status"],
                "start_at": start_at,
                "end_at": end_at,
                "location": _event_location(event, trip, stops),
                "remarks": _event_remarks(event),
                "miles": clipped_miles,
            }
        )
        status_seconds[event["status"]] += clipped_seconds
        daily_miles += clipped_miles
        cursor = end_at

    if cursor < day_end:
        gap_seconds = _seconds_between(cursor, day_end)
        day_events.append(
            {
                "status": DutyEvent.Status.OFF_DUTY,
                "start_at": cursor,
                "end_at": day_end,
                "location": "",
                "remarks": "",
                "miles": Decimal("0"),
            }
        )
        status_seconds[DutyEvent.Status.OFF_DUTY] += gap_seconds

    daily_hours = _quantized_hours(_seconds_between(day_start, day_end))
    status_hours = {
        status: _quantized_hours(seconds)
        for status, seconds in status_seconds.items()
    }
    rounding_delta = daily_hours - sum(status_hours.values())
    if rounding_delta:
        largest_status = max(
            status_seconds,
            key=status_seconds.get,
        )
        status_hours[largest_status] += rounding_delta

    return {
        "events": day_events,
        "miles": daily_miles,
        "status_hours": status_hours,
        "daily_hours": daily_hours,
    }


def _cycle_recap(events, log_date, zone, day_start_time, cycle_hours):
    day_start, day_end = _day_bounds(log_date, zone, day_start_time)
    cycle_at_start = cycle_hours
    hours_added = Decimal("0")
    restarts_completed = 0
    for event in events:
        overlap_start = max(event["start_at"], day_start)
        overlap_end = min(event["end_at"], day_end)
        if overlap_end <= overlap_start:
            continue
        if event["activity"] == "cycle_restart":
            if event["end_at"] <= day_end:
                cycle_hours = Decimal("0")
                restarts_completed += 1
            continue
        if event["status"] in (
            DutyEvent.Status.DRIVING,
            DutyEvent.Status.ON_DUTY,
        ):
            used = _seconds_between(overlap_start, overlap_end) / SECONDS_PER_HOUR
            cycle_hours += used
            hours_added += used

    cycle_hours = min(cycle_hours, CYCLE_MAX_HOURS)
    return (
        cycle_hours,
        {
            "cycle_hours_at_start": float(cycle_at_start),
            "hours_added": float(hours_added),
            "cycle_restarts_completed": restarts_completed,
            "cycle_hours_remaining": float(
                max(Decimal("0"), CYCLE_MAX_HOURS - cycle_hours)
            ),
        },
    )


def _driver_details(trip):
    driver = trip.driver
    return {
        "driver": driver,
        "driver_name": (
            driver.user.name if driver else trip.created_by.name
        ),
        "carrier_name": driver.carrier_name if driver else "",
        "carrier_address": driver.carrier_address if driver else "",
        "truck_number": driver.truck_number if driver else "",
        "trailer_number": driver.trailer_number if driver else "",
    }


@transaction.atomic
def generate_trip_logs(trip, *, timezone_name=None):
    route = Route.objects.filter(
        trip=trip,
        calculated_at__isnull=False,
    ).first()
    analysis = HosAnalysis.objects.filter(trip=trip).first()
    (
        zone,
        schedule_start_at,
        day_start,
        timezone_name,
        events,
    ) = _schedule_for_trip(
        trip,
        route,
        analysis,
        timezone_name,
    )

    total_driving_hours = _decimal(
        analysis.planned_driving_hours,
        "planned driving hours",
    )
    if total_driving_hours <= 0 and route.distance_miles > 0:
        raise LogGenerationError(
            "The HOS schedule has no driving time for a non-zero route."
        )
    segments = _route_segments(route)
    for event in events:
        event["miles"] = _event_miles(
            event,
            route,
            segments,
            total_driving_hours,
        )

    if not events:
        raise LogGenerationError("The HOS schedule is empty.")
    if events[0]["start_at"] < schedule_start_at:
        raise LogGenerationError(
            "The HOS schedule begins before the log day."
        )
    end_at = events[-1]["end_at"]
    log_dates = _local_dates(
        schedule_start_at,
        end_at,
        zone,
        day_start,
    )
    stops = list(trip.stops.all())
    daily_plans = [
        (
            log_date,
            _split_by_day(
                events,
                log_date,
                zone,
                day_start,
                trip,
                stops,
            ),
        )
        for log_date in log_dates
    ]

    raw_total_miles = sum(
        (plan["miles"] for _, plan in daily_plans),
        start=Decimal("0"),
    )
    route_miles = _decimal(route.distance_miles, "route distance")
    if route_miles < 0:
        raise LogGenerationError("The route distance cannot be negative.")
    if raw_total_miles > 0:
        for _, plan in daily_plans:
            plan["miles"] = (
                plan["miles"] * route_miles / raw_total_miles
            ).quantize(MILE_QUANTUM, rounding=ROUND_HALF_UP)
    else:
        daily_plans[-1][1]["miles"] = route_miles.quantize(
            MILE_QUANTUM,
            rounding=ROUND_HALF_UP,
        )
    mile_delta = route_miles.quantize(
        MILE_QUANTUM,
        rounding=ROUND_HALF_UP,
    ) - sum(
        (plan["miles"] for _, plan in daily_plans),
        start=Decimal("0"),
    )
    if mile_delta:
        daily_plans[-1][1]["miles"] += mile_delta

    details = _driver_details(trip)
    cycle_hours = _decimal(trip.cycle_hours_used, "cycle hours used")
    desired_dates = {log_date for log_date, _ in daily_plans}
    DailyLog.objects.filter(trip=trip).exclude(
        log_date__in=desired_dates
    ).delete()

    for log_date, plan in daily_plans:
        cycle_hours, cycle_recap = _cycle_recap(
            events,
            log_date,
            zone,
            day_start,
            cycle_hours,
        )
        status_hours = plan["status_hours"]
        log, _ = DailyLog.objects.update_or_create(
            trip=trip,
            log_date=log_date,
            defaults={
                "driver": details["driver"],
                "timezone_name": timezone_name,
                "day_start": day_start,
                "driver_name": details["driver_name"],
                "carrier_name": details["carrier_name"],
                "carrier_address": details["carrier_address"],
                "truck_number": details["truck_number"],
                "trailer_number": details["trailer_number"],
                "shipping_document_numbers": trip.shipping_document_numbers,
                "shipper_commodity": trip.shipper_commodity,
                "total_miles": plan["miles"],
                "total_drive_hours": status_hours[
                    DutyEvent.Status.DRIVING
                ],
                "total_on_duty_hours": status_hours[
                    DutyEvent.Status.ON_DUTY
                ],
                "total_off_duty_hours": status_hours[
                    DutyEvent.Status.OFF_DUTY
                ],
                "total_sleeper_hours": status_hours[
                    DutyEvent.Status.SLEEPER
                ],
                "cycle_hours_remaining": max(
                    Decimal("0"),
                    CYCLE_MAX_HOURS - cycle_hours,
                ).quantize(HOUR_QUANTUM, rounding=ROUND_HALF_UP),
                "cycle_recap": cycle_recap,
            },
        )
        manual_locations = {
            (event.status, event.start_at, event.end_at): event.location
            for event in log.duty_events.filter(location_is_manual=True)
        }
        log.duty_events.all().delete()
        DutyEvent.objects.bulk_create(
            [
                DutyEvent(
                    daily_log=log,
                    sequence=sequence,
                    status=event["status"],
                    start_at=event["start_at"],
                    end_at=event["end_at"],
                    location=manual_locations.get(
                        (
                            event["status"],
                            event["start_at"],
                            event["end_at"],
                        ),
                        event["location"],
                    ),
                    location_is_manual=(
                        event["status"],
                        event["start_at"],
                        event["end_at"],
                    )
                    in manual_locations,
                    remarks=event["remarks"],
                )
                for sequence, event in enumerate(plan["events"], start=1)
            ]
        )

    return list(
        DailyLog.objects.filter(trip=trip)
        .select_related("driver__user")
        .prefetch_related("duty_events", "exports")
        .order_by("log_date")
    )
