# LogPilot

LogPilot is a React and Django application for planning truck trips, reviewing
FMCSA hours-of-service schedules, and previewing ELD logs. The frontend and
backend remain separate applications in this repository; Vercel Services
deploys them together behind one domain.

## Application layout

- `frontend/`: React 19, TypeScript, Vite, Tailwind CSS, React Query, and
  React Router.
- `backend/`: Django 5 and Django REST Framework, with account, trip, route,
  HOS, log, report, and notification apps.
- `vercel.json`: Vercel Services configuration. `/api/*`, `/admin/*`,
  `/health/`, and `/static/*` go to Django; other paths go to the React app.

The browser uses the same-origin `/api/v1` API URL in production, so no
separate public backend URL or CORS setup is needed for the Vercel deployment.
Local development continues to use `http://localhost:8000/api/v1`.

## Run locally

### Django backend

From `LogPilot/backend`:

1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set `DJANGO_SECRET_KEY`.
4. Run `python manage.py migrate`.
5. Start Django with `python manage.py runserver`.

Development settings use SQLite when `DATABASE_URL` is unset. Route generation
and location search require an `OPENROUTESERVICE_API_KEY`.

### React frontend

From `LogPilot/frontend`:

1. Install Node.js 20 or newer and run `npm install`.
2. Copy `.env.example` to `.env` if you need to change the API URL.
3. Start Vite with `npm run dev`.

The default local API URL expects Django at `http://localhost:8000`. Run
`npm run build` to type-check and create the frontend production bundle.

## Deploy both apps to Vercel

The root `vercel.json` uses Vercel Services (currently Beta). Import the
GitHub repository as a Vercel project and set **Root Directory** to `LogPilot`
when the repository contains this project in a `LogPilot/` subfolder. If the
repository itself is the LogPilot folder, use its root instead. Do not select
`frontend/` as the project root for this full-stack deployment.

Add these server-side environment variables in the Vercel project settings.
Use Production and Preview scopes as appropriate:

| Variable | Purpose |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | Set to `config.settings.production`. |
| `DJANGO_SECRET_KEY` | A unique, private Django signing key. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hostnames serving this deployment (no scheme or path). |
| `DATABASE_URL` | Connection URL for a persistent PostgreSQL database. |
| `OPENROUTESERVICE_API_KEY` | Backend credential for route and location services. |

`DJANGO_CORS_ALLOWED_ORIGINS` is unnecessary for the same-origin Vercel setup.
Do not prefix backend secrets with `VITE_`; Vite-prefixed values can be
embedded in browser assets. `VITE_API_BASE_URL` is optional and defaults to
`/api/v1` for production builds.

Use the Vercel deployment URL as an allowed host, for example
`logpilot-example.vercel.app`. Add the custom domain too if you configure one.
For Preview deployments, use an appropriate preview host allowlist or configure
Preview environment variables separately.

Before using the production API for the first time, run `python manage.py
migrate` from `backend/` in a trusted environment with
`DJANGO_SETTINGS_MODULE=config.settings.production`, `DJANGO_SECRET_KEY`, and
`DATABASE_URL` set to the production values. Do not commit these values or run
migrations during every serverless startup. Vercel runs Django static-file
collection at build time when `STATIC_ROOT` is configured; collected assets
are served from Vercel's CDN.

Trip planning and log generation currently run during API requests. Celery and
Redis settings exist for background work, but a separate persistent worker or
queue-triggered deployment is needed if those tasks are moved off-request.

## Rollback

The local Git branch `before-vercel-fullstack` preserves the repository state
from before the full-stack Vercel changes. It is a local branch and is not
automatically available on GitHub unless it is pushed.
