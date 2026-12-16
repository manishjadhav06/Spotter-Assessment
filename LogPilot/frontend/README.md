# LogPilot-platform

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

## Deploy the frontend to Vercel

The Vercel project should deploy the `frontend/` directory. The `vercel.json`
rewrite in this directory sends client-side React Router URLs back to the
application entry point, so routes such as `/trips` and `/logs` work when
opened directly.

1. In Vercel, create a **New Project** and import this GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Use the Vite defaults, or set the build command to `npm run build` and the
   output directory to `dist`.
4. Add the environment variable `VITE_API_BASE_URL` for the Production
   environment (and Preview if required), using the public Django API base URL,
   for example `https://your-api-host.example/api/v1`.
5. Deploy the project. Redeploy after changing this variable; Vite embeds it
   into the frontend build.

Vercel hosts the React frontend, not the Django service. Deploy Django
separately to a persistent Python web-service host, and point
`VITE_API_BASE_URL` at that service. Configure the Django
`DJANGO_CORS_ALLOWED_ORIGINS` value to include the deployed Vercel origin, and
set `DJANGO_ALLOWED_HOSTS` to the backend host. The frontend can load without
the API, but sign-in, trip planning, reports, and logs require a reachable
backend.
