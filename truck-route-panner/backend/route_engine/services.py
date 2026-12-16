import json
import math
from datetime import datetime, time, timedelta, timezone as datetime_timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from hos_engine.engine import PRE_TRIP_INSPECTION_HOURS
from hos_engine.serializers import HosAnalysisSerializer
from hos_engine.services import calculate_trip_hos
from route_engine.client import (
    RoutePlanningError,
    RouteProviderClient,
    RouteProviderConfigurationError,
    RouteProviderError,
)
from route_engine.models import Route
from route_engine.serializers import RouteSerializer
from trips.models import Stop, Trip
from trips.serializers import StopSerializer


METERS_PER_MILE = Decimal("1609.344")
GEOMETRY_EARTH_RADIUS_MILES = 3958.7613
MILE_QUANTUM = Decimal("0.01")
COORDINATE_QUANTUM = Decimal("0.000001")


def _decimal(value, name):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise RoutePlanningError(
            f"OpenRouteService returned an invalid {name}."
        ) from error
    if not result.is_finite() or result < 0:
        raise RoutePlanningError(
            f"OpenRouteService returned an invalid {name}."
        )
    return result


def _route_feature(response):
    if not isinstance(response, dict):
        raise RoutePlanningError(
            "OpenRouteService returned an invalid route response."
        )
    features = response.get("features")
    if not isinstance(features, list) or not features:
        raise RoutePlanningError(
            "OpenRouteService could not find a drivable route."
        )
    feature = features[0]
    if not isinstance(feature, dict):
        raise RoutePlanningError(
            "OpenRouteService returned an invalid route feature."
        )
    geometry = feature.get("geometry")
    coordinates = geometry.get("coordinates") if isinstance(geometry, dict) else None
    if (
        not isinstance(coordinates, list)
        or len(coordinates) < 2
        or any(
            not isinstance(point, (list, tuple))
            or len(point) < 2
            for point in coordinates
        )
    ):
        raise RoutePlanningError(
            "OpenRouteService returned invalid route geometry."
        )
    normalized_coordinates = []
    for point in coordinates:
        try:
            longitude = float(point[0])
            latitude = float(point[1])
        except (TypeError, ValueError) as error:
            raise RoutePlanningError(
                "OpenRouteService returned invalid route coordinates."
            ) from error
        if not (
            math.isfinite(longitude)
            and math.isfinite(latitude)
            and -180 <= longitude <= 180
            and -90 <= latitude <= 90
        ):
            raise RoutePlanningError(
                "OpenRouteService returned out-of-range route coordinates."
            )
        normalized_coordinates.append([longitude, latitude])

    properties = feature.get("properties")
    summary = properties.get("summary") if isinstance(properties, dict) else None
    if not isinstance(summary, dict):
        raise RoutePlanningError(
            "OpenRouteService route summary is missing."
        )
    distance_meters = _decimal(summary.get("distance"), "route distance")
    duration_seconds = _decimal(summary.get("duration"), "route duration")
    segments = properties.get("segments")
    if not isinstance(segments, list) or len(segments) != 2:
        raise RoutePlanningError(
            "OpenRouteService did not return both trip-leg summaries."
        )
    normalized_segments = []
    for segment in segments:
        if not isinstance(segment, dict):
            raise RoutePlanningError(
                "OpenRouteService returned an invalid trip-leg summary."
            )
        normalized_segments.append(
            {
                "distance_meters": float(
                    _decimal(segment.get("distance"), "trip-leg distance")
                ),
                "duration_seconds": float(
                    _decimal(segment.get("duration"), "trip-leg duration")
                ),
            }
        )
    segment_duration = sum(
        Decimal(str(segment["duration_seconds"]))
        for segment in normalized_segments
    )
    if abs(segment_duration - duration_seconds) > Decimal("1"):
        raise RoutePlanningError(
            "OpenRouteService trip-leg durations do not match the route total."
        )

    geometry = {
        "type": geometry.get("type", "LineString"),
        "coordinates": normalized_coordinates,
    }
    return {
        "geometry": geometry,
        "coordinates": normalized_coordinates,
        "distance_meters": distance_meters,
        "duration_seconds": duration_seconds,
        "segments": normalized_segments,
    }


