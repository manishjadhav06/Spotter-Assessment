from datetime import datetime, timedelta, timezone as datetime_timezone
from decimal import Decimal
from html import escape
from zoneinfo import ZoneInfo

from django.utils import timezone

from logs.models import DailyLog, DutyEvent
from route_engine.models import Route


SVG_WIDTH = 1200
SVG_HEIGHT = 850
PLOT_LEFT = 190
PLOT_RIGHT = 1110
PLOT_TOP = 230
ROW_HEIGHT = 48
PLOT_WIDTH = PLOT_RIGHT - PLOT_LEFT
REMARKS_HEIGHT = 100
STATUS_ROWS = (
    (DutyEvent.Status.OFF_DUTY, "OFF DUTY"),
    (DutyEvent.Status.SLEEPER, "SLEEPER BERTH"),
    (DutyEvent.Status.DRIVING, "DRIVING"),
    (DutyEvent.Status.ON_DUTY, "ON DUTY (NOT DRIVING)"),
)


def _day_bounds(daily_log, zone):
    day_start = datetime.combine(
        daily_log.log_date,
        daily_log.day_start,
        tzinfo=zone,
    )
    next_day_start = datetime.combine(
        daily_log.log_date + timedelta(days=1),
        daily_log.day_start,
        tzinfo=zone,
    )
    return (
        day_start.astimezone(datetime_timezone.utc),
        next_day_start.astimezone(datetime_timezone.utc),
    )


def _x_for_time(value, start, duration_seconds):
    instant = value
    if timezone.is_naive(instant):
        instant = timezone.make_aware(instant, datetime_timezone.utc)
    elapsed = (instant.astimezone(datetime_timezone.utc) - start).total_seconds()
    progress = min(max(elapsed / duration_seconds, 0), 1)
    return PLOT_LEFT + progress * PLOT_WIDTH


def _short_location(value, max_length=28):
    value = value.strip()
    if len(value) <= max_length:
        return value
    return f"{value[: max_length - 3].rstrip()}..."


