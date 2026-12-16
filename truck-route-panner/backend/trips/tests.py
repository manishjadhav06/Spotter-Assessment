from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import DriverProfile, User
from hos_engine.models import HosAnalysis
from route_engine.models import Route
from trips.models import Stop, Trip
from trips.serializers import TripReadSerializer, TripWriteSerializer


class TripModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            "dispatcher@example.com",
            "safe-password",
            name="Dispatch User",
            role=User.Role.DISPATCHER,
        )
        self.driver = DriverProfile.objects.create(
            user=User.objects.create_user(
                "driver@example.com",
                "safe-password",
                name="Casey Driver",
            )
        )

    def test_trip_persists_inputs_and_assigned_driver(self):
        trip = Trip.objects.create(
            created_by=self.user,
            driver=self.driver,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        trip.refresh_from_db()

        self.assertEqual(trip.driver, self.driver)
        self.assertEqual(trip.cycle_hours_used, Decimal("32.00"))
        self.assertEqual(trip.status, Trip.Status.DRAFT)

    def test_trip_stops_are_ordered_by_sequence(self):
        trip = Trip.objects.create(
            created_by=self.user,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        later_stop = Stop.objects.create(
            trip=trip,
            stop_type=Stop.Type.FUEL,
            sequence=2,
            address="Fuel stop",
        )
        earlier_stop = Stop.objects.create(
            trip=trip,
            stop_type=Stop.Type.PICKUP,
            sequence=1,
            address="Pickup",
        )

        self.assertEqual(
            list(trip.stops.all()),
            [earlier_stop, later_stop],
        )

    def test_trip_serializer_validates_cycle_hours_and_creates_trip(self):
        serializer = TripWriteSerializer(
            data={
                "current_location": "Chicago, IL",
                "pickup_location": "Dallas, TX",
                "dropoff_location": "Atlanta, GA",
                "cycle_hours_used": "32.00",
            }
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        trip = serializer.save(created_by=self.user)
        self.assertEqual(serializer.data["trip_id"], str(trip.pk))
        response_data = TripReadSerializer(trip).data

        self.assertEqual(response_data["id"], str(trip.pk))
        self.assertEqual(response_data["stops"], [])
        self.assertEqual(response_data["status"], Trip.Status.DRAFT)

    def test_trip_serializer_includes_route_and_hos_analysis(self):
        trip = Trip.objects.create(
            created_by=self.user,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        Route.objects.create(
            trip=trip,
            distance_miles="1230.00",
            duration_hours="21.00",
        )
        HosAnalysis.objects.create(
            trip=trip,
            cycle_hours_used="32.00",
            remaining_cycle_hours="38.00",
            remaining_driving_hours="11.00",
        )

        response_data = TripReadSerializer(trip).data

        self.assertEqual(response_data["route"]["distance_miles"], "1230.00")
        self.assertEqual(
            response_data["hos_analysis"]["remaining_cycle_hours"],
            "38.00",
        )

    def test_trip_serializer_rejects_cycle_hours_over_limit(self):
        serializer = TripWriteSerializer(
            data={
                "current_location": "Chicago, IL",
                "pickup_location": "Dallas, TX",
                "dropoff_location": "Atlanta, GA",
                "cycle_hours_used": "70.01",
            }
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("cycle_hours_used", serializer.errors)


class TripStatusApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            "status@example.com",
            "safe-password",
            name="Dispatch User",
            role=User.Role.DISPATCHER,
        )
        self.trip = Trip.objects.create(
            created_by=self.user,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        self.client.force_authenticate(self.user)

    def test_trip_status_can_be_changed_between_active_states(self):
        for status_value in (
            Trip.Status.PLANNED,
            Trip.Status.IN_PROGRESS,
            Trip.Status.COMPLETED,
        ):
            response = self.client.patch(
                reverse("trips:detail", kwargs={"trip_id": self.trip.pk}),
                {"status": status_value},
                format="json",
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["status"], status_value)
        self.trip.refresh_from_db()
        self.assertEqual(self.trip.status, Trip.Status.COMPLETED)

    def test_trip_status_rejects_unsupported_values(self):
        response = self.client.patch(
            reverse("trips:detail", kwargs={"trip_id": self.trip.pk}),
            {"status": Trip.Status.CANCELLED},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("status", response.data)
