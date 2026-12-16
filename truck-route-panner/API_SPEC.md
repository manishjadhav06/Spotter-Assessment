# API Specification

Base URL

/api/v1

Route calculation uses OpenRouteService and requires
`OPENROUTESERVICE_API_KEY`. Missing credentials return HTTP 503; upstream
provider failures return HTTP 502. HOS analysis is available after a route is
calculated. ELD log generation requires a calculated route and HOS analysis;
missing prerequisites return HTTP 409 and invalid schedules return HTTP 422.
Administrator settings operations return HTTP 501 until persistent settings
are implemented. Read operations for stored route, HOS, and log records are
also available.

---

# Authentication

## Register

POST /auth/register

Request

{
  "name": "John Doe",
  "email": "john@example.com",
  "password": "password"
}

---

## Login

POST /auth/login

Response

{
  "access": "jwt_token",
  "refresh": "refresh_token"
}

---

## Current User

GET /auth/me

---

# Drivers

## Driver Profile

GET /drivers/me

PUT /drivers/me

The profile includes `home_terminal_timezone` (an IANA timezone name) and
`hos_day_start` (`HH:MM:SS`). New profiles default to `UTC` and `05:30`; set
these to the driver's actual home terminal and carrier-designated log-day
boundary before planning.

---

# Trips

## Create Trip

POST /trips

Request

{
  "current_location": "Chicago, IL",
  "pickup_location": "Dallas, TX",
  "dropoff_location": "Atlanta, GA",
  "cycle_hours_used": 32
}

Response

{
  "trip_id": "uuid"
}

---

## Get All Trips

GET /trips

---

## Get Trip

GET /trips/{trip_id}

---

## Update Trip

PUT /trips/{trip_id}

---

## Delete Trip

DELETE /trips/{trip_id}

---

# Route Engine

## Calculate Route

POST /trips/{trip_id}/calculate-route

Response

{
  "distance_miles": 1230,
  "duration_hours": 21,
  "fuel_stops": [],
  "rest_stops": [],
  "overnight_stops": []
}

---

## Route Details

GET /trips/{trip_id}/route

Calculated routes include `schedule_start_at`, `schedule_timezone`, and
`schedule_day_start`. These are snapshots of the driver's home-terminal
settings used for the itinerary and generated logs.

---

# HOS Engine

## Compliance Check

POST /trips/{trip_id}/hos-analysis

Response

{
  "remaining_hours": 18,
  "cycle_remaining": 12,
  "is_compliant": true
}

---

# Stop Planner

GET /trips/{trip_id}/stops

Response

{
  "fuel_stops": [],
  "rest_stops": [],
  "overnight_stops": []
}

---

# ELD Logs

## Generate Logs

POST /trips/{trip_id}/generate-logs

Optional request:

{
  "timezone_name": "America/Chicago"
}

Generates daily logs from the stored HOS schedule using the route's saved
home-terminal timezone and log-day start. If `timezone_name` is supplied, it
must match the route snapshot. Overnight rests and cycle restarts are logged as
Sleeper Berth; rest breaks are logged as Off Duty.

---

## List Logs

GET /trips/{trip_id}/logs

---

## Log Details

GET /logs/{log_id}

---

## Log Sheet Preview

GET /logs/{log_id}/svg

Returns an SVG-rendered daily duty status grid for browser preview.

---

## Download PDF

GET /logs/{log_id}/pdf

PDF and PNG export generation is reserved for a later phase; downloads return
HTTP 404 when no matching export exists.

---

## Download PNG

GET /logs/{log_id}/png

---

# Dashboard

GET /dashboard/summary

Response

{
  "trips": 120,
  "drivers": 42,
  "miles": 80000,
  "compliance_score": 98
}

---

# Reports

GET /reports/trips

GET /reports/drivers

GET /reports/compliance

---

# Admin

GET /admin/users

GET /admin/drivers

GET /admin/trips

GET /admin/settings

PUT /admin/settings