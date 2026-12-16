# UI/UX Specification

## Design Direction

DO NOT build an old-style trucking application.

DO NOT clone existing ELD software.

Create a modern SaaS dashboard experience similar to:

- Linear
- Stripe Dashboard
- Notion
- Ramp
- Retool

Use:

- Clean spacing
- Card layouts
- Smooth animations
- Modern typography
- Mobile-first approach

---

# Theme

Primary Color:
#2563EB

Success:
#16A34A

Warning:
#F59E0B

Danger:
#DC2626

Background:
Light and Dark Mode

---

# Page Structure

## Login Page

Elements:

- Logo
- Welcome Message
- Email
- Password
- Login Button

Responsive:
- Centered card
- Mobile optimized

---

## Dashboard

Widgets:

- Active Trips
- Miles Planned
- Remaining Hours
- Compliance %

Charts:

- Weekly Usage
- Driving Hours
- Trip Statistics

Map Preview Section

Recent Trips Table

---

## Trip Planner Page

LEFT PANEL

Input Form:

- Current Location
- Pickup Location
- Dropoff Location
- Current Cycle Used

RIGHT PANEL

Map Preview

Live Route Summary

Buttons:

- Calculate Trip
- Generate Logs

---

## Trip Details Page

Trip Information

Route Information

Distance

ETA

Cycle Usage

Compliance Status

Stops Timeline

---

## Route Visualization Page

Full Screen Map

Display:

- Route
- Pickup Marker
- Delivery Marker
- Fuel Stops
- Rest Stops
- Overnight Stops

Side Panel:

- Distance
- Duration
- Stops

---

## ELD Log Viewer

Display generated logs.

Features:

- Previous Day
- Next Day
- Zoom
- Download PDF
- Download PNG
- Print

Render daily logs using SVG.

The layout should resemble the FMCSA Driver Daily Log format but use a modern visual style and not simply copy the paper form. The source paper-style log is shown in the provided reference image and assessment material. turn4search1

---

## Reports Page

Filters:

- Driver
- Date Range
- Status

Reports:

- Trip Report
- Compliance Reports
- Driver Reports

Export:

- CSV
- PDF

---

## Settings Page

Profile Settings

Notification Settings

Map API Settings

System Preferences

Dark Mode Toggle

---

# Mobile Requirements

Bottom Navigation

Pages:

- Dashboard
- Trip Planner
- Trips
- Logs
- Profile

Touch Friendly Controls

Map Responsive Support

Mobile Optimized Tables

---

# Accessibility

Keyboard Navigation

Screen Reader Support

Color Contrast Compliance

Focus States

---

# Animations

Use Framer Motion

Include:

- Page transition
- Card hover animation
- Loading skeletons
- Smooth modals

Avoid excessive animation.

---

# Copilot Instructions

Generate:

- Production-ready code
- TypeScript everywhere
- Reusable components
- Responsive design
- Clean architecture

Do not generate placeholder screens.

Create complete working pages.

Follow modern SaaS UI design standards.

All screens must be fully responsive and optimized for desktop, tablet and mobile devices.