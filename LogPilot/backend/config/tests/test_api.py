from datetime import date
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import DriverProfile, User
from hos_engine.models import HosAnalysis
from logs.models import DailyLog
from route_engine.models import Route
from trips.models import Stop, Trip


class AuthenticationApiTests(APITestCase):
    def test_registration_login_refresh_and_current_user(self):
        registration = self.client.post(
            reverse("accounts:register"),
            {
                "name": "Casey Driver",
                "email": "casey@example.com",
                "password": "RouteWise-Unique-95!",
            },
            format="json",
        )

        self.assertEqual(registration.status_code, 201)
        user = User.objects.get(email="casey@example.com")
        self.assertTrue(DriverProfile.objects.filter(user=user).exists())
        self.assertNotIn("password", registration.data)

        login = self.client.post(
            reverse("accounts:login"),
            {
                "email": "casey@example.com",
                "password": "RouteWise-Unique-95!",
            },
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("access", login.data)
        self.assertIn("refresh", login.data)

        refresh = self.client.post(
            reverse("accounts:refresh"),
            {"refresh": login.data["refresh"]},
            format="json",
        )
        self.assertEqual(refresh.status_code, 200)
        self.assertIn("access", refresh.data)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['access']}"
        )
        current_user = self.client.get(reverse("accounts:me"))
        self.assertEqual(current_user.status_code, 200)
        self.assertEqual(current_user.data["email"], "casey@example.com")

    def test_current_user_requires_authentication(self):
        response = self.client.get(reverse("accounts:me"))

        self.assertEqual(response.status_code, 401)


class DriverProfileApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        self.profile = DriverProfile.objects.create(user=self.user)
        self.client.force_authenticate(self.user)

    def test_driver_can_read_and_update_own_profile(self):
        profile = self.client.get(reverse("drivers:me"))
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["user"]["email"], self.user.email)

        updated = self.client.patch(
            reverse("drivers:me"),
            {"truck_number": "TR-18", "current_cycle_hours": "32.50"},
            format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["truck_number"], "TR-18")
        self.profile.refresh_from_db()
        self.assertEqual(
            self.profile.current_cycle_hours,
            Decimal("32.50"),
        )
        self.assertIsNotNone(self.profile.cycle_updated_at)


