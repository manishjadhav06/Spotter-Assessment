import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Clock3,
  FileText,
  Fuel,
  MapPin,
  Moon,
  RefreshCw,
  Route as RouteIcon,
  Save,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { apiGet, apiPatch, apiPost } from "../api/client";
import { RouteMap } from "../components/RouteMap";
import { Card, ErrorNotice, LoadingState, PageHeading, StatusPill } from "../components/ui";
import { formatDateTime, formatNumber, stopLabel } from "../lib/format";
import { useAuthStore } from "../stores/authStore";
import type { Trip } from "../types/api";

const activityLabels: Record<string, string> = {
  off_duty_prior: "Off Duty (prior to trip start)",
  pre_trip_inspection: "Pre-trip inspection",
  driving: "Driving",
  pickup: "Pickup",
  rest_break: "30-minute break (§395.3 rest break)",
  overnight_rest: "10-hour rest (daily reset)",
  fuel_stop: "Fuel stop",
  cycle_restart: "34-hour cycle restart",
  dropoff: "Drop-off",
  off_duty_remainder: "Off Duty (remainder of day)",
};

const dutyStatusLabels: Record<string, string> = {
  off_duty: "Off Duty",
  sleeper: "Sleeper Berth",
  driving: "Driving",
  on_duty: "On Duty",
};

function formatScheduleTime(
  scheduleStartAt: string,
  hours: number,
  timeZone: string,
): string {
  const date = new Date(new Date(scheduleStartAt).getTime() + hours * 3_600_000);
  if (Number.isNaN(date.getTime())) return "Not scheduled";
  return new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone,
  }).format(date);
}