def render_daily_log_svg(daily_log):
    zone = ZoneInfo(daily_log.timezone_name)
    day_start, day_end = _day_bounds(daily_log, zone)
    duration_seconds = (day_end - day_start).total_seconds()
    if duration_seconds <= 0:
        raise ValueError("A daily log must cover a positive-duration day.")
    grid_bottom = PLOT_TOP + ROW_HEIGHT * len(STATUS_ROWS)
    remarks_bottom = grid_bottom + REMARKS_HEIGHT
    trip = daily_log.trip
    log_dates = list(
        DailyLog.objects.filter(trip_id=daily_log.trip_id)
        .order_by("log_date")
        .values_list("log_date", flat=True)
    )
    day_number = log_dates.index(daily_log.log_date) + 1
    trip_miles_to_date = sum(
        DailyLog.objects.filter(
            trip_id=daily_log.trip_id,
            log_date__lte=daily_log.log_date,
        ).values_list("total_miles", flat=True),
        start=0,
    )
    route = Route.objects.filter(trip_id=daily_log.trip_id).only(
        "distance_miles"
    ).first()

    driver_name = escape(daily_log.driver_name or "Driver")
    carrier_name = escape(daily_log.carrier_name or "Carrier")
    carrier_address = escape(
        _short_location(daily_log.carrier_address or "Not provided", 55)
    )
    truck_number = escape(daily_log.truck_number or "Not specified")
    trailer_number = escape(daily_log.trailer_number or "Not specified")
    timezone_name = escape(daily_log.timezone_name)
    log_date = escape(daily_log.log_date.strftime("%m / %d / %Y"))
    day_count = len(log_dates)
    trip_route = escape(
        _short_location(
            f"{trip.current_location} → {trip.pickup_location} → "
            f"{trip.dropoff_location}",
            150,
        )
    )
    document_numbers = escape(
        _short_location(
            daily_log.shipping_document_numbers or "Not provided",
            150,
        )
    )
    shipper_commodity = escape(
        _short_location(
            daily_log.shipper_commodity or "Not provided",
            150,
        )
    )
    extra_remarks = escape(_short_location(daily_log.remarks or "None", 150))
    cycle_hours_remaining = (
        Decimal(str(daily_log.cycle_hours_remaining))
        if daily_log.cycle_hours_remaining is not None
        else None
    )
    available_cycle_hours = (
        cycle_hours_remaining
        if cycle_hours_remaining is not None
        else "Not recorded"
    )
    cycle_used_at_end = (
        Decimal("70") - cycle_hours_remaining
        if cycle_hours_remaining is not None
        else "Not recorded"
    )
    route_miles = (
        escape(str(route.distance_miles)) if route else "Not available"
    )
    day_start_label = escape(daily_log.day_start.strftime("%H:%M"))

    elements = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}" '
            f'role="img" aria-labelledby="title description">'
        ),
        "<title id=\"title\">ELD duty status log</title>",
        (
            '<desc id="description">Daily driver duty status grid for '
            f'{log_date} in {timezone_name}.</desc>'
        ),
        (
            "<style>"
            "text{font-family:Arial,Helvetica,sans-serif;fill:#172033}"
            ".muted{fill:#667085}.grid{stroke:#d9dee8;stroke-width:1}"
            ".minor-grid{stroke:#edf0f5;stroke-width:.7}"
            ".border{stroke:#667085;stroke-width:1.5;fill:none}"
            ".duty{fill:none;stroke:#1769aa;stroke-width:4;"
            "stroke-linecap:round;stroke-linejoin:round}"
            ".remark-stem{stroke:#98a2b3;stroke-width:1}"
            ".remark-label{fill:#53617a;font-size:8px}"
            ".status-total{fill:#172033;font-size:12px;font-weight:700}"
            "</style>"
        ),
        '<rect width="100%" height="100%" fill="#fff"/>',
        '<text x="40" y="48" font-size="26" font-weight="700">'
        "Driver's Daily Log</text>",
        '<text x="40" y="68" font-size="12" class="muted">'
        "Daily duty status record · Home-terminal time standard</text>",
        f'<text x="40" y="88" font-size="11">Driver: {driver_name}</text>',
        (
            f'<text x="355" y="48" font-size="18" '
            f'font-weight="700">{log_date}</text>'
            '<text x="355" y="66" font-size="10" class="muted">'
            "(month / day / year)</text>"
            f'<text x="960" y="48" font-size="13" '
            f'font-weight="700">Day {day_number} of {day_count}</text>'
        ),
        (
            f'<text x="40" y="180" font-size="12" '
            f'font-weight="600">Trip route: {trip_route}</text>'
            f'<text x="40" y="133" font-size="20" '
            f'font-weight="700">{escape(str(daily_log.total_miles))}</text>'
            '<text x="40" y="150" font-size="10" class="muted">'
            "Miles driving today</text>"
            f'<text x="145" y="133" font-size="20" '
            f'font-weight="700">{escape(str(trip_miles_to_date))}</text>'
            '<text x="145" y="150" font-size="10" class="muted">'
            "Trip miles to date</text>"
            f'<text x="250" y="133" font-size="20" '
            f'font-weight="700">{route_miles}</text>'
            '<text x="250" y="150" font-size="10" class="muted">'
            "Planned route miles</text>"
            f'<text x="380" y="117" font-size="11" '
            f'font-weight="700">{carrier_name}</text>'
            f'<text x="380" y="135" font-size="10" class="muted">'
            f'Main office: {carrier_address}</text>'
            f'<text x="380" y="153" font-size="10" class="muted">'
            f'Home terminal time zone: {timezone_name}</text>'
            f'<text x="780" y="117" font-size="10" class="muted">'
            'Truck / trailer</text>'
            f'<text x="780" y="135" font-size="11">'
            f'{truck_number} / {trailer_number}</text>'
            f'<text x="780" y="153" font-size="10" class="muted">'
            f'Log period starts: {day_start_label}</text>'
        ),
        (
            f'<rect x="{PLOT_LEFT}" y="{PLOT_TOP}" width="{PLOT_WIDTH}" '
            f'height="{ROW_HEIGHT * len(STATUS_ROWS)}" class="border"/>'
        ),
        (
            f'<rect x="{PLOT_LEFT}" y="{grid_bottom}" width="{PLOT_WIDTH}" '
            f'height="{REMARKS_HEIGHT}" class="border"/>'
        ),
    ]

    for row_index, (status_value, label) in enumerate(STATUS_ROWS):
        center_y = PLOT_TOP + row_index * ROW_HEIGHT + ROW_HEIGHT / 2
        if row_index:
            row_y = PLOT_TOP + row_index * ROW_HEIGHT
            elements.append(
                f'<line x1="{PLOT_LEFT}" y1="{row_y}" '
                f'x2="{PLOT_RIGHT}" y2="{row_y}" class="grid"/>'
            )
        elements.append(
            f'<text x="40" y="{center_y + 5}" font-size="13" '
            f'font-weight="600">{label}</text>'
        )

    status_totals = {
        DutyEvent.Status.OFF_DUTY: Decimal(
            str(daily_log.total_off_duty_hours)
        ),
        DutyEvent.Status.SLEEPER: Decimal(
            str(daily_log.total_sleeper_hours)
        ),
        DutyEvent.Status.DRIVING: Decimal(str(daily_log.total_drive_hours)),
        DutyEvent.Status.ON_DUTY: Decimal(str(daily_log.total_on_duty_hours)),
    }
    on_duty_today = (
        status_totals[DutyEvent.Status.DRIVING]
        + status_totals[DutyEvent.Status.ON_DUTY]
    )
    total_status_hours = sum(status_totals.values(), start=Decimal("0"))
    elements.append(
        f'<text x="{PLOT_RIGHT + 20}" y="{PLOT_TOP - 10}" '
        'font-size="10" class="muted">TOTAL</text>'
    )
    for row_index, (status_value, _) in enumerate(STATUS_ROWS):
        center_y = PLOT_TOP + row_index * ROW_HEIGHT + ROW_HEIGHT / 2
        elements.append(
            f'<text x="{PLOT_RIGHT + 20}" y="{center_y + 4:.2f}" '
            f'class="status-total">{escape(str(status_totals[status_value]))}'
            "</text>"
        )
    elements.append(
        f'<text x="{PLOT_RIGHT + 20}" y="{grid_bottom + 20}" '
        f'class="status-total">{escape(str(total_status_hours))}</text>'
    )

    quarter_count = round(duration_seconds / (15 * 60))
    for quarter in range(quarter_count + 1):
        x = PLOT_LEFT + PLOT_WIDTH * quarter / quarter_count
        line_class = "grid" if quarter % 4 == 0 else "minor-grid"
        elements.append(
            f'<line x1="{x:.2f}" y1="{PLOT_TOP}" x2="{x:.2f}" '
            f'y2="{grid_bottom}" class="{line_class}"/>'
        )
        if quarter < quarter_count and quarter % 4 == 0:
            hour = quarter // 4
            tick_at = day_start + timedelta(
                seconds=quarter * 15 * 60
            )
            local_tick = tick_at.astimezone(zone)
            if duration_seconds != 24 * 60 * 60:
                tick_label = local_tick.strftime("%H %Z")
            elif local_tick.hour == 0 and local_tick.minute == 0:
                tick_label = "Midnight"
            elif local_tick.hour == 12 and local_tick.minute == 0:
                tick_label = "Noon"
            elif local_tick.minute == 0:
                tick_label = str(local_tick.hour)
            else:
                tick_label = local_tick.strftime("%H:%M")
            elements.append(
                f'<text x="{x:.2f}" y="{PLOT_TOP - 9}" '
                f'text-anchor="{"start" if hour == 0 else "middle"}" '
                f'font-size="9" class="muted hour-label">'
                f'{escape(tick_label)}</text>'
            )

    elements.append(
        f'<text x="40" y="{grid_bottom + 20}" font-size="12" '
        'font-weight="600">REMARKS</text>'
    )
    status_y = {
        status_value: PLOT_TOP + index * ROW_HEIGHT + ROW_HEIGHT / 2
        for index, (status_value, _) in enumerate(STATUS_ROWS)
    }
    duty_path = []
    events = list(daily_log.duty_events.all())
    previous_status = None
    previous_event = None
    last_remark_location = ""
    for event in events:
        start_x = _x_for_time(
            event.start_at,
            day_start,
            duration_seconds,
        )
        end_x = _x_for_time(
            event.end_at,
            day_start,
            duration_seconds,
        )
        current_y = status_y[event.status]
        if previous_status is None:
            duty_path.append(f"M {start_x:.2f} {current_y:.2f}")
        else:
            previous_y = status_y[previous_status]
            duty_path.append(f"L {start_x:.2f} {previous_y:.2f}")
            if event.status != previous_status:
                duty_path.append(f"L {start_x:.2f} {current_y:.2f}")
                location = event.location
                if event.status == DutyEvent.Status.DRIVING and previous_event:
                    location = previous_event.location or location
                if not location and previous_event:
                    location = previous_event.location
                location = location or "Location not provided"
                if location != last_remark_location:
                    remark_x = start_x
                    remark_y = grid_bottom + 18
                    elements.append(
                        f'<line x1="{remark_x:.2f}" y1="{grid_bottom}" '
                        f'x2="{remark_x:.2f}" y2="{grid_bottom + 12}" '
                        'class="remark-stem"/>'
                    )
                    elements.append(
                        f'<text x="{remark_x + 2:.2f}" y="{remark_y}" '
                        f'transform="rotate(55 {remark_x + 2:.2f} '
                        f'{remark_y})" class="remark-label">'
                        f'{escape(_short_location(location))}</text>'
                    )
                    last_remark_location = location
        duty_path.append(f"L {end_x:.2f} {current_y:.2f}")
        previous_status = event.status
        previous_event = event
    if duty_path:
        elements.append(
            f'<path d="{" ".join(duty_path)}" class="duty"/>'
        )

    summary_top = 680
    recap_items = (
        ("On-duty hours today (lines 3 & 4)", on_duty_today),
        ("On-duty last 7 days incl. today", cycle_used_at_end),
        ("Available tomorrow (70 - A)", available_cycle_hours),
    )
    elements.append(
        '<text x="40" y="560" font-size="13" font-weight="700">'
        "Shipping documents</text>"
    )
    elements.append(
        f'<text x="40" y="580" font-size="10">Document number(s): '
        f'{document_numbers}</text>'
        '<text x="40" y="598" font-size="10">'
        f'Shipper and commodity: {shipper_commodity}</text>'
        f'<text x="40" y="616" font-size="10">'
        f'Additional remarks: {extra_remarks}</text>'
    )
    elements.append(
        '<text x="40" y="656" font-size="13" font-weight="700">'
        "70-hour / 8-day cycle recap</text>"
    )
    for index, (label, value) in enumerate(recap_items):
        x = 40 + index * 370
        elements.append(
            f'<text x="{x}" y="{summary_top}" font-size="17" '
            f'font-weight="700">{escape(str(value))}</text>'
            f'<text x="{x}" y="{summary_top + 17}" font-size="9" '
            f'class="muted">{escape(label)}</text>'
        )
    elements.append(
        '<text x="40" y="758" font-size="10" class="muted">'
        "I certify that these entries are true and correct.</text>"
        '<line x1="800" y1="752" x2="1160" y2="752" '
        'stroke="#667085" stroke-width="1"/>'
        '<text x="800" y="770" font-size="9" class="muted">'
        "Driver signature / certification</text>"
        '<text x="40" y="824" font-size="10" class="muted">'
        "Duty status lines show each recorded interval; remarks mark "
        "locations at status changes."
        "</text>"
    )
    elements.append("</svg>")
    return "\n".join(elements)