class TripApiTests(APITestCase):
    def setUp(self):
        self.driver_user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        self.driver = DriverProfile.objects.create(user=self.driver_user)
        self.trip_payload = {
            "current_location": "Chicago, IL",
            "pickup_location": "Dallas, TX",
            "dropoff_location": "Atlanta, GA",
            "cycle_hours_used": "32.00",
        }
        self.client.force_authenticate(self.driver_user)

    def test_driver_can_create_and_list_own_trip(self):
        created = self.client.post(
            reverse("trips:list-create"),
            self.trip_payload,
            format="json",
        )

        self.assertEqual(created.status_code, 201)
        self.assertIn("trip_id", created.data)
        trip = Trip.objects.get(pk=created.data["trip_id"])
        self.assertEqual(trip.created_by, self.driver_user)
        self.assertEqual(trip.driver, self.driver)

        listed = self.client.get(reverse("trips:list-create"))
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["count"], 1)

    def test_driver_cannot_view_another_users_trip(self):
        other_user = User.objects.create_user(
            "other@example.com",
            "safe-password",
            name="Other Driver",
        )
        other_driver = DriverProfile.objects.create(user=other_user)
        trip = Trip.objects.create(
            created_by=other_user,
            driver=other_driver,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )

        response = self.client.get(
            reverse("trips:detail", kwargs={"trip_id": trip.pk})
        )
        delete_response = self.client.delete(
            reverse("trips:detail", kwargs={"trip_id": trip.pk})
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(Trip.objects.filter(pk=trip.pk).exists())

    def test_driver_list_only_contains_trips_assigned_to_their_profile(self):
        dispatcher = User.objects.create_user(
            "dispatch@example.com",
            "safe-password",
            name="Dispatcher",
            role=User.Role.DISPATCHER,
        )
        other_user = User.objects.create_user(
            "other@example.com",
            "safe-password",
            name="Other Driver",
        )
        other_driver = DriverProfile.objects.create(user=other_user)
        own_trip = Trip.objects.create(
            created_by=dispatcher,
            driver=self.driver,
            **self.trip_payload,
        )
        Trip.objects.create(
            created_by=dispatcher,
            driver=other_driver,
            **self.trip_payload,
        )

        response = self.client.get(reverse("trips:list-create"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["id"],
            str(own_trip.pk),
        )

    def test_driver_can_delete_trip_and_cascade_related_records(self):
        trip = Trip.objects.create(
            created_by=self.driver_user,
            driver=self.driver,
            **self.trip_payload,
        )
        Route.objects.create(trip=trip)
        HosAnalysis.objects.create(
            trip=trip,
            cycle_hours_used="32.00",
            remaining_cycle_hours="38.00",
        )
        DailyLog.objects.create(
            trip=trip,
            driver=self.driver,
            log_date=date(2025, 1, 15),
        )
        Stop.objects.create(
            trip=trip,
            stop_type=Stop.Type.FUEL,
            sequence=1,
        )

        response = self.client.delete(
            reverse("trips:detail", kwargs={"trip_id": trip.pk})
        )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Trip.objects.filter(pk=trip.pk).exists())
        self.assertFalse(Route.objects.filter(trip_id=trip.pk).exists())
        self.assertFalse(HosAnalysis.objects.filter(trip_id=trip.pk).exists())
        self.assertFalse(DailyLog.objects.filter(trip_id=trip.pk).exists())
        self.assertFalse(Stop.objects.filter(trip_id=trip.pk).exists())

    def test_driver_cannot_assign_trip_to_another_driver(self):
        other_user = User.objects.create_user(
            "other@example.com",
            "safe-password",
            name="Other Driver",
        )
        other_profile = DriverProfile.objects.create(user=other_user)
        response = self.client.post(
            reverse("trips:list-create"),
            {
                **self.trip_payload,
                "driver": other_profile.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("driver", response.data)

    def test_route_requires_provider_key_and_hos_requires_calculated_route(self):
        trip = Trip.objects.create(
            created_by=self.driver_user,
            driver=self.driver,
            **self.trip_payload,
        )

        route_response = self.client.post(
            reverse(
                "trips:calculate-route",
                kwargs={"trip_id": trip.pk},
            ),
            {},
            format="json",
        )
        hos_response = self.client.post(
            reverse("trips:hos-analysis", kwargs={"trip_id": trip.pk}),
            {},
            format="json",
        )

        self.assertEqual(route_response.status_code, 503)
        self.assertEqual(hos_response.status_code, 409)

    def test_hos_endpoint_persists_the_calculated_plan(self):
        trip = Trip.objects.create(
            created_by=self.driver_user,
            driver=self.driver,
            **self.trip_payload,
        )
        Route.objects.create(
            trip=trip,
            distance_miles="500.00",
            duration_hours="8.50",
            calculated_at=timezone.now(),
        )

        response = self.client.post(
            reverse("trips:hos-analysis", kwargs={"trip_id": trip.pk}),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_compliant"])
        self.assertEqual(response.data["required_break_count"], 1)
        self.assertEqual(response.data["remaining_hours"], "2.50")
        self.assertTrue(
            HosAnalysis.objects.filter(
                trip=trip,
                required_break_count=1,
            ).exists()
        )


class ReportingAndLogApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        self.driver = DriverProfile.objects.create(user=self.user)
        self.trip = Trip.objects.create(
            created_by=self.user,
            driver=self.driver,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        self.client.force_authenticate(self.user)

    def test_dashboard_returns_scoped_summary_metrics(self):
        Route.objects.create(
            trip=self.trip,
            distance_miles="1230.00",
            duration_hours="21.00",
        )
        HosAnalysis.objects.create(
            trip=self.trip,
            cycle_hours_used="32.00",
            remaining_cycle_hours="38.00",
            remaining_driving_hours="11.00",
            is_compliant=True,
        )

        response = self.client.get(reverse("reports:dashboard-summary"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["trips"], 1)
        self.assertEqual(response.data["drivers"], 1)
        self.assertEqual(response.data["miles"], 1230.0)
        self.assertEqual(response.data["compliance_score"], 100)

    def test_logs_are_listed_and_generation_requires_a_calculated_route(self):
        daily_log = DailyLog.objects.create(
            trip=self.trip,
            driver=self.driver,
            log_date=date(2025, 1, 15),
        )

        listed = self.client.get(
            reverse("trips:logs", kwargs={"trip_id": self.trip.pk})
        )
        generate = self.client.post(
            reverse(
                "trips:generate-logs",
                kwargs={"trip_id": self.trip.pk},
            ),
            {},
            format="json",
        )
        detail = self.client.get(
            reverse("logs:detail", kwargs={"log_id": daily_log.pk})
        )

        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 1)
        self.assertEqual(generate.status_code, 409)
        self.assertEqual(detail.status_code, 200)

    def test_driver_cannot_access_another_drivers_logs(self):
        dispatcher = User.objects.create_user(
            "dispatch@example.com",
            "safe-password",
            name="Dispatcher",
            role=User.Role.DISPATCHER,
        )
        other_user = User.objects.create_user(
            "other@example.com",
            "safe-password",
            name="Other Driver",
        )
        other_driver = DriverProfile.objects.create(user=other_user)
        other_trip = Trip.objects.create(
            created_by=dispatcher,
            driver=other_driver,
            current_location="Boston, MA",
            pickup_location="New York, NY",
            dropoff_location="Philadelphia, PA",
            cycle_hours_used="20.00",
        )
        other_log = DailyLog.objects.create(
            trip=other_trip,
            driver=other_driver,
            log_date=date(2025, 1, 15),
        )

        listed = self.client.get(
            reverse("trips:logs", kwargs={"trip_id": other_trip.pk})
        )
        detail = self.client.get(
            reverse("logs:detail", kwargs={"log_id": other_log.pk})
        )

        self.assertEqual(listed.status_code, 404)
        self.assertEqual(detail.status_code, 404)

    def test_admin_endpoints_require_admin_role(self):
        response = self.client.get(reverse("admin_api:users"))

        self.assertEqual(response.status_code, 403)

        admin = User.objects.create_user(
            "admin@example.com",
            "safe-password",
            name="System Admin",
            role=User.Role.ADMIN,
        )
        admin_driver = DriverProfile.objects.create(user=admin)
        admin_trip = Trip.objects.create(
            created_by=admin,
            driver=admin_driver,
            current_location="Seattle, WA",
            pickup_location="Portland, OR",
            dropoff_location="San Francisco, CA",
            cycle_hours_used="15.00",
        )
        self.client.force_authenticate(admin)
        users = self.client.get(reverse("admin_api:users"))
        drivers = self.client.get(reverse("admin_api:drivers"))
        trips = self.client.get(reverse("admin_api:trips"))
        reports = self.client.get(reverse("reports:trips"))
        driver_reports = self.client.get(reverse("reports:drivers"))
        dashboard = self.client.get(reverse("reports:dashboard-summary"))

        self.assertEqual(users.status_code, 200)
        self.assertEqual(users.data["count"], 1)
        self.assertEqual(users.data["results"][0]["id"], admin.id)
        self.assertEqual(drivers.data["count"], 1)
        self.assertEqual(drivers.data["results"][0]["id"], admin_driver.pk)
        self.assertEqual(trips.data["count"], 1)
        self.assertEqual(trips.data["results"][0]["id"], str(admin_trip.pk))
        self.assertEqual(reports.data["count"], 1)
        self.assertEqual(reports.data["results"][0]["id"], str(admin_trip.pk))
        self.assertEqual(driver_reports.data["count"], 1)
        self.assertEqual(
            driver_reports.data["results"][0]["id"],
            admin_driver.pk,
        )
        self.assertEqual(dashboard.data["trips"], 1)
        self.assertEqual(dashboard.data["drivers"], 1)