export function TripDetailPage() {
  const { tripId = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const [shippingDocumentNumbers, setShippingDocumentNumbers] = useState("");
  const [shipperCommodity, setShipperCommodity] = useState("");
  const tripQuery = useQuery({
    queryKey: ["trip", tripId],
    queryFn: () => apiGet<Trip>(`/trips/${tripId}/`),
    enabled: Boolean(tripId),
  });
  useEffect(() => {
    if (!tripQuery.data) return;
    setShippingDocumentNumbers(tripQuery.data.shipping_document_numbers);
    setShipperCommodity(tripQuery.data.shipper_commodity);
  }, [tripQuery.data]);
  const calculateMutation = useMutation({
    mutationFn: () => apiPost(`/trips/${tripId}/calculate-route/`, {}),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trip", tripId] }),
        queryClient.invalidateQueries({ queryKey: ["trips"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
      ]);
    },
  });
  const logsMutation = useMutation({
    mutationFn: () =>
      apiPost(`/trips/${tripId}/generate-logs/`, {
        timezone_name: tripQuery.data?.route?.schedule_timezone || "UTC",
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["trip-logs", tripId] });
      navigate(`/logs?trip=${tripId}`);
    },
  });
  const shipmentMutation = useMutation({
    mutationFn: () =>
      apiPatch<{ trip_id: string }>(`/trips/${tripId}/`, {
        shipping_document_numbers: shippingDocumentNumbers.trim(),
        shipper_commodity: shipperCommodity.trim(),
      }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trip", tripId] }),
        queryClient.invalidateQueries({ queryKey: ["trips"] }),
      ]);
    },
  });

  if (tripQuery.isPending) return <LoadingState label="Loading trip details" />;
  if (tripQuery.isError) {
    return <ErrorNotice message={tripQuery.error.message} onRetry={() => void tripQuery.refetch()} />;
  }
  const trip = tripQuery.data;
  const canEditTrip = user?.role === "admin" || trip.created_by === user?.id;
  const stops = [...trip.stops].sort((a, b) => a.sequence - b.sequence);
  const scheduleStartAt =
    trip.route?.schedule_start_at || trip.route?.estimated_departure_at;
  const scheduleTimezone = trip.route?.schedule_timezone || "UTC";

  return (
    <div className="page-stack">
      <Link to="/trips" className="back-link"><ArrowLeft size={15} /> All trips</Link>
      <PageHeading
        eyebrow="TRIP OVERVIEW"
        title={`${trip.current_location} to ${trip.dropoff_location}`}
        description={`Pickup at ${trip.pickup_location} · Created ${formatDateTime(trip.created_at)}`}
        action={<StatusPill status={trip.status} />}
      />

      <div className="trip-overview-grid">
        <Card className="trip-route-panel">
          <div className="trip-panel-heading">
            <div>
              <span className="eyebrow">ROUTE SNAPSHOT</span>
              <h2>{trip.route ? "A plan with room to breathe." : "Your route is ready to calculate."}</h2>
            </div>
            {trip.route && (
              <Link className="button button-secondary button-small" to={`/trips/${trip.id}/route`}>
                Full route <ArrowRight size={15} />
              </Link>
            )}
          </div>
          <div className="trip-map-wrap">
            <RouteMap trip={trip} height={320} />
          </div>
          {trip.route ? (
            <div className="route-stat-strip">
              <div><span>Route distance</span><strong>{formatNumber(trip.route.distance_miles)} mi</strong></div>
              <div><span>Wheel time</span><strong>{formatNumber(trip.route.duration_hours, 1)} hrs</strong></div>
              <div><span>Estimated delivery</span><strong>{formatDateTime(trip.route.estimated_arrival_at, scheduleTimezone)}</strong></div>
            </div>
          ) : (
            <button
              className="button button-primary"
              onClick={() => calculateMutation.mutate()}
              disabled={calculateMutation.isPending}
            >
              <RouteIcon size={16} />
              {calculateMutation.isPending ? "Calculating route…" : "Calculate route"}
            </button>
          )}
          {calculateMutation.isError && (
            <ErrorNotice message={calculateMutation.error.message} onRetry={() => calculateMutation.mutate()} />
          )}
        </Card>

        <Card className="hos-panel">
          <div className="trip-panel-heading">
            <div>
              <span className="eyebrow">HOURS OF SERVICE</span>
              <h2>Driver readiness</h2>
            </div>
            <ShieldCheck className="hos-shield" size={22} />
          </div>
          {trip.hos_analysis ? (
            <>
              <div className={`compliance-callout ${trip.hos_analysis.is_compliant ? "compliance-callout-good" : "compliance-callout-bad"}`}>
                <span className="compliance-status-dot" />
                <div>
                  <strong>{trip.hos_analysis.is_compliant ? "Plan within HOS limits" : "Review this plan"}</strong>
                  <span>{trip.hos_analysis.is_compliant ? "Planning estimate only; verify prior duty history before dispatch." : trip.hos_analysis.violations.join(", ")}</span>
                </div>
              </div>
              <div className="hos-metrics">
                <div><span>Driving planned</span><strong>{formatNumber(trip.hos_analysis.planned_driving_hours, 1)}h</strong></div>
                <div><span>Cycle left</span><strong>{formatNumber(trip.hos_analysis.remaining_cycle_hours, 1)}h</strong></div>
                <div><span>Breaks</span><strong>{trip.hos_analysis.required_break_count}</strong></div>
                <div><span>Daily rests</span><strong>{trip.hos_analysis.required_overnight_rest_count}</strong></div>
              </div>
            </>
          ) : (
            <div className="hos-empty">
              <Clock3 size={22} />
              <strong>HOS analysis not available</strong>
              <span>Calculate the route to build a compliant drive schedule.</span>
            </div>
          )}
          <div className="hos-cycle-line">
            <div><span>Cycle hours already used</span><strong>{formatNumber(trip.cycle_hours_used, 1)}h <small>/ 70h</small></strong></div>
            <div className="cycle-bar"><span style={{ width: `${Math.min(Number(trip.cycle_hours_used) / 70 * 100, 100)}%` }} /></div>
          </div>
          <div className="trip-actions">
            {trip.route && (
              <button
                className="button button-secondary"
                onClick={() => calculateMutation.mutate()}
                disabled={calculateMutation.isPending}
              >
                <RefreshCw size={16} className={calculateMutation.isPending ? "spin-icon" : ""} />
                Recalculate
              </button>
            )}
            <button
              className="button button-primary"
              onClick={() => logsMutation.mutate()}
              disabled={!trip.hos_analysis || logsMutation.isPending}
            >
              <FileText size={16} />
              {logsMutation.isPending ? "Generating logs…" : "Generate ELD logs"}
            </button>
          </div>
          {logsMutation.isError && (
            <ErrorNotice message={logsMutation.error.message} onRetry={() => logsMutation.mutate()} />
          )}
        </Card>
      </div>

      {trip.hos_analysis && scheduleStartAt && (
        <Card className="hos-schedule-panel">
          <div className="trip-panel-heading">
            <div>
              <span className="eyebrow">DUTY STATUS PLAN</span>
              <h2>Planned HOS schedule</h2>
            </div>
            <span className="stop-count">{trip.hos_analysis.schedule.length} events</span>
          </div>
          <p className="hos-schedule-note">
            Times use the saved home-terminal timezone ({scheduleTimezone}).
            The 30-minute pre-trip and fuel durations are planning assumptions,
            not fixed FMCSA requirements. This plan assumes the driver is off
            duty until pre-trip; confirm that against the driver's actual logs.
            Continuous rests are shown as one activity; daily logs split them at
            the configured log-day boundary.
          </p>
          <div className="hos-schedule-list">
            {trip.hos_analysis.schedule.map((event, index) => (
              <div className="hos-schedule-row" key={`${event.activity}-${index}`}>
                <span className="hos-schedule-number">{index + 1}</span>
                <div className="hos-schedule-copy">
                  <strong>{activityLabels[event.activity] || event.activity}</strong>
                  <span>{dutyStatusLabels[event.duty_status] || event.duty_status}</span>
                </div>
                <div className="hos-schedule-time">
                  <strong>{event.duration_hours.toFixed(2)}h</strong>
                  <span>
                    {formatScheduleTime(
                      scheduleStartAt,
                      event.start_hour,
                      scheduleTimezone,
                    )}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="shipment-details-panel">
        <div className="trip-panel-heading">
          <div>
            <span className="eyebrow">LOAD DETAILS</span>
            <h2>Shipment details</h2>
          </div>
        </div>
        {shipmentMutation.isError && (
          <ErrorNotice message={shipmentMutation.error.message} />
        )}
        {canEditTrip ? (
          <form
            className="shipment-details-form"
            onSubmit={(event) => {
              event.preventDefault();
              shipmentMutation.mutate();
            }}
          >
            <div className="form-grid-two">
              <label className="field">
                <span>Shipping document number(s)</span>
                <input
                  value={shippingDocumentNumbers}
                  maxLength={255}
                  placeholder="BOL or other shipping document numbers"
                  onChange={(event) => setShippingDocumentNumbers(event.target.value)}
                />
              </label>
              <label className="field">
                <span>Shipper and commodity</span>
                <input
                  value={shipperCommodity}
                  maxLength={255}
                  placeholder="Example: Acme Foods - frozen produce"
                  onChange={(event) => setShipperCommodity(event.target.value)}
                />
              </label>
            </div>
            <div className="settings-form-footer">
              <span>Regenerate the daily logs to refresh their report details.</span>
              <button
                className="button button-primary button-small"
                disabled={shipmentMutation.isPending}
              >
                <Save size={14} />
                {shipmentMutation.isPending ? "Saving…" : "Save shipment details"}
              </button>
            </div>
          </form>
        ) : (
          <p className="shipment-details-readonly">
            Document numbers: {trip.shipping_document_numbers || "Not provided"}
            {" · "}
            Shipper and commodity: {trip.shipper_commodity || "Not provided"}
          </p>
        )}
      </Card>

      <Card className="stops-panel">
        <div className="trip-panel-heading">
          <div>
            <span className="eyebrow">ON THE WAY</span>
            <h2>Planned stops</h2>
          </div>
          <span className="stop-count">{stops.length} stops</span>
        </div>
        {stops.length === 0 ? (
          <div className="stops-empty">Stops appear when route calculation is complete.</div>
        ) : (
          <div className="stop-timeline">
            {stops.map((stop, index) => {
              const isFuel = stop.stop_type === "fuel";
              const isRest = stop.stop_type === "break" || stop.stop_type === "overnight";
              const Icon = isFuel ? Fuel : isRest ? Moon : MapPin;
              return (
                <div className="stop-timeline-item" key={stop.id}>
                  <div className={`stop-icon stop-icon-${stop.stop_type}`}><Icon size={16} /></div>
                  <div className="stop-timeline-copy">
                    <strong>{stop.name || stopLabel(stop.stop_type)}</strong>
                    <span>{stop.address || stopLabel(stop.stop_type)} · {formatNumber(stop.miles_from_start ?? 0)} mi from start</span>
                  </div>
                  <div className="stop-timeline-time">
                      <span>{formatDateTime(stop.arrival_at, scheduleTimezone)}</span>
                    {stop.duration_minutes > 0 && <small>{stop.duration_minutes} min stop</small>}
                  </div>
                  {index < stops.length - 1 && <span className="stop-connector" />}
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <div className="trip-meta-row">
        <span><CalendarDays size={14} /> Updated {formatDateTime(trip.updated_at)}</span>
        <span>Trip ID {trip.id.slice(0, 8).toUpperCase()}</span>
      </div>
    </div>
  );
}
