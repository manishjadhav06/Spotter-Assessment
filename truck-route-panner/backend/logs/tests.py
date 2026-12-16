from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import DriverProfile, User
from hos_engine.engine import plan_trip_hos
from hos_engine.models import HosAnalysis
from hos_engine.services import calculate_trip_hos
from logs.models import DailyLog, DutyEvent, LogExport
from logs.rendering import render_daily_log_svg
from logs.serializers import DailyLogSerializer
from logs.services import (
    LogsNotReadyError,
    _event_location,
    generate_trip_logs,
)
from route_engine.models import Route
from trips.models import Stop, Trip


class DutyEventModelTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(
            "driver@example.com",
            "safe-password",
            name="Casey Driver",
        )
        trip = Trip.objects.create(
            created_by=user,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )
        self.daily_log = DailyLog.objects.create(
            trip=trip,
            log_date=date(2025, 1, 15),
            driver_name="Casey Driver",
        )

    def test_duty_event_requires_end_after_start(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DutyEvent.objects.create(
                    daily_log=self.daily_log,
                    sequence=1,
                    status=DutyEvent.Status.DRIVING,
                    start_at=datetime(2025, 1, 15, 8, tzinfo=timezone.utc),
                    end_at=datetime(2025, 1, 15, 8, tzinfo=timezone.utc),
                )

    def test_daily_log_serializer_includes_events_and_exports(self):
        event = DutyEvent.objects.create(
            daily_log=self.daily_log,
            sequence=1,
            status=DutyEvent.Status.DRIVING,
            start_at=datetime(2025, 1, 15, 8, tzinfo=timezone.utc),
            end_at=datetime(2025, 1, 15, 12, tzinfo=timezone.utc),
        )
        export = LogExport.objects.create(
            daily_log=self.daily_log,
            format=LogExport.Format.PDF,
        )

        response_data = DailyLogSerializer(self.daily_log).data

        self.assertEqual(response_data["duty_events"][0]["id"], event.pk)
        self.assertEqual(response_data["exports"][0]["id"], export.pk)
        self.assertEqual(response_data["exports"][0]["format"], "pdf")


def create_planned_trip(
    departure_at,
    *,
    driver_name="Casey Driver",
    timezone_name="UTC",
):
    user_number = User.objects.count()
    user = User.objects.create_user(
        f"driver{user_number}@example.com",
        "safe-password",
        name=driver_name,
    )
    driver = DriverProfile.objects.create(
        user=user,
        truck_number="TRK-17",
        trailer_number="TRL-22",
        carrier_name="RouteWise Transport",
        current_cycle_hours="32.00",
    )
    trip = Trip.objects.create(
        created_by=user,
        driver=driver,
        current_location="Chicago, IL",
        pickup_location="Dallas, TX",
        dropoff_location="Atlanta, GA",
        cycle_hours_used="32.00",
    )
    segments = [
        {
            "distance_meters": 700 * 1609.344,
            "duration_seconds": 7 * 3600,
        },
        {
            "distance_meters": 500 * 1609.344,
            "duration_seconds": 5 * 3600,
        },
    ]
    Route.objects.create(
        trip=trip,
        distance_miles="1200.00",
        duration_hours="12.00",
        estimated_departure_at=departure_at,
        estimated_arrival_at=departure_at + timedelta(hours=24.5),
        schedule_timezone=timezone_name,
        provider_response={"segments": segments},
        calculated_at=departure_at,
    )
    plan = plan_trip_hos(
        driving_hours="12.00",
        driving_segments=["7.00", "5.00"],
        cycle_hours_used="32.00",
    )
    HosAnalysis.objects.create(trip=trip, **plan)
    return trip


class LogGenerationTests(TestCase):
    def setUp(self):
        self.departure_at = datetime(
            2026,
            1,
            15,
            20,
            tzinfo=timezone.utc,
        )
        self.trip = create_planned_trip(self.departure_at)

    def test_generates_full_daily_logs_and_allocates_trip_miles(self):
        logs = generate_trip_logs(self.trip)

        self.assertEqual(len(logs), 2)
        self.assertEqual(
            [log.log_date for log in logs],
            [date(2026, 1, 15), date(2026, 1, 16)],
        )
        self.assertEqual(
            sum((log.total_miles for log in logs), start=Decimal("0")),
            Decimal("1200.00"),
        )
        self.assertEqual(
            sum(
                (log.total_drive_hours for log in logs),
                start=Decimal("0"),
            ),
            Decimal("12.00"),
        )
        self.assertEqual(
            sum(
                (log.total_sleeper_hours for log in logs),
                start=Decimal("0"),
            ),
            Decimal("10.00"),
        )

        for log in logs:
            log.full_clean()
            day_start = datetime.combine(
                log.log_date,
                log.day_start,
                tzinfo=ZoneInfo("UTC"),
            )
            next_day_start = datetime.combine(
                log.log_date + timedelta(days=1),
                log.day_start,
                tzinfo=ZoneInfo("UTC"),
            )
            events = list(log.duty_events.all())
            self.assertEqual(events[0].start_at, day_start)
            self.assertEqual(events[-1].end_at, next_day_start)
            self.assertEqual(
                sum(
                    (
                        log.total_drive_hours,
                        log.total_on_duty_hours,
                        log.total_off_duty_hours,
                        log.total_sleeper_hours,
                    ),
                    start=Decimal("0"),
                ),
                Decimal("24.00"),
            )

    def test_generated_logs_snapshot_carrier_and_shipment_details(self):
        self.trip.driver.carrier_address = "123 Carrier Ave, Chicago, IL"
        self.trip.driver.save(update_fields=["carrier_address"])
        self.trip.shipping_document_numbers = "BOL-12345"
        self.trip.shipper_commodity = "Acme Foods - frozen produce"
        self.trip.save(
            update_fields=[
                "shipping_document_numbers",
                "shipper_commodity",
            ]
        )

        daily_log = generate_trip_logs(self.trip)[0]
        svg = render_daily_log_svg(daily_log)

        self.assertEqual(
            daily_log.carrier_address,
            "123 Carrier Ave, Chicago, IL",
        )
        self.assertEqual(daily_log.shipping_document_numbers, "BOL-12345")
        self.assertEqual(
            daily_log.shipper_commodity,
            "Acme Foods - frozen produce",
        )
        self.assertIn("123 Carrier Ave, Chicago, IL", svg)
        self.assertIn("BOL-12345", svg)
        self.assertIn("Acme Foods - frozen produce", svg)

    def test_generation_is_idempotent_for_the_same_trip_plan(self):
        first_run = generate_trip_logs(self.trip)
        first_ids = [log.pk for log in first_run]

        second_run = generate_trip_logs(self.trip)

        self.assertEqual([log.pk for log in second_run], first_ids)
        self.assertEqual(DailyLog.objects.filter(trip=self.trip).count(), 2)
        self.assertEqual(
            DutyEvent.objects.filter(daily_log__trip=self.trip).count(),
            sum(log.duty_events.count() for log in second_run),
        )

    def test_logs_respect_daylight_saving_day_length(self):
        trip = create_planned_trip(
            datetime(2026, 10, 31, 20, tzinfo=timezone.utc),
            timezone_name="America/New_York",
        )

        logs = generate_trip_logs(
            trip,
            timezone_name="America/New_York",
        )
        fall_back_log = next(
            log for log in logs if log.log_date == date(2026, 10, 31)
        )

        total_hours = sum(
            (
                fall_back_log.total_off_duty_hours,
                fall_back_log.total_drive_hours,
                fall_back_log.total_on_duty_hours,
                fall_back_log.total_sleeper_hours,
            ),
            start=Decimal("0"),
        )
        self.assertEqual(total_hours, Decimal("25.00"))
        fall_back_log.full_clean()
        svg = render_daily_log_svg(fall_back_log)
        elements = list(ElementTree.fromstring(svg).iter())
        hour_labels = [
            element.text
            for element in elements
            if element.attrib.get("class") == "muted hour-label"
        ]
        quarter_hour_lines = [
            element
            for element in elements
            if element.attrib.get("class") == "minor-grid"
        ]
        self.assertEqual(len(hour_labels), 25)
        self.assertIn("01 EDT", hour_labels)
        self.assertIn("01 EST", hour_labels)
        self.assertEqual(len(quarter_hour_lines), 75)

        spring_trip = create_planned_trip(
            datetime(2026, 3, 7, 20, tzinfo=timezone.utc),
            timezone_name="America/New_York",
        )
        spring_log = next(
            log
            for log in generate_trip_logs(
                spring_trip,
                timezone_name="America/New_York",
            )
            if log.log_date == date(2026, 3, 7)
        )
        spring_svg = render_daily_log_svg(spring_log)
        spring_elements = list(ElementTree.fromstring(spring_svg).iter())
        spring_hour_labels = [
            element.text
            for element in spring_elements
            if element.attrib.get("class") == "muted hour-label"
        ]
        spring_quarter_hour_lines = [
            element
            for element in spring_elements
            if element.attrib.get("class") == "minor-grid"
        ]
        self.assertEqual(len(spring_hour_labels), 23)
        self.assertIn("01 EST", spring_hour_labels)
        self.assertIn("03 EDT", spring_hour_labels)
        self.assertEqual(len(spring_quarter_hour_lines), 69)

    def test_schedule_remainder_ends_at_home_terminal_boundary_across_dst(self):
        route = self.trip.route
        route.schedule_start_at = datetime(
            2026,
            10,
            31,
            9,
            30,
            tzinfo=timezone.utc,
        )
        route.schedule_timezone = "America/New_York"
        route.schedule_day_start = time(5, 30)
        route.estimated_departure_at = route.schedule_start_at + timedelta(
            hours=10.5
        )
        route.duration_hours = Decimal("1.00")
        route.distance_miles = Decimal("0.00")
        route.provider_response = {}
        route.save()

        analysis = calculate_trip_hos(self.trip, route=route)
        remainder = next(
            event
            for event in analysis.schedule
            if event["activity"] == "off_duty_remainder"
        )
        logs = generate_trip_logs(self.trip)

        self.assertEqual(remainder["duration_hours"], 11.5)
        self.assertEqual(analysis.total_elapsed_hours, Decimal("25"))
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0].log_date, date(2026, 10, 31))
        self.assertEqual(logs[0].total_off_duty_hours, Decimal("21.50"))
        self.assertEqual(
            sum(
                (
                    logs[0].total_off_duty_hours,
                    logs[0].total_drive_hours,
                    logs[0].total_on_duty_hours,
                    logs[0].total_sleeper_hours,
                ),
                start=Decimal("0"),
            ),
            Decimal("25.00"),
        )

    def test_splits_continuous_daily_rest_at_the_configured_log_day_start(self):
        route = self.trip.route
        route.schedule_start_at = datetime(
            2026,
            1,
            15,
            5,
            30,
            tzinfo=timezone.utc,
        )
        route.schedule_day_start = time(5, 30)
        route.estimated_departure_at = route.schedule_start_at + timedelta(
            hours=11.46
        )
        route.save(
            update_fields=[
                "schedule_start_at",
                "schedule_day_start",
                "estimated_departure_at",
                "updated_at",
            ]
        )
        plan = plan_trip_hos(
            driving_hours="19.00",
            driving_segments=["6.31", "12.69"],
            cycle_hours_used="32.00",
            initial_off_duty_hours="10.96",
            pre_trip_inspection_hours="0.50",
            include_day_end_off_duty=True,
        )
        HosAnalysis.objects.update_or_create(
            trip=self.trip,
            defaults=plan,
        )

        logs = generate_trip_logs(self.trip)

        first_log, second_log = logs
        self.assertEqual(first_log.day_start, time(5, 30))
        self.assertEqual(first_log.total_sleeper_hours, Decimal("0.04"))
        self.assertEqual(second_log.total_sleeper_hours, Decimal("9.96"))

    def test_generation_requires_a_calculated_route(self):
        trip = Trip.objects.create(
            created_by=self.trip.created_by,
            current_location="Chicago, IL",
            pickup_location="Dallas, TX",
            dropoff_location="Atlanta, GA",
            cycle_hours_used="32.00",
        )

        with self.assertRaises(LogsNotReadyError):
            generate_trip_logs(trip)

    def test_svg_renderer_returns_safe_valid_svg(self):
        self.trip.driver.user.name = "<script>alert(1)</script>"
        self.trip.driver.user.save(update_fields=["name"])
        daily_log = generate_trip_logs(self.trip)[0]

        svg = render_daily_log_svg(daily_log)
        parsed_svg = ElementTree.fromstring(svg)

        self.assertEqual(
            parsed_svg.tag,
            "{http://www.w3.org/2000/svg}svg",
        )
        self.assertIn("&lt;script&gt;", svg)
        self.assertNotIn("<script>", svg)
        self.assertIn("DRIVING", svg)

    def test_svg_grid_matches_fmcsa_completed_grid_example(self):
        log_date = date(2025, 1, 15)
        day_start = datetime.combine(
            log_date,
            time.min,
            tzinfo=timezone.utc,
        )
        daily_log = DailyLog.objects.create(
            trip=self.trip,
            log_date=log_date,
            timezone_name="UTC",
            day_start=time.min,
            driver_name="John Doe",
            carrier_name="Example Carrier",
            total_miles="350.00",
            total_drive_hours="7.75",
            total_on_duty_hours="4.50",
            total_off_duty_hours="10.00",
            total_sleeper_hours="1.75",
        )
        sample_events = (
            (DutyEvent.Status.OFF_DUTY, 0, 6, ""),
            (DutyEvent.Status.ON_DUTY, 6, 7.5, "Richmond, VA"),
            (DutyEvent.Status.DRIVING, 7.5, 9, "En route to Fredericksburg"),
            (DutyEvent.Status.ON_DUTY, 9, 9.5, "Fredericksburg, VA"),
            (DutyEvent.Status.DRIVING, 9.5, 12, "En route to Baltimore"),
            (DutyEvent.Status.OFF_DUTY, 12, 13, "Baltimore, MD"),
            (DutyEvent.Status.DRIVING, 13, 15, "En route to Philadelphia"),
            (DutyEvent.Status.ON_DUTY, 15, 15.5, "Philadelphia, PA"),
            (DutyEvent.Status.DRIVING, 15.5, 16, "En route to Cherry Hill"),
            (DutyEvent.Status.SLEEPER, 16, 17.75, "Cherry Hill, NJ"),
            (DutyEvent.Status.DRIVING, 17.75, 19, "En route to Newark"),
            (DutyEvent.Status.ON_DUTY, 19, 21, "Newark, NJ"),
            (DutyEvent.Status.OFF_DUTY, 21, 24, ""),
        )
        DutyEvent.objects.bulk_create(
            [
                DutyEvent(
                    daily_log=daily_log,
                    sequence=sequence,
                    status=status_value,
                    start_at=day_start + timedelta(hours=start_hour),
                    end_at=day_start + timedelta(hours=end_hour),
                    location=location,
                )
                for sequence, (
                    status_value,
                    start_hour,
                    end_hour,
                    location,
                ) in enumerate(sample_events, start=1)
            ]
        )

        svg = render_daily_log_svg(daily_log)
        parsed_svg = ElementTree.fromstring(svg)
        elements = list(parsed_svg.iter())
        hour_labels = [
            element.text
            for element in elements
            if element.attrib.get("class") == "muted hour-label"
        ]
        quarter_hour_lines = [
            element
            for element in elements
            if element.attrib.get("class") == "minor-grid"
        ]
        totals = [
            element.text
            for element in elements
            if element.attrib.get("class") == "status-total"
        ]
        remarks = [
            element.text
            for element in elements
            if element.attrib.get("class") == "remark-label"
        ]
        duty_path = next(
            element.attrib["d"]
            for element in elements
            if element.tag.endswith("path")
            and element.attrib.get("class") == "duty"
        )

        self.assertEqual(len(hour_labels), 24)
        self.assertEqual(hour_labels[0], "Midnight")
        self.assertEqual(hour_labels[12], "Noon")
        self.assertEqual(hour_labels[-1], "23")
        self.assertEqual(len(quarter_hour_lines), 72)
        self.assertEqual(
            totals,
            ["10.00", "1.75", "7.75", "4.50", "24.00"],
        )
        self.assertIn("12.25", svg)
        self.assertEqual(
            remarks,
            [
                "Richmond, VA",
                "Fredericksburg, VA",
                "Baltimore, MD",
                "Philadelphia, PA",
                "Cherry Hill, NJ",
                "Newark, NJ",
            ],
        )
        self.assertIn(
            "L 420.00 254.00 L 420.00 398.00",
            duty_path,
        )
        self.assertIn("Shipping documents", svg)
        self.assertIn("70-hour / 8-day cycle recap", svg)

    def test_pre_trip_after_daily_rest_uses_rest_stop_location(self):
        rest_departure = datetime(2026, 1, 16, 15, tzinfo=timezone.utc)
        rest_stop = Stop.objects.create(
            trip=self.trip,
            stop_type=Stop.Type.OVERNIGHT,
            sequence=1,
            name="Daily rest",
            address="Charlotte, NC",
            arrival_at=rest_departure - timedelta(hours=10),
            departure_at=rest_departure,
        )

        location = _event_location(
            {
                "activity": "pre_trip_inspection",
                "start_at": rest_departure,
            },
            self.trip,
            [rest_stop],
        )

        self.assertEqual(location, "Charlotte, NC")