def _distance_miles(first, second):
    longitude1, latitude1 = first
    longitude2, latitude2 = second
    latitude1 = math.radians(latitude1)
    latitude2 = math.radians(latitude2)
    latitude_delta = latitude2 - latitude1
    longitude_delta = math.radians(longitude2 - longitude1)
    haversine = (
        math.sin(latitude_delta / 2) ** 2
        + math.cos(latitude1)
        * math.cos(latitude2)
        * math.sin(longitude_delta / 2) ** 2
    )
    arc = 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))
    return GEOMETRY_EARTH_RADIUS_MILES * arc


def _interpolate_geometry(coordinates, progress):
    progress = min(max(float(progress), 0.0), 1.0)
    segment_lengths = [
        _distance_miles(first, second)
        for first, second in zip(coordinates, coordinates[1:])
    ]
    geometry_distance = sum(segment_lengths)
    if geometry_distance == 0:
        return coordinates[0]

    target_distance = geometry_distance * progress
    distance_so_far = 0.0
    for index, segment_length in enumerate(segment_lengths):
        if distance_so_far + segment_length >= target_distance:
            if segment_length == 0:
                return coordinates[index]
            fraction = (target_distance - distance_so_far) / segment_length
            first = coordinates[index]
            second = coordinates[index + 1]
            return [
                first[0] + (second[0] - first[0]) * fraction,
                first[1] + (second[1] - first[1]) * fraction,
            ]
        distance_so_far += segment_length
    return coordinates[-1]


def _closest_point_on_geometry(coordinates, target):
    target_longitude, target_latitude = target
    latitude_scale = max(math.cos(math.radians(target_latitude)), 0.01)
    closest_point = coordinates[0]
    closest_distance = _distance_miles(target, closest_point)

    for first, second in zip(coordinates, coordinates[1:]):
        first_x = (first[0] - target_longitude) * latitude_scale
        first_y = first[1] - target_latitude
        delta_x = (second[0] - first[0]) * latitude_scale
        delta_y = second[1] - first[1]
        segment_length_squared = delta_x * delta_x + delta_y * delta_y
        if segment_length_squared:
            progress = min(
                max(
                    -(
                        first_x * delta_x + first_y * delta_y
                    ) / segment_length_squared,
                    0.0,
                ),
                1.0,
            )
        else:
            progress = 0.0
        point = [
            first[0] + (second[0] - first[0]) * progress,
            first[1] + (second[1] - first[1]) * progress,
        ]
        distance = _distance_miles(target, point)
        if distance < closest_distance:
            closest_point = point
            closest_distance = distance
    return closest_point


def _resolve_stop_addresses(stop_rows, client):
    resolved_addresses = {}
    for stop in stop_rows:
        if stop["address"]:
            continue
        longitude = float(stop["longitude"])
        latitude = float(stop["latitude"])
        key = (longitude, latitude)
        if key not in resolved_addresses:
            resolved_addresses[key] = client.reverse_geocode(
                longitude,
                latitude,
            )
        address = resolved_addresses[key]
        if address:
            stop["address"] = address
        elif not stop["address"]:
            raise RoutePlanningError(
                "Could not find an address for a planned stop. "
                "Try calculating the route again."
            )


