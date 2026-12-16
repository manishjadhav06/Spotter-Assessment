# LogPilot-platform
## FMCSA Trip Planner & ELD Log Generator

## Project Objective

Build a modern full-stack web application using React and Django.

The application should accept trip information from users and automatically generate:

- Legal route plans
- Rest schedules
- Fuel stop schedules
- FMCSA-compliant Hours of Service calculations
- ELD Driver Daily Logs
- Printable and downloadable daily log sheets
- Interactive map visualizations

This application is intended for property-carrying truck drivers operating under FMCSA Hours of Service regulations.

The final hosted solution must have excellent UI/UX and a modern, responsive design.

---

# Required Inputs

Users must be able to enter:

1. Current Location
2. Pickup Location
3. Dropoff Location
4. Current Cycle Used Hours

Optional Inputs:

- Driver Name
- Truck Number
- Trailer Number
- Carrier Name

---

# Required Outputs

The software must generate:

1. Route map
2. Route distance
3. Route duration
4. Pickup information
5. Delivery information
6. Fuel stop locations
7. Rest stop locations
8. Overnight stop locations
9. Driver itinerary
10. Daily ELD log sheets
11. Multi-day log sheets for long trips
12. PDF export

---

# FMCSA Assumptions

Use the following assumptions exactly:

- Property-carrying driver
- 70 hours / 8 day cycle
- No adverse driving conditions
- Fueling at least once every 1000 miles
- Pickup consumes 1 hour
- Dropoff consumes 1 hour

---

# HOS Rules Engine

Implement:

## Driving Limits

- Maximum Driving Time = 11 hours

## Duty Limits

- Maximum Duty Window = 14 hours

## Rest Break Rule

- Mandatory 30 minute break after 8 cumulative driving hours

## Cycle Rule

- Maximum 70 hours in rolling 8 days

## Reset Rule

- 34 hour restart support

---

# User Types

## Driver

Can:

- Create trips
- Generate route plans
- View route maps
- View ELD logs
- Export PDFs

## Dispatcher

Can:

- Manage drivers
- Create trips
- Generate schedules
- Review compliance

## Admin

Can:

- Manage users
- Manage system settings
- View analytics
- Configure APIs

---

# Major Modules

## Authentication Module

- Login
- Register
- Password Reset
- JWT Authentication

## Trip Planning Module

- Route generation
- Distance calculation
- Duration calculation

## HOS Engine

- Driving calculations
- Duty calculations
- Compliance checks

## Stop Planning Engine

- Fuel stops
- Break stops
- Overnight stops

## Map Module

- Interactive route visualization
- Stop markers
- Route details

## ELD Generator

- Daily Logs
- Multi-Day Logs
- Compliance summaries

## PDF Engine

- Generate FMCSA-style logs
- Print-ready output
- PDF downloads

## Reporting Module

- Trip reports
- Driver reports
- Compliance reports

---

# Technical Requirements

Frontend:
- React
- Vite
- TypeScript
- TailwindCSS
- React Query
- React Router

Backend:
- Django 5
- Django REST Framework
- PostgreSQL
- JWT Authentication
- Celery
- Redis

Maps:
- OpenRouteService API

Storage:
- Cloudinary

---

# Deployment

Frontend:
- Vercel

Backend:
- Render

Database:
- Neon PostgreSQL

Redis:
- Upstash Redis

Storage:
- Cloudinary

CI/CD:
- GitHub Actions

---

# Responsiveness Requirements

Desktop:
- Full dashboard layout

Tablet:
- Collapsible navigation

Mobile:
- Full responsive experience

Support:
- 320px to 4K screens

Dark Mode:
- Required

Accessibility:
- WCAG AA