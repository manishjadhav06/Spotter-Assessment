import type { DecimalValue, StopType, Trip } from "../types/api";

export function numeric(value: DecimalValue | null | undefined): number {
  if (value === null || value === undefined) return 0;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

export function formatNumber(value: DecimalValue, fractionDigits = 0): string {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: fractionDigits,
    minimumFractionDigits: fractionDigits,
  }).format(numeric(value));
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "Not scheduled";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Not scheduled"
    : new Intl.DateTimeFormat("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      }).format(date);
}

export function formatDateTime(
  value: string | null | undefined,
  timeZone?: string,
): string {
  if (!value) return "Not scheduled";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Not scheduled"
    : new Intl.DateTimeFormat("en-US", {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        timeZone,
      }).format(date);
}

export function tripProgress(trip: Trip): number {
  if (trip.status === "completed") return 100;
  if (trip.status === "in_progress") return 85;
  if (trip.status === "planned") return 68;
  return 12;
}

export function stopLabel(type: StopType): string {
  const labels: Record<StopType, string> = {
    fuel: "Fuel",
    break: "Rest break",
    overnight: "Overnight",
    pickup: "Pickup",
    dropoff: "Drop-off",
  };
  return labels[type];
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}