def _route_miles_at_event(
    schedule,
    event_index,
    segment_summaries,
    total_miles,
    total_driving_hours,
):
    event = schedule[event_index]
    leg_index = event.get("route_leg_index")
    if leg_index is None:
        driving_hours = sum(
            Decimal(str(previous["duration_hours"]))
            for previous in schedule[:event_index]
            if previous["activity"] == "driving"
        )
        progress = (
            min(
                driving_hours / Decimal(str(total_driving_hours)),
                Decimal("1"),
            )
            if total_driving_hours
            else Decimal("0")
        )
        return total_miles * progress

    leg_index = min(leg_index, len(segment_summaries) - 1)
    previous_leg_miles = sum(
        Decimal(str(segment["distance_meters"])) / METERS_PER_MILE
        for segment in segment_summaries[:leg_index]
    )
    leg_miles = (
        Decimal(str(segment_summaries[leg_index]["distance_meters"]))
        / METERS_PER_MILE
    )
    leg_hours = (
        Decimal(str(segment_summaries[leg_index]["duration_seconds"]))
        / Decimal("3600")
    )
    driven_in_leg = sum(
        Decimal(str(previous["duration_hours"]))
        for previous in schedule[:event_index]
        if (
            previous["activity"] == "driving"
            and previous.get("route_leg_index") == leg_index
        )
    )
    leg_progress = (
        min(driven_in_leg / leg_hours, Decimal("1"))
        if leg_hours
        else Decimal("0")
    )
    return previous_leg_miles + leg_miles * leg_progress


def _stop_times(event, departure_at):
    arrival_at = departure_at + timedelta(hours=event["start_hour"])
    departure_time = departure_at + timedelta(hours=event["end_hour"])
    return arrival_at, departure_time


def _as_coordinate(value):
    return Decimal(str(value)).quantize(COORDINATE_QUANTUM)


def _stop_data(
    *,
    stop_type,
    sequence,
    name,
    address,
    coordinates,
    miles_from_start,
    arrival_at,
    departure_at,
    duration_minutes,
):
    return {
        "stop_type": stop_type,
        "sequence": sequence,
        "name": name,
        "address": address,
        "longitude": _as_coordinate(coordinates[0]),
        "latitude": _as_coordinate(coordinates[1]),
        "miles_from_start": Decimal(str(miles_from_start)).quantize(
            MILE_QUANTUM,
            rounding=ROUND_HALF_UP,
        ),
        "arrival_at": arrival_at,
        "departure_at": departure_at,
        "duration_minutes": duration_minutes,
    }


def _build_stop_rows(
    trip,
    route,
    waypoint_coordinates,
    route_coordinates,
    segment_summaries,
    analysis,
    schedule_start_at,
):
    total_miles = route.distance_miles
    total_driving_hours = route.duration_hours
    schedule = analysis.schedule
    stop_rows = []
    pickup_event = next(
        (event for event in schedule if event["activity"] == "pickup"),
        None,
    )
    dropoff_event = next(
        (event for event in schedule if event["activity"] == "dropoff"),
        None,
    )
    pickup_miles = (
        Decimal(str(segment_summaries[0]["distance_meters"]))
        / METERS_PER_MILE
    )

    if pickup_event:
        arrival, leave = _stop_times(pickup_event, schedule_start_at)
        stop_rows.append(
            _stop_data(
                stop_type=Stop.Type.PICKUP,
                sequence=0,
                name="Pickup",
                address=trip.pickup_location,
                coordinates=_closest_point_on_geometry(
                    route_coordinates,
                    waypoint_coordinates[1],
                ),
                miles_from_start=pickup_miles,
                arrival_at=arrival,
                departure_at=leave,
                duration_minutes=60,
            )
        )
    if dropoff_event:
        arrival, leave = _stop_times(dropoff_event, schedule_start_at)
        stop_rows.append(
            _stop_data(
                stop_type=Stop.Type.DROPOFF,
                sequence=0,
                name="Drop-off",
                address=trip.dropoff_location,
                coordinates=_closest_point_on_geometry(
                    route_coordinates,
                    waypoint_coordinates[2],
                ),
                miles_from_start=total_miles,
                arrival_at=arrival,
                departure_at=leave,
                duration_minutes=60,
            )
        )

    for event_index, event in enumerate(schedule):
        if event["activity"] == "driving":
            continue
        if event["activity"] not in (
            "fuel_stop",
            "rest_break",
            "overnight_rest",
            "cycle_restart",
        ):
            continue
        stop_miles = _route_miles_at_event(
            schedule,
            event_index,
            segment_summaries,
            total_miles,
            total_driving_hours,
        )
        progress = (
            stop_miles / total_miles if total_miles else Decimal("0")
        )
        point = _interpolate_geometry(route_coordinates, progress)
        arrival, leave = _stop_times(event, schedule_start_at)
        is_break = event["activity"] == "rest_break"
        is_fuel = event["activity"] == "fuel_stop"
        stop_rows.append(
            _stop_data(
                stop_type=(
                    Stop.Type.FUEL
                    if is_fuel
                    else Stop.Type.BREAK
                    if is_break
                    else Stop.Type.OVERNIGHT
                ),
                sequence=0,
                name={
                    "fuel_stop": "Fuel stop",
                    "rest_break": "Estimated 30-minute rest break",
                    "overnight_rest": "Estimated 10-hour daily rest",
                    "cycle_restart": "Estimated 34-hour cycle restart",
                }[event["activity"]],
                address="",
                coordinates=point,
                miles_from_start=stop_miles,
                arrival_at=arrival,
                departure_at=leave,
                duration_minutes=int(event["duration_hours"] * 60),
            )
        )

    stop_rows.sort(
        key=lambda stop: (
            stop["miles_from_start"],
            stop["arrival_at"] or schedule_start_at,
            stop["stop_type"],
        )
    )
    for sequence, stop in enumerate(stop_rows, start=1):
        stop["sequence"] = sequence
    return stop_rows


