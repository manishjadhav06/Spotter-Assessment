# RouteWise AI backend

Django REST Framework service foundation for RouteWise AI. Application packages
are separated by domain so the API, HOS calculations, route planning, logs, and
reporting can be implemented independently.

## Local setup

1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set `DJANGO_SECRET_KEY`.
4. Run `python manage.py migrate`, then `python manage.py runserver`.

The development settings use SQLite when `DATABASE_URL` is unset. Set
`DATABASE_URL` to a PostgreSQL connection URL to use PostgreSQL locally. The
production settings require both `DJANGO_SECRET_KEY` and `DATABASE_URL`.

## Project layout

- `config/`: Django entry points, URL configuration, settings, and Celery app.
- `accounts/`: authentication and user account domain.
- `trips/`: trip planning and trip persistence domain.
- `hos_engine/`: Hours of Service rules domain.
- `route_engine/`: routing provider integration domain.
- `logs/`: ELD log generation domain.
- `reports/`: reporting domain.
- `notifications/`: notification domain.

## Data models

The initial model layer includes:

- `accounts`: email-authenticated users, roles, and driver profiles with cycle
  hour tracking.
- `trips`: trip inputs, assignment/status, and ordered fuel, break, pickup,
  drop-off, and overnight stops.
- `route_engine`: calculated route geometry, distance, duration, and provider
  response.
- `hos_engine`: persisted HOS analysis and compliance findings.
- `logs`: daily log summaries, ordered duty-status events, and PDF/PNG exports.
- Domain serializers expose registration and profile data, validate trip input,
  and provide read-only nested route, HOS, stop, and log representations.

The custom `accounts.User` model is configured as the authentication model.
Keep that setting in place before creating the first database migration.
Generate or update migrations with `python manage.py makemigrations`, then
apply them with `python manage.py migrate`.

## Endpoints

- `GET /health/`: lightweight service health check.
- `GET /api/health/`: health check under the API prefix.
- `/api/v1/auth/`: registration, JWT login/refresh, and current-user data.
- `/api/v1/drivers/me/`: current driver profile.
- `GET /api/v1/locations/search/?q=...`: authenticated worldwide location suggestions.
- `/api/v1/trips/`: trip CRUD, route/stop/HOS data, and log operations.
- `/api/v1/logs/`: daily log details, SVG previews, and PDF/PNG downloads.
- `/api/v1/reports/`: dashboard and trip, driver, and compliance reports.
- `/api/v1/admin/`: administrator user, driver, and trip listings.

Location suggestions use HeiGIT Pelias and require
`OPENROUTESERVICE_API_KEY`. Route calculation uses OpenRouteService by default.
For local development only, `ROUTING_PROVIDER=osrm` routes each trip leg
through the public OSRM demo server. That server uses a general-driving profile,
does not account for truck dimensions or restrictions, and is not appropriate
for production dispatch decisions. Keep `ROUTING_PROVIDER=openrouteservice` in
production for HGV routing. Missing geocoding credentials return HTTP 503 and
upstream provider failures return HTTP 502. Location searches are proxied
through the authenticated API so provider credentials stay on the backend.
ELD log generation requires a calculated route and HOS analysis. The engine
creates home-terminal duty events, daily totals, cycle recaps, and SVG log
previews. Driver settings store an IANA home-terminal timezone and the
carrier-designated HOS log-day start (default 05:30); each route and its logs
retain a snapshot so later profile edits do not change existing schedules.
PDF/PNG export generation and editable system settings remain outside this
phase.

Configure `OPENROUTESERVICE_API_KEY`, `OPENROUTESERVICE_BASE_URL`,
`OPENROUTESERVICE_GEOCODING_BASE_URL`, `OPENROUTESERVICE_TIMEOUT`, and
`ROUTING_PROVIDER` in the backend environment. Set `OSRM_BASE_URL` when using
the development-only OSRM option. Geocoding continues to use HeiGIT Pelias;
trip coordinates are sent to the configured routing provider. Route tests use
fake provider responses and make no external requests. Planned stop markers use
the returned route geometry, and en-route stop addresses are reverse-geocoded
through the configured Pelias server.

The HOS planner treats route duration as driving time, includes one-hour pickup
and drop-off duties, a 30-minute pre-trip inspection before each driving shift,
and a 30-minute fuel service stop every 1,000 route miles. The pre-trip and
fuel durations and the fuel interval are planning assumptions, not federally
fixed FMCSA durations. The planner schedules at least 10 hours off duty before
pre-trip and uses 30-minute off-duty rest breaks after eight cumulative
driving hours; pickup and fuel work do not reset that break timer, which is
intentionally conservative. It uses the driver's home-terminal timezone and
log-day start. The guide specifies that drivers use home-terminal time and
that carriers designate the 24-hour log period; 05:30 is a configurable
product default, not a federal mandate. Prior shift-duty history is not
currently collected, so verify that the assumed off-duty period and cycle
hours match the driver's actual logs before dispatch.

## Production settings

Set `DJANGO_SETTINGS_MODULE=config.settings.production` and provide
`DJANGO_SECRET_KEY`, `DATABASE_URL`, and `DJANGO_ALLOWED_HOSTS`. Configure
`DJANGO_CORS_ALLOWED_ORIGINS` only when the frontend is served from a different
origin; it is not needed for the same-origin Vercel Services deployment.
Redis connection URLs are supplied through `CELERY_BROKER_URL` and
`CELERY_RESULT_BACKEND`. See the project [deployment guide](../README.md) for
the Vercel setup and production migration step.
