from decimal import Decimal

from django.test import SimpleTestCase

from hos_engine.engine import HosPlanningError, plan_trip_hos


class HosPlanningTests(SimpleTestCase):
    def test_inserts_a_break_after_eight_driving_hours(self):
        plan = plan_trip_hos(
            driving_hours="8.50",
            cycle_hours_used="10.00",
        )

        breaks = [
            event
            for event in plan["schedule"]
            if event["activity"] == "rest_break"
        ]
        self.assertEqual(len(breaks), 1)
        self.assertEqual(breaks[0]["duration_hours"], 0.5)
        self.assertEqual(plan["planned_driving_hours"], Decimal("8.50"))
        self.assertTrue(plan["is_compliant"])

    def test_uses_ten_hour_rest_when_the_eleven_hour_limit_is_reached(self):
        plan = plan_trip_hos(
            driving_hours="12.00",
            cycle_hours_used="0.00",
        )

        rests = [
            event
            for event in plan["schedule"]
            if event["activity"] == "overnight_rest"
        ]
        self.assertEqual(len(rests), 1)
        self.assertEqual(rests[0]["duration_hours"], 10)
        self.assertEqual(plan["required_overnight_rest_count"], 1)

    def test_14_hour_window_requires_rest_before_more_driving(self):
        plan = plan_trip_hos(
            driving_hours="1.00",
            cycle_hours_used="13.00",
            current_shift_driving_hours="2.00",
            current_duty_window_hours="13.00",
            driving_hours_since_break="2.00",
        )

        schedule = plan["schedule"]
        rest_index = next(
            index
            for index, event in enumerate(schedule)
            if event["activity"] == "overnight_rest"
        )
        first_drive_index = next(
            index
            for index, event in enumerate(schedule)
            if event["activity"] == "driving"
        )
        self.assertLess(rest_index, first_drive_index)

    def test_34_hour_restart_resets_cycle_hours_when_needed(self):
        plan = plan_trip_hos(
            driving_hours="1.00",
            cycle_hours_used="69.50",
        )

        restart = [
            event
            for event in plan["schedule"]
            if event["activity"] == "cycle_restart"
        ]
        self.assertEqual(len(restart), 1)
        self.assertEqual(restart[0]["duration_hours"], 34)
        self.assertEqual(plan["cycle_restart_count"], 1)
        self.assertEqual(plan["remaining_cycle_hours"], Decimal("67.50"))

    def test_exactly_eight_driving_hours_needs_no_break_if_trip_ends(self):
        plan = plan_trip_hos(
            driving_hours="8.00",
            cycle_hours_used="0.00",
        )

        self.assertEqual(plan["required_break_count"], 0)

    def test_rejects_cycle_values_outside_the_regulatory_range(self):
        with self.assertRaises(HosPlanningError):
            plan_trip_hos(
                driving_hours="1.00",
                cycle_hours_used="70.01",
            )

    def test_requires_cycle_restart_if_disabled_at_the_limit(self):
        with self.assertRaises(HosPlanningError):
            plan_trip_hos(
                driving_hours="1.00",
                cycle_hours_used="70.00",
                allow_34_hour_restart=False,
            )

    def test_adds_pretrip_fuel_and_off_duty_activities(self):
        plan = plan_trip_hos(
            driving_hours="10.00",
            driving_segments=["6.31", "3.69"],
            cycle_hours_used="0.00",
            initial_off_duty_hours="10.96",
            pre_trip_inspection_hours="0.50",
            fuel_stop_driving_hours=["9.00"],
            include_day_end_off_duty=True,
        )

        activities = [event["activity"] for event in plan["schedule"]]
        self.assertEqual(
            activities[:3],
            ["off_duty_prior", "pre_trip_inspection", "driving"],
        )
        self.assertIn("pickup", activities)
        self.assertIn("rest_break", activities)
        self.assertIn("fuel_stop", activities)
        self.assertEqual(activities[-2:], ["dropoff", "off_duty_remainder"])
        fuel_stop = next(
            event for event in plan["schedule"]
            if event["activity"] == "fuel_stop"
        )
        self.assertEqual(fuel_stop["duration_hours"], 0.5)
        self.assertEqual(fuel_stop["duty_status"], "on_duty")

    def test_daily_rest_is_one_continuous_sleeper_activity(self):
        plan = plan_trip_hos(
            driving_hours="19.00",
            driving_segments=["6.31", "12.69"],
            cycle_hours_used="0.00",
            initial_off_duty_hours="10.96",
            pre_trip_inspection_hours="0.50",
            include_day_end_off_duty=True,
        )

        rest = next(
            event
            for event in plan["schedule"]
            if event["activity"] == "overnight_rest"
        )
        self.assertEqual(rest["start_hour"], 23.96)
        self.assertEqual(rest["end_hour"], 33.96)
        self.assertEqual(rest["duty_status"], "sleeper")
        self.assertEqual(plan["schedule"][-1]["activity"], "off_duty_remainder")

    def test_plans_sample_multiday_schedule_with_fuel_and_daily_pretrips(self):
        plan = plan_trip_hos(
            driving_hours="27.61",
            driving_segments=["6.31", "21.30"],
            cycle_hours_used="0.00",
            initial_off_duty_hours="10.96",
            pre_trip_inspection_hours="0.50",
            fuel_stop_driving_hours=["19.31"],
            include_day_end_off_duty=True,
        )

        activities = [event["activity"] for event in plan["schedule"]]
        self.assertEqual(
            activities,
            [
                "off_duty_prior",
                "pre_trip_inspection",
                "driving",
                "pickup",
                "driving",
                "rest_break",
                "driving",
                "overnight_rest",
                "pre_trip_inspection",
                "driving",
                "rest_break",
                "driving",
                "fuel_stop",
                "driving",
                "overnight_rest",
                "pre_trip_inspection",
                "driving",
                "dropoff",
                "off_duty_remainder",
            ],
        )
        self.assertEqual(
            [
                event["start_hour"]
                for event in plan["schedule"]
                if event["activity"] == "overnight_rest"
            ],
            [23.96, 46.46],
        )
        self.assertEqual(
            [
                event["duration_hours"]
                for event in plan["schedule"]
                if event["activity"] == "pre_trip_inspection"
            ],
            [0.5, 0.5, 0.5],
        )
