# LogPilot frontend

Responsive React 19 and TypeScript application for LogPilot.

## Local development

1. Install Node.js 20 or newer.
2. Run `npm install`.
3. Copy `.env.example` to `.env` and set `VITE_API_BASE_URL` if the backend is
   not running at `http://localhost:8000/api/v1`.
4. Start the development server with `npm run dev`.

The application uses the Django REST API for authentication and trip data.
Route tiles are provided by OpenStreetMap. Route generation itself is performed
by the backend and requires its OpenRouteService API key. The planner requests
worldwide location suggestions through the backend, which uses that same key.

Run `npm run build` to type-check the frontend and create the production bundle.

## Vercel deployment

The primary deployment is configured by `../vercel.json` at the LogPilot
project root. It deploys the frontend and Django backend together through
Vercel Services and routes both through one domain. See the project
[`README.md`](../README.md) for root-directory selection, environment variables,
and database migration steps.

The `vercel.json` in this directory retains the SPA fallback for deployments
that intentionally host only the frontend. In that separate-project setup,
set `VITE_API_BASE_URL` to the external Django API base URL and configure the
backend's allowed hosts and CORS origins accordingly.
