from decimal import Decimal, InvalidOperation


MAX_DRIVING_HOURS = Decimal("11")
MAX_DUTY_WINDOW_HOURS = Decimal("14")
DRIVING_BREAK_AFTER_HOURS = Decimal("8")
DRIVING_BREAK_DURATION_HOURS = Decimal("0.5")
DAILY_REST_HOURS = Decimal("10")
CYCLE_MAX_HOURS = Decimal("70")
CYCLE_RESTART_HOURS = Decimal("34")
PICKUP_DUTY_HOURS = Decimal("1")
DROPOFF_DUTY_HOURS = Decimal("1")
PRE_TRIP_INSPECTION_HOURS = Decimal("0.5")
FUEL_STOP_DUTY_HOURS = Decimal("0.5")
HOS_LOG_DAY_HOURS = Decimal("24")


class HosPlanningError(ValueError):
    pass


def _decimal_value(value, name):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise HosPlanningError(f"{name} must be a valid number.") from error
    if not result.is_finite():
        raise HosPlanningError(f"{name} must be a finite number.")
    return result


def _validate_range(value, name, minimum, maximum):
    if value < minimum or value > maximum:
        raise HosPlanningError(
            f"{name} must be between {minimum} and {maximum} hours."
        )


def _as_hours(value):
    return round(float(value), 2)


