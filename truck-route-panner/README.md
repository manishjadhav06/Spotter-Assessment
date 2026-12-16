# LogPilot

LogPilot is a responsive trip-planning and ELD-log application for commercial
drivers. It combines route planning, Hours of Service (HOS) schedule estimates,
trip management, daily log previews, and operational reports in one workspace.
The backend API is also referred to as RouteWise in some project configuration
and documentation.

This README describes the implementation currently in this repository. It does
not imply that every item in the original product specifications is complete.

## Application walkthrough

### 1. Create an account and sign in

Use **Create an account** to register with a name, email address, and password,
then sign in. The application uses email-based accounts and JWT access and
refresh tokens. New registrations use the Driver role by default.

### 2. Configure driver and log details

Open **Settings** before planning a trip. A driver can save:

- Carrier name and office address
- Truck and trailer numbers
- Current cycle hours used
- Home-terminal IANA timezone, such as `America/New_York`
- Carrier-designated HOS log-day start time
- Light or dark appearance preference (stored in the browser)

The profile defaults to UTC and a 05:30 log-day start. Use the driver's actual
home-terminal timezone and carrier-designated start time for meaningful
schedules. Profile and carrier information is copied into generated logs.

### 3. Plan a trip

Open **Plan a trip** and enter the starting location, pickup location, delivery
location, and current 8-day cycle hours used. Location suggestions are requested
from the backend. Optional shipment document numbers and shipper/commodity
details can be entered for the log report.

After saving, open the trip and choose **Calculate route**. A successful
calculation stores route geometry, distance, duration, an estimated arrival,
planned fuel and rest stops, and an HOS analysis. The trip details view shows
the route map, HOS readiness metrics, and actions to recalculate the route or
generate ELD logs.

### 4. Review routes and manage trips

The **Trips** page lists the signed-in user's accessible trips. Search or filter
the list, change a trip between Planned, In progress, and Completed, open trip
details, or delete a trip. Route and stop details are also available on the
map-focused route page.

The map uses OpenStreetMap tiles. Stop markers are associated with the planned
route and can show stop addresses when available.

### 5. Generate and review ELD logs

From trip details or **Logbook**, generate daily logs for a trip with a
calculated route and HOS analysis. Long trips produce multiple daily logs.
Logbook provides:

- A daily duty-status grid rendered as SVG
- Day navigation, zoom controls, and print support
- Driving, on-duty, off-duty, sleeper, mileage, and cycle recap totals
- An editor for missing duty-event locations, which appear in log remarks

The logs are schedule estimates generated from the saved plan. They are not a
certified electronic logging device (ELD) record.

### 6. Review dashboard and reports

The **Dashboard** summarizes trip activity, planned distance, remaining drive
hours, and compliance analysis. It also provides a weekly mileage chart, a
route preview, and recent trips. In the mileage chart, completed route distance
is shown in green and the route distance for planned or in-progress trips is
shown as remaining miles. It is status-based; the application does not track
live odometer progress during a trip.

The **Reports** page contains Trip report, Driver report, and Compliance tabs.
These views display saved trip, driver-profile, and HOS-analysis information
available to the signed-in account.

### 7. Team management

The Team page is available to administrators. Fleet-wide visibility is
intentionally not included in this build: administrator lists and reports are
scoped to the administrator's own permitted records.

## HOS planning behavior

The planning engine models property-carrying driver limits and assumptions,
including:

| Rule or assumption | Planner behavior |
| --- | --- |
| Driving limit | Up to 11 driving hours in a shift |
| Duty window | Up to 14 hours in a shift |
| Rest break | 30-minute off-duty break after 8 cumulative driving hours |
| Cycle | 70 hours in an 8-day cycle |
| Daily rest | At least 10 consecutive hours of rest before a new shift |
| Cycle restart | A 34-hour restart can be planned when required |
| Pickup and drop-off | One hour of on-duty time each |
| Pre-trip inspection | 30 minutes before a driving shift |
| Fuel planning | Fuel service is planned at 1,000-mile intervals, with a 30-minute stop |