def _schedule_preferences(trip):
    profile = trip.driver or getattr(
        trip.created_by,
        "driver_profile",
        None,
    )
    timezone_name = (
        profile.home_terminal_timezone
        if profile
        else settings.TIME_ZONE
    )
    day_start = profile.hos_day_start if profile else time(5, 30)
    try:
        zone = ZoneInfo(timezone_name)
    except (ValueError, TypeError, ZoneInfoNotFoundError) as error:
        raise RoutePlanningError(
            "Set a valid home-terminal timezone in driver settings."
        ) from error
    return timezone_name, day_start, zone


def _schedule_anchor(reference_at, day_start, zone):
    if timezone.is_naive(reference_at):
        reference_at = timezone.make_aware(reference_at, zone)
    reference_at = reference_at.astimezone(datetime_timezone.utc)
    local_reference = reference_at.astimezone(zone)
    local_day_start = datetime.combine(
        local_reference.date(),
        day_start,
        tzinfo=zone,
    )
    if local_reference < local_day_start:
        local_day_start = datetime.combine(
            local_reference.date() - timedelta(days=1),
            day_start,
            tzinfo=zone,
        )
    schedule_start_at = local_day_start.astimezone(datetime_timezone.utc)
    first_possible_shift_start = (
        schedule_start_at + timedelta(hours=10)
    )
    first_duty_at = max(reference_at, first_possible_shift_start)
    initial_off_duty_hours = Decimal(
        str((first_duty_at - schedule_start_at).total_seconds())
    ) / Decimal("3600")
    initial_off_duty_hours = initial_off_duty_hours.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )
    return schedule_start_at, initial_off_duty_hours


