from decimal import Decimal

from django.test import TestCase

from accounts.models import DriverProfile, User
from accounts.serializers import DriverProfileSerializer, RegisterSerializer


class UserModelTests(TestCase):
    def test_user_authenticates_by_normalized_email(self):
        user = User.objects.create_user(
            "driver@EXAMPLE.COM",
            "safe-password",
            name="Casey Driver",
        )

        self.assertEqual(user.email, "driver@example.com")
        self.assertEqual(user.USERNAME_FIELD, "email")
        self.assertTrue(user.check_password("safe-password"))
        self.assertEqual(user.role, User.Role.DRIVER)

    def test_driver_profile_stores_cycle_hours(self):
        user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        profile = DriverProfile.objects.create(
            user=user,
            current_cycle_hours="32.50",
            truck_number="T-12",
        )
        profile.refresh_from_db()

        self.assertEqual(profile.current_cycle_hours, Decimal("32.50"))
        self.assertEqual(user.driver_profile, profile)

    def test_registration_creates_driver_and_does_not_accept_role(self):
        serializer = RegisterSerializer(
            data={
                "name": "Jordan Driver",
                "email": "jordan@example.com",
                "password": "RouteWise-Unique-95!",
                "role": User.Role.ADMIN,
            }
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        user = serializer.save()

        self.assertEqual(user.role, User.Role.DRIVER)
        self.assertTrue(user.check_password("RouteWise-Unique-95!"))

    def test_driver_profile_serializer_keeps_user_read_only(self):
        user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        profile = DriverProfile.objects.create(user=user)
        serializer = DriverProfileSerializer(
            profile,
            data={
                "truck_number": "T-12",
                "user": {
                    "email": "attacker@example.com",
                    "role": User.Role.ADMIN,
                },
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated_profile = serializer.save()

        self.assertEqual(updated_profile.user, user)
        self.assertEqual(updated_profile.truck_number, "T-12")

    def test_driver_profile_saves_home_terminal_schedule_preferences(self):
        user = User.objects.create_user(
            "schedule@example.com",
            "safe-password",
            name="Casey Driver",
        )
        profile = DriverProfile.objects.create(user=user)
        serializer = DriverProfileSerializer(
            profile,
            data={
                "home_terminal_timezone": "America/New_York",
                "hos_day_start": "05:30",
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        updated_profile = serializer.save()

        self.assertEqual(
            updated_profile.home_terminal_timezone,
            "America/New_York",
        )
        self.assertEqual(updated_profile.hos_day_start.isoformat(), "05:30:00")

    def test_driver_profile_saves_carrier_address(self):
        user = User.objects.create_user(
            "carrier@example.com",
            "safe-password",
            name="Casey Driver",
        )
        serializer = DriverProfileSerializer(
            DriverProfile.objects.create(user=user),
            data={"carrier_address": "123 Carrier Ave, Chicago, IL"},
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        profile = serializer.save()

        self.assertEqual(
            profile.carrier_address,
            "123 Carrier Ave, Chicago, IL",
        )

    def test_driver_profile_rejects_unknown_home_terminal_timezone(self):
        user = User.objects.create_user(
            "timezone@example.com",
            "safe-password",
            name="Casey Driver",
        )
        serializer = DriverProfileSerializer(
            DriverProfile.objects.create(user=user),
            data={"home_terminal_timezone": "Not/A-Timezone"},
            partial=True,
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("home_terminal_timezone", serializer.errors)
