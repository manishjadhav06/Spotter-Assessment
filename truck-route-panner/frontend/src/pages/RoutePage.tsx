import { ArrowLeft, ArrowUpRight, Clock3, Fuel, MapPinned, Moon, Route as RouteIcon } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { apiGet, apiPost } from "../api/client";
import { RouteMap } from "../components/RouteMap";
import { Card, ErrorNotice, LoadingState, PageHeading } from "../components/ui";
import { formatDateTime, formatNumber, stopLabel } from "../lib/format";
import type { Stop, Trip } from "../types/api";

function RouteStat({ icon: Icon, label, value }: { icon: typeof RouteIcon; label: string; value: string }) {
  return (
    <div className="route-stat-card">
      <span className="route-stat-icon"><Icon size={17} /></span>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

export function RoutePage() {
  const { tripId = "" } = useParams();
  const queryClient = useQueryClient();
  const tripQuery = useQuery({
    queryKey: ["trip", tripId],
    queryFn: () => apiGet<Trip>(`/trips/${tripId}/`),
    enabled: Boolean(tripId),
  });
  const recalculateMutation = useMutation({
    mutationFn: () => apiPost(`/trips/${tripId}/calculate-route/`, {}),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trip", tripId] }),
        queryClient.invalidateQueries({ queryKey: ["trips"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
      ]);
    },
  });
  if (tripQuery.isPending) return <LoadingState label="Loading route map" />;
  if (tripQuery.isError) {
    return <ErrorNotice message={tripQuery.error.message} onRetry={() => void tripQuery.refetch()} />;
  }
  const trip = tripQuery.data;
  const stops = [...trip.stops].sort((a, b) => a.sequence - b.sequence);
  const fuelStops = stops.filter((stop) => stop.stop_type === "fuel");
  const restStops = stops.filter((stop) => stop.stop_type === "break" || stop.stop_type === "overnight");

  return (
    <div className="page-stack">
      <Link to={`/trips/${trip.id}`} className="back-link"><ArrowLeft size={15} /> Trip details</Link>
      <PageHeading
        eyebrow="ROUTE VIEWER"
        title="The full route"
        description={`${trip.current_location} → ${trip.pickup_location} → ${trip.dropoff_location}`}
        action={
          <div className="route-page-actions">
            <button
              type="button"
              className="button button-secondary button-small"
              onClick={() => recalculateMutation.mutate()}
              disabled={recalculateMutation.isPending}
            >
              <RouteIcon size={15} />
              {recalculateMutation.isPending
                ? "Recalculating…"
                : trip.route
                  ? "Recalculate route"
                  : "Calculate route"}
            </button>
          <Link className="button button-secondary button-small" to={`/trips/${trip.id}`}>
            Trip details <ArrowUpRight size={15} />
          </Link>
          </div>
        }
      />
      {recalculateMutation.isError && (
        <ErrorNotice
          message={recalculateMutation.error.message}
          onRetry={() => recalculateMutation.mutate()}
        />
      )}

      <div className="route-view-layout">
        <Card className="route-map-large-card">
          <div className="map-topline">
            <div><MapPinned size={17} /><strong>Route & stop markers</strong></div>
            <span className="map-provider">OpenStreetMap</span>
          </div>
          <RouteMap trip={trip} height={590} />
        </Card>
        <aside className="route-side-panel">
          <div className="route-stats-grid">
            <RouteStat icon={RouteIcon} label="Distance" value={trip.route ? `${formatNumber(trip.route.distance_miles)} mi` : "—"} />
            <RouteStat icon={Clock3} label="Driving time" value={trip.route ? `${formatNumber(trip.route.duration_hours, 1)}h` : "—"} />
            <RouteStat icon={Fuel} label="Fuel markers" value={String(fuelStops.length)} />
            <RouteStat icon={Moon} label="Rest stops" value={String(restStops.length)} />
          </div>
          <Card className="route-schedule-card">
            <span className="eyebrow">ESTIMATED TIMING</span>
            <div className="route-endpoint">
              <i className="endpoint-dot endpoint-start" />
              <div><small>Departure</small><strong>{formatDateTime(trip.route?.estimated_departure_at, trip.route?.schedule_timezone)}</strong></div>
            </div>
            <div className="route-endpoint">
              <i className="endpoint-dot endpoint-end" />
              <div><small>Delivery arrival</small><strong>{formatDateTime(trip.route?.estimated_arrival_at, trip.route?.schedule_timezone)}</strong></div>
            </div>
          </Card>
          <Card className="route-stop-list-card">
            <div className="route-stop-list-head">
              <div><span className="eyebrow">ITINERARY</span><h2>{stops.length} planned stops</h2></div>
              <span className="route-stop-list-icon"><MapPinned size={17} /></span>
            </div>
            <div className="route-stop-list">
              {stops.length === 0 ? (
                <p className="muted-copy">Calculate a route to see its pickup, fuel, rest and delivery markers.</p>
              ) : stops.map((stop: Stop) => (
                <div className="route-stop-row" key={stop.id}>
                  <span className={`route-stop-type route-stop-type-${stop.stop_type}`} />
                  <div>
                    <strong>{stop.name || stopLabel(stop.stop_type)}</strong>
                    <span>{stop.address || stopLabel(stop.stop_type)}</span>
                  </div>
                  <small>{formatNumber(stop.miles_from_start ?? 0)} mi</small>
                </div>
              ))}
            </div>
          </Card>
        </aside>
      </div>
    </div>
  );
}