class LogGenerationApiTests(APITestCase):
    def setUp(self):
        self.trip = create_planned_trip(
            datetime(2026, 1, 15, 20, tzinfo=timezone.utc),
        )
        self.client.force_authenticate(self.trip.created_by)

    def test_generate_and_preview_logs(self):
        response = self.client.post(
            reverse(
                "trips:generate-logs",
                kwargs={"trip_id": self.trip.pk},
            ),
            {"timezone_name": "UTC"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["summary"]["day_count"], 2)
        self.assertEqual(
            str(response.data["summary"]["total_miles"]),
            "1200.00",
        )
        log_id = response.data["logs"][0]["id"]
        preview = self.client.get(reverse("logs:svg", kwargs={"log_id": log_id}))

        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview["Content-Type"], "image/svg+xml; charset=utf-8")
        self.assertIn(b"<svg", preview.content)

    def test_missing_duty_event_location_can_be_filled(self):
        daily_log = DailyLog.objects.create(
            trip=self.trip,
            log_date=date(2026, 1, 15),
        )
        DutyEvent.objects.create(
            daily_log=daily_log,
            sequence=1,
            status=DutyEvent.Status.OFF_DUTY,
            start_at=datetime(2026, 1, 15, 8, tzinfo=timezone.utc),
            end_at=datetime(2026, 1, 15, 8, 30, tzinfo=timezone.utc),
        )
        event = DutyEvent.objects.create(
            daily_log=daily_log,
            sequence=2,
            status=DutyEvent.Status.ON_DUTY,
            start_at=datetime(2026, 1, 15, 8, 30, tzinfo=timezone.utc),
            end_at=datetime(2026, 1, 15, 9, tzinfo=timezone.utc),
        )

        response = self.client.patch(
            reverse(
                "logs:event-location",
                kwargs={"log_id": daily_log.pk, "event_id": event.pk},
            ),
            {"location": "Richmond, VA"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        event.refresh_from_db()
        self.assertEqual(event.location, "Richmond, VA")
        self.assertTrue(event.location_is_manual)
        preview = self.client.get(
            reverse("logs:svg", kwargs={"log_id": daily_log.pk})
        )
        self.assertIn(b"Richmond, VA", preview.content)

    def test_manual_duty_event_location_survives_log_regeneration(self):
        logs = generate_trip_logs(self.trip)
        event = logs[0].duty_events.first()
        log_id = event.daily_log_id
        sequence = event.sequence
        location = "Richmond, VA"

        response = self.client.patch(
            reverse(
                "logs:event-location",
                kwargs={
                    "log_id": log_id,
                    "event_id": event.pk,
                },
            ),
            {"location": location},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        generate_trip_logs(self.trip)

        event = DutyEvent.objects.get(daily_log_id=log_id, sequence=sequence)
        self.assertEqual(event.location, location)
        self.assertTrue(event.location_is_manual)

    def test_generate_rejects_an_unknown_timezone(self):
        response = self.client.post(
            reverse(
                "trips:generate-logs",
                kwargs={"trip_id": self.trip.pk},
            ),
            {"timezone_name": "Not/A-Timezone"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_generate_rejects_timezone_different_from_route_snapshot(self):
        response = self.client.post(
            reverse(
                "trips:generate-logs",
                kwargs={"trip_id": self.trip.pk},
            ),
            {"timezone_name": "America/Chicago"},
            format="json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("home-terminal timezone", response.data["detail"])
