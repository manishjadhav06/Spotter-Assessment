import json
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from urllib.error import HTTPError
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import DriverProfile, User
from route_engine.client import (
    RouteProviderConfigurationError,
    RouteProviderClient,
    RouteProviderError,
)
from route_engine.services import calculate_trip_route
from trips.models import Stop, Trip


class FakeRouteProviderClient:
    routing_provider = "openrouteservice"

    points = {
        "Chicago, IL": [-87.6298, 41.8781],
        "Dallas, TX": [-96.7970, 32.7767],
        "Atlanta, GA": [-84.3880, 33.7490],
    }

    def geocode(self, location):
        coordinates = self.points[location]
        return {
            "longitude": coordinates[0],
            "latitude": coordinates[1],
            "coordinates": coordinates,
        }

    def directions(self, coordinates):
        route_coordinates = [
            coordinates[0],
            [-90.0, 40.0],
            [-96.79, 32.77],
            [-92.0, 31.0],
            coordinates[2],
        ]
        return {
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": route_coordinates,
                    },
                    "properties": {
                        "summary": {
                            "distance": 3_218_688,
                            "duration": 50_400,
                        },
                        "segments": [
                            {
                                "distance": 1_931_212.8,
                                "duration": 32_400,
                            },
                            {
                                "distance": 1_287_475.2,
                                "duration": 18_000,
                            },
                        ],
                    },
                }
            ]
        }

    def reverse_geocode(self, longitude, latitude):
        return "Prince George's County, MD"


def _point_lies_on_geometry(point, coordinates):
    longitude, latitude = point
    for first, second in zip(coordinates, coordinates[1:]):
        delta_longitude = second[0] - first[0]
        delta_latitude = second[1] - first[1]
        length_squared = (
            delta_longitude * delta_longitude
            + delta_latitude * delta_latitude
        )
        if not length_squared:
            continue
        progress = (
            (longitude - first[0]) * delta_longitude
            + (latitude - first[1]) * delta_latitude
        ) / length_squared
        if progress < 0 or progress > 1:
            continue
        projected = (
            first[0] + progress * delta_longitude,
            first[1] + progress * delta_latitude,
        )
        if (
            abs(longitude - projected[0]) <= 0.000002
            and abs(latitude - projected[1]) <= 0.000002
        ):
            return True
    return False


class RoutePlanningServiceTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        self.trip = Trip.objects.create(
            created_by=user,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        self.departure_at = datetime(
            2026,
            1,
            15,
            8,
            tzinfo=timezone.utc,
        )

    def test_creates_route_hos_plan_and_ordered_stops(self):
        result = calculate_trip_route(
            self.trip,
            client=FakeRouteProviderClient(),
            departure_at=self.departure_at,
        )
        route = result["route"]
        stops = list(self.trip.stops.all())
        route_coordinates = json.loads(route.geometry)["coordinates"]
        stop_by_type = {}
        for stop in stops:
            stop_by_type.setdefault(stop.stop_type, []).append(stop)
            self.assertTrue(
                _point_lies_on_geometry(
                    (float(stop.longitude), float(stop.latitude)),
                    route_coordinates,
                )
            )
            if stop.stop_type not in (Stop.Type.PICKUP, Stop.Type.DROPOFF):
                self.assertEqual(stop.address, "Prince George's County, MD")
        self.assertEqual(
            stop_by_type[Stop.Type.PICKUP][0].address,
            "Dallas, TX",
        )
        self.assertEqual(
            stop_by_type[Stop.Type.DROPOFF][0].address,
            "Atlanta, GA",
        )

        self.assertEqual(route.distance_miles, Decimal("2000.00"))
        self.assertEqual(route.duration_hours, Decimal("14.00"))
        self.assertEqual(self.trip.status, Trip.Status.PLANNED)
        self.assertEqual(len(result["fuel_stops"]), 1)
        self.assertEqual(len(result["rest_stops"]), 1)
        self.assertEqual(len(result["overnight_stops"]), 1)
        self.assertEqual(
            result["fuel_stops"][0].duration_minutes,
            30,
        )
        self.assertEqual(
            stop_by_type[Stop.Type.BREAK][0].miles_from_start,
            Decimal("1066.67"),
        )
        self.assertEqual(
            stop_by_type[Stop.Type.OVERNIGHT][0].miles_from_start,
            Decimal("1520.00"),
        )
        self.assertEqual(
            route.estimated_arrival_at,
            route.schedule_start_at
            + timedelta(
                hours=next(
                    event["start_hour"]
                    for event in result["hos_analysis"].schedule
                    if event["activity"] == "dropoff"
                )
            ),
        )
        self.assertEqual(route.schedule_timezone, "UTC")
        self.assertEqual(route.schedule_day_start.isoformat(), "05:30:00")
        self.assertEqual(
            stop_by_type[Stop.Type.DROPOFF][0].arrival_at,
            route.estimated_arrival_at,
        )
        self.assertEqual(
            result["hos_analysis"].required_break_count,
            1,
        )
        self.assertNotEqual(
            (
                float(stop_by_type[Stop.Type.PICKUP][0].longitude),
                float(stop_by_type[Stop.Type.PICKUP][0].latitude),
            ),
            tuple(FakeRouteProviderClient.points["Dallas, TX"]),
        )

    def test_persists_configured_routing_provider(self):
        client = FakeRouteProviderClient()
        client.routing_provider = "osrm"

        result = calculate_trip_route(
            self.trip,
            client=client,
            departure_at=self.departure_at,
        )

        self.assertEqual(result["route"].provider, "osrm")

    def test_route_recalculation_preserves_in_progress_status(self):
        self.trip.status = Trip.Status.IN_PROGRESS
        self.trip.save(update_fields=["status"])

        calculate_trip_route(
            self.trip,
            client=FakeRouteProviderClient(),
            departure_at=self.departure_at,
        )

        self.trip.refresh_from_db()
        self.assertEqual(self.trip.status, Trip.Status.IN_PROGRESS)

    def test_recalculation_replaces_stale_stop_coordinates_and_addresses(self):
        client = FakeRouteProviderClient()
        calculate_trip_route(
            self.trip,
            client=client,
            departure_at=self.departure_at,
        )
        stale_stops = list(self.trip.stops.all())
        for stop in stale_stops:
            stop.longitude += Decimal("0.1")
            stop.address = ""
        Stop.objects.bulk_update(stale_stops, ["longitude", "address"])

        result = calculate_trip_route(
            self.trip,
            client=client,
            departure_at=self.departure_at,
        )

        route_coordinates = json.loads(result["route"].geometry)["coordinates"]
        refreshed_stops = list(self.trip.stops.all())
        self.assertEqual(len(refreshed_stops), len(stale_stops))
        for stop in refreshed_stops:
            self.assertTrue(stop.address)
            self.assertTrue(
                _point_lies_on_geometry(
                    (float(stop.longitude), float(stop.latitude)),
                    route_coordinates,
                )
            )

    def test_uses_assigned_drivers_home_terminal_schedule(self):
        profile = DriverProfile.objects.create(
            user=self.trip.created_by,
            home_terminal_timezone="America/New_York",
            hos_day_start=time(5, 30),
        )
        self.trip.driver = profile
        self.trip.save(update_fields=["driver", "updated_at"])
        reference_at = datetime(
            2026,
            1,
            15,
            16,
            tzinfo=timezone.utc,
        )

        result = calculate_trip_route(
            self.trip,
            client=FakeRouteProviderClient(),
            departure_at=reference_at,
        )

        self.assertEqual(
            result["route"].schedule_start_at,
            datetime(2026, 1, 15, 10, 30, tzinfo=timezone.utc),
        )
        self.assertEqual(
            result["route"].schedule_timezone,
            "America/New_York",
        )
        self.assertEqual(
            result["route"].estimated_departure_at,
            datetime(2026, 1, 15, 21, 0, tzinfo=timezone.utc),
        )

    @override_settings(OPENROUTESERVICE_API_KEY="")
    def test_client_requires_api_key(self):
        with self.assertRaises(RouteProviderConfigurationError):
            RouteProviderClient()

    @override_settings(OPENROUTESERVICE_API_KEY="test-secret")
    def test_geocoding_sends_key_in_header_not_query(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self):
                return (
                    b'{"features":[{"geometry":{"coordinates":'
                    b'[-87.6,41.8]}}]}'
                )

        with patch("route_engine.client.urlopen", return_value=FakeResponse()) as urlopen:
            client = RouteProviderClient()
            client.geocode("Private address")

        request = urlopen.call_args.args[0]
        self.assertTrue(
            request.full_url.startswith(
                "https://api.heigit.org/pelias/v1/search?"
            )
        )
        self.assertNotIn("test-secret", request.full_url)
        self.assertEqual(request.get_header("Authorization"), "test-secret")

    @override_settings(OPENROUTESERVICE_API_KEY="test-secret")
    def test_reverse_geocoding_uses_the_configured_pelias_server(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self):
                return (
                    b'{"features":[{"properties":{"label":'
                    b'"Prince Georges County, Maryland"}}]}'
                )

        with patch(
            "route_engine.client.urlopen",
            return_value=FakeResponse(),
        ) as urlopen:
            client = RouteProviderClient()
            label = client.reverse_geocode(-76.85, 38.83)

        request = urlopen.call_args.args[0]
        self.assertIn(
            "https://api.heigit.org/pelias/v1/reverse?",
            request.full_url,
        )
        self.assertIn("point.lat=38.83", request.full_url)
        self.assertIn("point.lon=-76.85", request.full_url)
        self.assertEqual(request.get_header("Authorization"), "test-secret")
        self.assertEqual(label, "Prince Georges County, Maryland")

    @override_settings(OPENROUTESERVICE_API_KEY="test-secret")
    def test_upstream_http_errors_include_status_code(self):
        error = HTTPError(
            "https://api.heigit.org/pelias/v1/search",
            401,
            "Unauthorized",
            {},
            None,
        )
        with patch("route_engine.client.urlopen", side_effect=error):
            client = RouteProviderClient()
            with self.assertRaisesRegex(
                RouteProviderError,
                r"geocoding endpoint /search.*HTTP 401",
            ):
                client.geocode("Tokyo")

    @override_settings(
        OPENROUTESERVICE_API_KEY="test-secret",
        ROUTING_PROVIDER="openrouteservice",
    )
    def test_directions_errors_identify_routing_endpoint(self):
        error = HTTPError(
            "https://api.heigit.org/openrouteservice/v2/directions/"
            "driving-hgv/geojson",
            404,
            "Not Found",
            {},
            None,
        )
        with patch("route_engine.client.urlopen", side_effect=error):
            client = RouteProviderClient()
            with self.assertRaisesRegex(
                RouteProviderError,
                r"routing endpoint /v2/directions/driving-hgv/geojson"
                r".*HTTP 404",
            ):
                client.directions([[0, 0], [1, 1]])

    @override_settings(OPENROUTESERVICE_API_KEY="test-secret")
    def test_location_search_returns_provider_labels(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self):
                return (
                    b'{"features":[{"properties":{"label":"Tokyo, Japan"}},'
                    b'{"properties":{"label":"Tokyo, Ontario, Canada"}}]}'
                )

        with patch(
            "route_engine.client.urlopen",
            return_value=FakeResponse(),
        ) as urlopen:
            client = RouteProviderClient()
            suggestions = client.search_locations("Tokyo")

        request = urlopen.call_args.args[0]
        self.assertTrue(
            request.full_url.startswith(
                "https://api.heigit.org/pelias/v1/search?"
            )
        )
        self.assertIn("text=Tokyo", request.full_url)
        self.assertIn("size=5", request.full_url)
        self.assertEqual(request.get_header("Authorization"), "test-secret")
        self.assertEqual(
            suggestions,
            ["Tokyo, Japan", "Tokyo, Ontario, Canada"],
        )

    @override_settings(
        OPENROUTESERVICE_API_KEY="test-secret",
        ROUTING_PROVIDER="openrouteservice",
    )
    def test_directions_requests_geojson_media_type(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self):
                return b"{}"

        with patch(
            "route_engine.client.urlopen",
            return_value=FakeResponse(),
        ) as urlopen:
            client = RouteProviderClient()
            client.directions([[0, 0], [1, 1]])

        request = urlopen.call_args.args[0]
        self.assertIn(
            "/openrouteservice/v2/directions/driving-hgv/geojson",
            request.full_url,
        )
        self.assertEqual(request.get_header("Accept"), "application/geo+json")

    @override_settings(
        DEBUG=True,
        OPENROUTESERVICE_API_KEY="test-secret",
        ROUTING_PROVIDER="osrm",
        OSRM_BASE_URL="https://router.project-osrm.org",
    )
    def test_osrm_routes_each_leg_and_combines_results(self):
        class FakeResponse:
            def __init__(self, data):
                self.data = json.dumps(data).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def read(self):
                return self.data

        leg_responses = [
            FakeResponse({
                "code": "Ok",
                "routes": [{
                    "distance": 1000,
                    "duration": 3600,
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[-87, 41], [-88, 40]],
                    },
                }],
            }),
            FakeResponse({
                "code": "Ok",
                "routes": [{
                    "distance": 2000,
                    "duration": 7200,
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [[-88, 40], [-90, 35]],
                    },
                }],
            }),
        ]
        with patch(
            "route_engine.client.urlopen",
            side_effect=leg_responses,
        ) as urlopen:
            client = RouteProviderClient()
            response = client.directions([
                [-87, 41],
                [-88, 40],
                [-90, 35],
            ])

        feature = response["features"][0]
        self.assertEqual(
            feature["geometry"]["coordinates"],
            [[-87, 41], [-88, 40], [-90, 35]],
        )
        self.assertEqual(
            feature["properties"]["summary"],
            {"distance": 3000, "duration": 10800},
        )
        self.assertEqual(
            feature["properties"]["segments"],
            [
                {"distance": 1000, "duration": 3600},
                {"distance": 2000, "duration": 7200},
            ],
        )
        self.assertEqual(urlopen.call_count, 2)
        first_request = urlopen.call_args_list[0].args[0]
        self.assertTrue(
            first_request.full_url.startswith(
                "https://router.project-osrm.org/route/v1/driving/"
            )
        )
        self.assertEqual(first_request.get_header("Authorization"), None)

    @override_settings(
        DEBUG=True,
        OPENROUTESERVICE_API_KEY="test-secret",
        ROUTING_PROVIDER="osrm",
    )
    def test_osrm_http_errors_do_not_expose_route_coordinates(self):
        error = HTTPError(
            "https://router.project-osrm.org/route/v1/driving/"
            "-87.6,41.8;-96.8,32.7",
            404,
            "Not Found",
            {},
            None,
        )
        with patch("route_engine.client.urlopen", side_effect=error):
            client = RouteProviderClient()
            with self.assertRaisesRegex(
                RouteProviderError,
                r"OSRM routing endpoint /route/v1/driving.*HTTP 404",
            ) as raised:
                client.directions([[-87.6, 41.8], [-96.8, 32.7]])

        self.assertNotIn("-87.6", str(raised.exception))

    @override_settings(
        DEBUG=False,
        OPENROUTESERVICE_API_KEY="test-secret",
        ROUTING_PROVIDER="osrm",
    )
    def test_public_osrm_is_disabled_outside_development(self):
        client = RouteProviderClient()
        with self.assertRaisesRegex(
            RouteProviderConfigurationError,
            "only in development",
        ):
            client.directions([[-87.6, 41.8], [-96.8, 32.7]])


class RoutePlanningApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        self.trip = Trip.objects.create(
            created_by=self.user,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        self.client.force_authenticate(self.user)

    def test_calculate_route_endpoint_returns_persisted_plan(self):
        with patch(
            "route_engine.services.RouteProviderClient",
            return_value=FakeRouteProviderClient(),
        ):
            response = self.client.post(
                reverse(
                    "trips:calculate-route",
                    kwargs={"trip_id": self.trip.pk},
                ),
                {},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(str(response.data["distance_miles"]), "2000.00")
        self.assertEqual(len(response.data["fuel_stops"]), 1)
        self.assertEqual(len(response.data["rest_stops"]), 1)
        self.assertEqual(len(response.data["overnight_stops"]), 1)

        route_response = self.client.get(
            reverse("trips:route", kwargs={"trip_id": self.trip.pk})
        )
        self.assertEqual(route_response.status_code, 200)
        self.assertEqual(route_response.data["provider"], "openrouteservice")


class LocationSearchApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        self.client.force_authenticate(self.user)

    def test_returns_worldwide_location_suggestions(self):
        expected = ["Tokyo, Japan", "Tokyo, Ontario, Canada"]
        with patch("route_engine.views.RouteProviderClient") as provider:
            provider.return_value.search_locations.return_value = expected
            response = self.client.get(
                reverse("route_engine:location-search"),
                {"q": "  Tokyo  "},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"results": expected})
        provider.return_value.search_locations.assert_called_once_with("Tokyo")

    def test_rejects_queries_shorter_than_two_characters(self):
        with patch("route_engine.views.RouteProviderClient") as provider:
            response = self.client.get(
                reverse("route_engine:location-search"),
                {"q": "T"},
            )

        self.assertEqual(response.status_code, 400)
        provider.assert_not_called()