Fuel frequency, pickup/drop-off time, pre-trip time, and fuel-service duration
are planning assumptions, not federally mandated stop durations. Route duration
is treated as driving time. The planner does not collect the driver's complete
prior shift-duty history, and the cycle hours must be supplied or verified by
the user. Confirm the plan against actual logs and applicable regulations
before dispatch.

## Architecture

```text
Browser
  React + TypeScript + Vite
       |
       | REST API, JWT
       v
Django 5 + Django REST Framework
  accounts | trips | route_engine | hos_engine
  logs | reports | notifications
       |
       +-- SQLite for local development, PostgreSQL via DATABASE_URL
       +-- OpenRouteService / Pelias integrations
       +-- Celery configuration with Redis broker/result backend
```

### Frontend

- React 19 and TypeScript, built with Vite
- React Router for page navigation
- TanStack React Query for API data and cache management
- Zustand for authentication and UI preferences
- Recharts for dashboard charts
- React Leaflet and Leaflet for maps
- Responsive application styles in `frontend/src/styles.css`

### Backend

- Django 5 and Django REST Framework
- Email-based custom user model and role field
- SimpleJWT access and refresh tokens
- SQLite by default in development; PostgreSQL when `DATABASE_URL` is set
- Routing and geocoding are called by the backend so provider credentials are
  not exposed to the browser
- Celery and Redis connection settings are present for background processing;
  the current route and log-generation API flows are request-driven

### Main data domains

- **Accounts:** user roles and per-user driver profiles
- **Trips:** route inputs, assignment, status, and ordered stops
- **Route engine:** route geometry, provider data, distance, duration, and ETA
- **HOS engine:** persisted schedule analysis and compliance findings
- **Logs:** daily summaries, duty events, cycle recaps, and export records
- **Reports:** dashboard summaries and trip, driver, and compliance reports

## Data access and roles

Every API request requires authentication unless explicitly documented as a
health check or login/registration operation. Data access is scoped as follows:

- Drivers can access trips assigned to their own driver profile and their own
  unassigned trips. They cannot access another driver's trips or logs.
- Dispatchers can access trips they created or trips assigned to them.
- Administrators do not have fleet-wide access in this build. Their user,
  driver, trip, dashboard, and report views are limited to their own permitted
  records.

Dispatcher driver assignment is available at the API/data-model level, but a
driver-selection workflow is not currently exposed in the trip planner UI.

## Local development

### Prerequisites

- Python 3.10 or newer
- Node.js 20 or newer and npm
- OpenRouteService API credentials for location suggestions and
  OpenRouteService routing
- PostgreSQL is optional for local development; SQLite is used when
  `DATABASE_URL` is unset
- Redis is only needed when running Celery workers

### Start the backend

From the project directory, in PowerShell:

```powershell
Set-Location .\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If you do not already have a local `backend/.env`, copy the example and edit
the values:

```powershell
Copy-Item .env.example .env
```

Set a private `DJANGO_SECRET_KEY`. For OpenRouteService routing and worldwide
location suggestions, set `OPENROUTESERVICE_API_KEY`. For truck-capable
production routing, set:

```dotenv
ROUTING_PROVIDER=openrouteservice
```

The example environment defaults to the public OSRM demo service for local
development. OSRM uses general driving routes and does not account for truck
dimensions or restrictions; do not use it for production truck dispatch.

Apply migrations and start Django:

```powershell
python manage.py migrate
python manage.py runserver
```

The API is available at `http://localhost:8000/api/v1`. Health checks are
available at `/health/` and `/api/health/`.

### Start the frontend

In another terminal:

```powershell
Set-Location .\frontend
npm install
```

If needed, create `frontend/.env` from `.env.example`. Set
`VITE_API_BASE_URL` to the backend API base URL:

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

Start Vite:

```powershell
npm run dev
```

Open the URL printed by Vite, normally `http://localhost:5173`.

### Configuration reference

