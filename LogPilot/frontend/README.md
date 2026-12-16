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