def calculate_trip_route(trip, *, client=None, departure_at=None):
    if trip.status in (Trip.Status.COMPLETED, Trip.Status.CANCELLED):
        raise RoutePlanningError(
            "Routes cannot be recalculated for completed or cancelled trips."
        )

    client = client or RouteProviderClient()
    locations = (
        trip.current_location,
        trip.pickup_location,
        trip.dropoff_location,
    )
    geocoded = [client.geocode(location) for location in locations]
    waypoint_coordinates = [
        location["coordinates"] for location in geocoded
    ]
    response = client.directions(waypoint_coordinates)
    route_data = _route_feature(response)
    reference_at = departure_at or timezone.now()
    timezone_name, day_start, zone = _schedule_preferences(trip)
    schedule_start_at, initial_off_duty_hours = _schedule_anchor(
        reference_at,
        day_start,
        zone,
    )
    estimated_departure_at = (
        schedule_start_at
        + timedelta(hours=float(initial_off_duty_hours))
        + timedelta(hours=float(PRE_TRIP_INSPECTION_HOURS))
    )
    calculated_at = timezone.now()
    distance_miles = (
        route_data["distance_meters"] / METERS_PER_MILE
    ).quantize(MILE_QUANTUM, rounding=ROUND_HALF_UP)
    duration_hours = (
        route_data["duration_seconds"] / Decimal("3600")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    provider_response = {
        "summary": {
            "distance_meters": float(route_data["distance_meters"]),
            "duration_seconds": float(route_data["duration_seconds"]),
        },
        "segments": route_data["segments"],
    }

    with transaction.atomic():
        route, _ = Route.objects.update_or_create(
            trip=trip,
            defaults={
                "provider": client.routing_provider,
                "geometry": json.dumps(
                    route_data["geometry"],
                    separators=(",", ":"),
                ),
                "schedule_start_at": schedule_start_at,
                "schedule_timezone": timezone_name,
                "schedule_day_start": day_start,
                "distance_miles": distance_miles,
                "duration_hours": duration_hours,
                "estimated_departure_at": estimated_departure_at,
                "provider_response": provider_response,
                "calculated_at": calculated_at,
            },
        )
        analysis = calculate_trip_hos(trip, route=route)
        dropoff_event = next(
            event
            for event in analysis.schedule
            if event["activity"] == "dropoff"
        )
        route.estimated_arrival_at = schedule_start_at + timedelta(
            hours=dropoff_event["start_hour"]
        )
        route.save(update_fields=["estimated_arrival_at", "updated_at"])
        trip.stops.all().delete()
        stop_rows = _build_stop_rows(
            trip,
            route,
            waypoint_coordinates,
            route_data["coordinates"],
            route_data["segments"],
            analysis,
            schedule_start_at,
        )
        _resolve_stop_addresses(stop_rows, client)
        Stop.objects.bulk_create(
            [Stop(trip=trip, **stop) for stop in stop_rows]
        )
        if trip.status == Trip.Status.DRAFT:
            trip.status = Trip.Status.PLANNED
            trip.save(update_fields=["status", "updated_at"])

    stops = list(trip.stops.all())
    return {
        "route": route,
        "hos_analysis": analysis,
        "fuel_stops": [
            stop for stop in stops if stop.stop_type == Stop.Type.FUEL
        ],
        "rest_stops": [
            stop for stop in stops if stop.stop_type == Stop.Type.BREAK
        ],
        "overnight_stops": [
            stop for stop in stops if stop.stop_type == Stop.Type.OVERNIGHT
        ],
        "pickup_stop": next(
            (stop for stop in stops if stop.stop_type == Stop.Type.PICKUP),
            None,
        ),
        "dropoff_stop": next(
            (stop for stop in stops if stop.stop_type == Stop.Type.DROPOFF),
            None,
        ),
    }


def serialize_route_plan(plan):
    return {
        "distance_miles": plan["route"].distance_miles,
        "duration_hours": plan["route"].duration_hours,
        "estimated_departure_at": plan["route"].estimated_departure_at,
        "estimated_arrival_at": plan["route"].estimated_arrival_at,
        "route": RouteSerializer(plan["route"]).data,
        "hos_analysis": HosAnalysisSerializer(plan["hos_analysis"]).data,
        "pickup": StopSerializer(plan["pickup_stop"]).data,
        "dropoff": StopSerializer(plan["dropoff_stop"]).data,
        "fuel_stops": StopSerializer(plan["fuel_stops"], many=True).data,
        "rest_stops": StopSerializer(plan["rest_stops"], many=True).data,
        "overnight_stops": StopSerializer(
            plan["overnight_stops"],
            many=True,
        ).data,
    }