The backend reads `backend/.env`. Common settings include:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | Settings module; `manage.py` defaults to `config.settings.development` |
| `DJANGO_SECRET_KEY` | Django signing key; set a private value |
| `DJANGO_ALLOWED_HOSTS` | Allowed backend hostnames |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Frontend origins allowed to call the API |
| `DATABASE_URL` | Optional PostgreSQL connection URL; unset uses SQLite in development |
| `OPENROUTESERVICE_API_KEY` | Required for location suggestions and OpenRouteService routing |
| `OPENROUTESERVICE_BASE_URL` | OpenRouteService API base URL |
| `OPENROUTESERVICE_GEOCODING_BASE_URL` | Pelias geocoding/reverse-geocoding base URL |
| `OPENROUTESERVICE_TIMEOUT` | Provider request timeout in seconds |
| `ROUTING_PROVIDER` | `openrouteservice` or development-only `osrm` |
| `OSRM_BASE_URL` | OSRM URL when using the development provider |
| `CELERY_BROKER_URL` | Redis broker URL for Celery |
| `CELERY_RESULT_BACKEND` | Redis result backend URL for Celery |

`DJANGO_SETTINGS_MODULE` is selected before Django loads `.env`. For
production, set it in the process or hosting environment to
`config.settings.production`; do not rely on the `.env` entry alone.

Never commit `.env` files, API keys, JWTs, or database credentials.

## REST API overview

Base path: `/api/v1`. Endpoints below require a JWT bearer token unless they
are registration, login, or refresh operations.

| Area | Methods and paths |
| --- | --- |
| Authentication | `POST /auth/register/`, `POST /auth/login/`, `POST /auth/refresh/`, `GET /auth/me/` |
| Driver profile | `GET /drivers/me/`, `PUT /drivers/me/` |
| Location search | `GET /locations/search/?q={query}` |
| Trips | `GET/POST /trips/`; `GET/PUT/PATCH/DELETE /trips/{trip_id}/` |
| Route | `POST /trips/{trip_id}/calculate-route/`; `GET /trips/{trip_id}/route/` |
| HOS | `POST /trips/{trip_id}/hos-analysis/` |
| Stops | `GET /trips/{trip_id}/stops/` |
| Logs by trip | `POST /trips/{trip_id}/generate-logs/`; `GET /trips/{trip_id}/logs/` |
| Log details and preview | `GET /logs/{log_id}/`; `GET /logs/{log_id}/svg/` |
| Log location correction | `PATCH /logs/{log_id}/events/{event_id}/` |
| Log downloads | `GET /logs/{log_id}/pdf/`; `GET /logs/{log_id}/png/` |
| Reports | `GET /reports/dashboard/summary/`, `/reports/trips/`, `/reports/drivers/`, `/reports/compliance/` |
| Admin lists | `GET /admin/users/`, `/admin/drivers/`, `/admin/trips/` |

Route calculation requires valid locations and a configured provider. HOS
analysis is saved with the route plan. Log generation requires a calculated
route and HOS analysis. Provider configuration errors and upstream failures are
returned explicitly by the API.

## Tests and checks

Run the backend test suite from `backend/`:

```powershell
python manage.py test
python manage.py makemigrations --check --dry-run
```

Type-check and build the frontend from `frontend/`:

```powershell
npm run build
```

Route-provider tests use mocked responses and do not require live provider
requests.

## Current limitations

- PDF and PNG endpoints serve existing export records; automatic PDF/PNG export
  generation is not implemented. SVG preview and browser printing are
  available.
- Password reset is not implemented.
- Fleet-wide administrator access is intentionally deferred.
- The trip planner does not yet provide dispatcher driver assignment.
- Dashboard remaining mileage is based on trip status and saved route distance,
  not live GPS or odometer readings.
- Route results depend on the configured provider. The public OSRM development
  option is not truck-aware.
- HOS output is a planning aid, not a guarantee of legal compliance. Verify
  driver history, cycle hours, carrier rules, and current regulations.

## Additional project documents

- `PROJECT_SPEC.md` — original product goals and feature specification
- `UI_UX_SPEC.md` — design and interface specification
- `API_SPEC.md` — API contract notes
- `backend/README.md` — backend setup and implementation details
- `frontend/README.md` — frontend development notes