def plan_trip_hos(
    *,
    driving_hours,
    cycle_hours_used,
    driving_segments=None,
    current_shift_driving_hours=0,
    current_duty_window_hours=0,
    driving_hours_since_break=None,
    allow_34_hour_restart=True,
    initial_off_duty_hours=0,
    pre_trip_inspection_hours=0,
    fuel_stop_driving_hours=None,
    include_day_end_off_duty=False,
):
    driving_hours = _decimal_value(driving_hours, "driving_hours")
    cycle_hours_used = _decimal_value(cycle_hours_used, "cycle_hours_used")
    current_shift_driving_hours = _decimal_value(
        current_shift_driving_hours,
        "current_shift_driving_hours",
    )
    current_duty_window_hours = _decimal_value(
        current_duty_window_hours,
        "current_duty_window_hours",
    )
    initial_off_duty_hours = _decimal_value(
        initial_off_duty_hours,
        "initial_off_duty_hours",
    )
    pre_trip_inspection_hours = _decimal_value(
        pre_trip_inspection_hours,
        "pre_trip_inspection_hours",
    )
    if initial_off_duty_hours < 0:
        raise HosPlanningError("initial_off_duty_hours cannot be negative.")
    if pre_trip_inspection_hours < 0:
        raise HosPlanningError("pre_trip_inspection_hours cannot be negative.")
    if fuel_stop_driving_hours is not None:
        if not isinstance(fuel_stop_driving_hours, (list, tuple)):
            raise HosPlanningError(
                "fuel_stop_driving_hours must be a list of route driving times."
            )
        fuel_stop_driving_hours = [
            _decimal_value(hour, "fuel_stop_driving_hours")
            for hour in fuel_stop_driving_hours
        ]
        if any(
            hour <= 0 or hour >= driving_hours
            for hour in fuel_stop_driving_hours
        ) or any(
            later <= earlier
            for earlier, later in zip(
                fuel_stop_driving_hours,
                fuel_stop_driving_hours[1:],
            )
        ):
            raise HosPlanningError(
                "Fuel-stop driving times must be increasing and fall within "
                "the route."
            )
    if driving_hours < 0:
        raise HosPlanningError("driving_hours cannot be negative.")
    if driving_segments is not None:
        if not isinstance(driving_segments, (list, tuple)) or len(
            driving_segments
        ) < 2:
            raise HosPlanningError(
                "driving_segments must contain the route's two driving legs."
            )
        driving_segments = [
            _decimal_value(segment, "driving_segments")
            for segment in driving_segments
        ]
        if any(segment < 0 for segment in driving_segments):
            raise HosPlanningError("Driving leg durations cannot be negative.")
        if abs(sum(driving_segments) - driving_hours) > Decimal("0.02"):
            raise HosPlanningError(
                "Driving leg durations must match the route duration."
            )
    _validate_range(cycle_hours_used, "cycle_hours_used", 0, CYCLE_MAX_HOURS)
    _validate_range(
        current_shift_driving_hours,
        "current_shift_driving_hours",
        0,
        MAX_DRIVING_HOURS,
    )
    _validate_range(
        current_duty_window_hours,
        "current_duty_window_hours",
        0,
        MAX_DUTY_WINDOW_HOURS,
    )
    if current_shift_driving_hours > current_duty_window_hours:
        raise HosPlanningError(
            "Current shift driving hours cannot exceed current duty window hours."
        )

    if driving_hours_since_break is None:
        driving_hours_since_break = min(
            current_shift_driving_hours,
            DRIVING_BREAK_AFTER_HOURS,
        )
    driving_hours_since_break = _decimal_value(
        driving_hours_since_break,
        "driving_hours_since_break",
    )
    _validate_range(
        driving_hours_since_break,
        "driving_hours_since_break",
        0,
        DRIVING_BREAK_AFTER_HOURS,
    )
    if driving_hours_since_break > current_shift_driving_hours:
        raise HosPlanningError(
            "Driving hours since the last break cannot exceed current shift "
            "driving hours."
        )

    elapsed = Decimal("0")
    cycle_hours = cycle_hours_used
    shift_driving_hours = current_shift_driving_hours
    shift_window_hours = current_duty_window_hours
    drive_since_break = driving_hours_since_break
    shift_number = 1
    longest_duty_window_hours = shift_window_hours
    required_break_count = 0
    required_overnight_rest_count = 0
    cycle_restart_count = 0
    schedule = []
    current_route_leg_index = None
    route_driving_hours = Decimal("0")
    fuel_stop_index = 0
    pre_trip_required = False

    def add_event(activity, duty_status, duration):
        nonlocal elapsed
        nonlocal cycle_hours
        nonlocal shift_driving_hours
        nonlocal shift_window_hours
        nonlocal drive_since_break
        nonlocal longest_duty_window_hours

        start = elapsed
        elapsed += duration
        if duty_status == "driving":
            cycle_hours += duration
            shift_driving_hours += duration
            shift_window_hours += duration
            drive_since_break += duration
        elif duty_status == "on_duty":
            cycle_hours += duration
            shift_window_hours += duration
        else:
            if duration >= DRIVING_BREAK_DURATION_HOURS:
                drive_since_break = Decimal("0")

        longest_duty_window_hours = max(
            longest_duty_window_hours,
            min(shift_window_hours, MAX_DUTY_WINDOW_HOURS),
        )
        schedule.append(
            {
                "activity": activity,
                "duty_status": duty_status,
                "start_hour": _as_hours(start),
                "end_hour": _as_hours(elapsed),
                "duration_hours": _as_hours(duration),
                "shift_number": shift_number,
            }
        )
        if current_route_leg_index is not None:
            schedule[-1]["route_leg_index"] = current_route_leg_index

    def take_rest(duration, activity, resets_cycle=False):
        nonlocal shift_driving_hours
        nonlocal shift_window_hours
        nonlocal drive_since_break
        nonlocal shift_number
        nonlocal required_overnight_rest_count
        nonlocal cycle_restart_count
        nonlocal cycle_hours
        nonlocal pre_trip_required

        duty_status = (
            "sleeper"
            if activity in ("overnight_rest", "cycle_restart")
            else "off_duty"
        )
        add_event(activity, duty_status, duration)
        if resets_cycle:
            cycle_hours = Decimal("0")
            cycle_restart_count += 1
        elif duration == DAILY_REST_HOURS:
            required_overnight_rest_count += 1
        shift_driving_hours = Decimal("0")
        shift_window_hours = Decimal("0")
        drive_since_break = Decimal("0")
        shift_number += 1
        pre_trip_required = activity in (
            "overnight_rest",
            "cycle_restart",
        )

    def ensure_cycle_hours_available():
        if cycle_hours < CYCLE_MAX_HOURS:
            return
        if not allow_34_hour_restart:
            raise HosPlanningError(
                "The 70-hour cycle limit is reached and a 34-hour restart "
                "is required to continue."
            )
        take_rest(
            CYCLE_RESTART_HOURS,
            "cycle_restart",
            resets_cycle=True,
        )

    def add_on_duty_task(activity, duration):
        nonlocal cycle_hours

        remaining = duration
        while remaining > 0:
            ensure_cycle_hours_available()
            available_cycle_hours = CYCLE_MAX_HOURS - cycle_hours
            segment_duration = min(remaining, available_cycle_hours)
            add_event(activity, "on_duty", segment_duration)
            remaining -= segment_duration

    def add_required_pre_trip():
        nonlocal pre_trip_required

        if not pre_trip_required:
            return
        pre_trip_required = False
        if pre_trip_inspection_hours:
            add_on_duty_task(
                "pre_trip_inspection",
                pre_trip_inspection_hours,
            )

    def add_driving_task(task_driving_hours, route_leg_index=None):
        nonlocal current_route_leg_index
        nonlocal required_break_count
        nonlocal route_driving_hours
        nonlocal fuel_stop_index

        current_route_leg_index = route_leg_index
        remaining = task_driving_hours
        while remaining > 0:
            ensure_cycle_hours_available()
            add_required_pre_trip()

            if (
                shift_driving_hours >= MAX_DRIVING_HOURS
                or shift_window_hours >= MAX_DUTY_WINDOW_HOURS
            ):
                take_rest(DAILY_REST_HOURS, "overnight_rest")
                add_required_pre_trip()
                continue

            if drive_since_break >= DRIVING_BREAK_AFTER_HOURS:
                if (
                    shift_window_hours + DRIVING_BREAK_DURATION_HOURS
                    > MAX_DUTY_WINDOW_HOURS
                ):
                    take_rest(DAILY_REST_HOURS, "overnight_rest")
                    continue
                add_event(
                    "rest_break",
                    "off_duty",
                    DRIVING_BREAK_DURATION_HOURS,
                )
                required_break_count += 1
                continue

            segment_duration = min(
                remaining,
                MAX_DRIVING_HOURS - shift_driving_hours,
                MAX_DUTY_WINDOW_HOURS - shift_window_hours,
                CYCLE_MAX_HOURS - cycle_hours,
                DRIVING_BREAK_AFTER_HOURS - drive_since_break,
            )
            if (
                fuel_stop_driving_hours is not None
                and fuel_stop_index < len(fuel_stop_driving_hours)
            ):
                until_fuel_stop = (
                    fuel_stop_driving_hours[fuel_stop_index]
                    - route_driving_hours
                )
                if until_fuel_stop > 0:
                    segment_duration = min(
                        segment_duration,
                        until_fuel_stop,
                    )
            if segment_duration <= 0:
                raise HosPlanningError(
                    "No legal driving time remains in the current shift."
                )
            add_event("driving", "driving", segment_duration)
            remaining -= segment_duration
            route_driving_hours += segment_duration
            if (
                fuel_stop_driving_hours is not None
                and fuel_stop_index < len(fuel_stop_driving_hours)
                and route_driving_hours
                >= fuel_stop_driving_hours[fuel_stop_index]
            ):
                add_on_duty_task("fuel_stop", FUEL_STOP_DUTY_HOURS)
                fuel_stop_index += 1

    if initial_off_duty_hours:
        add_event("off_duty_prior", "off_duty", initial_off_duty_hours)
    if pre_trip_inspection_hours:
        add_on_duty_task(
            "pre_trip_inspection",
            pre_trip_inspection_hours,
        )
    if driving_segments is None:
        add_on_duty_task("pickup", PICKUP_DUTY_HOURS)
        add_driving_task(driving_hours)
    else:
        for index, leg_hours in enumerate(driving_segments):
            add_driving_task(leg_hours, route_leg_index=index)
            if index == 0:
                add_on_duty_task("pickup", PICKUP_DUTY_HOURS)
    add_on_duty_task("dropoff", DROPOFF_DUTY_HOURS)
    if include_day_end_off_duty:
        remainder = (
            HOS_LOG_DAY_HOURS
            - elapsed % HOS_LOG_DAY_HOURS
        ) % HOS_LOG_DAY_HOURS
        if remainder:
            add_event("off_duty_remainder", "off_duty", remainder)

    return {
        "planned_driving_hours": driving_hours,
        "longest_duty_window_hours": longest_duty_window_hours,
        "cycle_hours_used": cycle_hours_used,
        "remaining_driving_hours": max(
            Decimal("0"),
            MAX_DRIVING_HOURS - shift_driving_hours,
        ),
        "remaining_cycle_hours": max(
            Decimal("0"),
            CYCLE_MAX_HOURS - cycle_hours,
        ),
        "total_elapsed_hours": elapsed,
        "required_break_count": required_break_count,
        "required_overnight_rest_count": required_overnight_rest_count,
        "cycle_restart_count": cycle_restart_count,
        "schedule": schedule,
        "is_compliant": True,
        "violations": [],
    }
