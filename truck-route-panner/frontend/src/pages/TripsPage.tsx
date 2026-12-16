import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, LoaderCircle, Search, SlidersHorizontal, Trash2, Truck } from "lucide-react";
import { Link } from "react-router-dom";

import { apiDelete, apiList, apiPatch } from "../api/client";
import { Card, EmptyState, ErrorNotice, LoadingState, PageHeading, StatusPill } from "../components/ui";
import { formatDateTime, formatNumber } from "../lib/format";
import { useAuthStore } from "../stores/authStore";
import type { Trip } from "../types/api";

type FilterStatus = "all" | Trip["status"];
type EditableStatus = Extract<Trip["status"], "planned" | "in_progress" | "completed">;

const editableStatuses: { value: EditableStatus; label: string }[] = [
  { value: "planned", label: "Planned" },
  { value: "in_progress", label: "In progress" },
  { value: "completed", label: "Completed" },
];

const statusLabels: Record<Trip["status"], string> = {
  draft: "Draft",
  planned: "Planned",
  in_progress: "In progress",
  completed: "Completed",
  cancelled: "Cancelled",
};

export function TripsPage() {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<FilterStatus>("all");
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const tripsQuery = useQuery({
    queryKey: ["trips"],
    queryFn: () => apiList<Trip>("/trips/"),
  });
  const deleteTripMutation = useMutation({
    mutationFn: (tripId: string) => apiDelete(`/trips/${tripId}/`),
    onSuccess: async (_data, tripId) => {
      queryClient.removeQueries({ queryKey: ["trip", tripId] });
      queryClient.removeQueries({ queryKey: ["trip-logs", tripId] });
      queryClient.removeQueries({ queryKey: ["log-svg"] });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trips"] }),
        queryClient.invalidateQueries({ queryKey: ["report-trips"] }),
        queryClient.invalidateQueries({ queryKey: ["report-compliance"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
      ]);
    },
  });
  const statusMutation = useMutation({
    mutationFn: ({ tripId, status }: { tripId: string; status: EditableStatus }) =>
      apiPatch<{ trip_id: string }>(`/trips/${tripId}/`, { status }),
    onSuccess: async (_trip, { tripId }) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trip", tripId] }),
        queryClient.invalidateQueries({ queryKey: ["trips"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] }),
        queryClient.invalidateQueries({ queryKey: ["report-trips"] }),
      ]);
    },
  });
  const canManageTrip = (trip: Trip) =>
    user?.role === "admin" || trip.created_by === user?.id;
  const confirmDeleteTrip = (trip: Trip) => {
    const confirmed = window.confirm(
      `Permanently delete this trip and its route, stops, HOS analysis, and logs?\n\n${trip.current_location} → ${trip.dropoff_location}`,
    );
    if (!confirmed) return;
    deleteTripMutation.reset();
    deleteTripMutation.mutate(trip.id);
  };
  const filteredTrips = useMemo(() => {
    const trips = tripsQuery.data ?? [];
    const normalizedQuery = query.trim().toLowerCase();
    return trips.filter((trip) => {
      const matchesStatus = statusFilter === "all" || trip.status === statusFilter;
      const searchable = [
        trip.current_location,
        trip.pickup_location,
        trip.dropoff_location,
        trip.driver?.user.name ?? "",
      ].join(" ").toLowerCase();
      return matchesStatus && (!normalizedQuery || searchable.includes(normalizedQuery));
    });
  }, [query, statusFilter, tripsQuery.data]);

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="TRIP CONTROL"
        title="Your trips"
        description="Browse routes, delivery timing and HOS plans in one place."
        action={
          <Link className="button button-primary" to="/planner">
            <Truck size={17} /> New trip
          </Link>
        }
      />

      <Card className="trips-card">
        <div className="list-toolbar">
          <div className="list-toolbar-title">
            <div className="toolbar-icon"><SlidersHorizontal size={17} /></div>
            <div>
              <strong>Trip board</strong>
              <span>{tripsQuery.data?.length ?? 0} plans in this view</span>
            </div>
          </div>
          <div className="list-filters">
            <label className="search-field">
              <Search size={16} aria-hidden="true" />
              <input
                type="search"
                placeholder="Search routes or drivers"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                aria-label="Search trips"
              />
            </label>
            <select
              className="select-control"
              aria-label="Filter by trip status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value as FilterStatus)}
            >
              <option value="all">All statuses</option>
              <option value="planned">Planned</option>
              <option value="in_progress">In progress</option>
              <option value="draft">Draft</option>
              <option value="completed">Completed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
        </div>

        {tripsQuery.isPending ? (
          <LoadingState label="Loading your trips" />
        ) : tripsQuery.isError ? (
          <ErrorNotice message={tripsQuery.error.message} onRetry={() => void tripsQuery.refetch()} />
        ) : filteredTrips.length === 0 ? (
          <EmptyState
            title={query || statusFilter !== "all" ? "No trips match those filters" : "Your trip board is ready"}
            description={query || statusFilter !== "all"
              ? "Try a different search or status."
              : "Build your first route plan to see its schedule and stops here."}
            action={(!query && statusFilter === "all")
              ? <Link className="button button-primary button-small" to="/planner">Plan a trip</Link>
              : undefined}
          />
        ) : (
          <>
            {deleteTripMutation.isError && (
              <ErrorNotice
                title="Trip couldn't be deleted"
                message={deleteTripMutation.error.message}
              />
            )}
            {statusMutation.isError && (
              <ErrorNotice
                title="Trip status couldn't be updated"
                message={statusMutation.error.message}
              />
            )}
            <div className="table-scroll">
              <table className="data-table trips-table">
                <thead>
                  <tr>
                    <th>Route</th>
                    <th>Driver</th>
                    <th>Distance</th>
                    <th>Delivery estimate</th>
                    <th>HOS plan</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTrips.map((trip) => (
                    <tr key={trip.id}>
                      <td>
                        <Link className="table-primary" to={`/trips/${trip.id}`}>
                          <span className="route-points">
                            <i />
                            <i />
                          </span>
                          <span>
                            <strong>{trip.current_location} → {trip.dropoff_location}</strong>
                            <small>Pickup in {trip.pickup_location}</small>
                          </span>
                        </Link>
                      </td>
                      <td>{trip.driver?.user.name ?? "Unassigned"}</td>
                      <td>{trip.route ? `${formatNumber(trip.route.distance_miles)} mi` : "—"}</td>
                      <td>{formatDateTime(trip.route?.estimated_arrival_at)}</td>
                      <td>
                        {trip.hos_analysis ? (
                          <span className={`compliance-label ${trip.hos_analysis.is_compliant ? "compliance-good" : "compliance-bad"}`}>
                            <i /> {trip.hos_analysis.is_compliant ? "Within limits" : "Review"}
                          </span>
                        ) : "Not calculated"}
                      </td>
                      <td>
                        <div className="trip-status-control">
                          <StatusPill status={trip.status} />
                          {canManageTrip(trip) && (
                            <select
                              className="select-control trip-status-select"
                              aria-label={`Change status for ${trip.current_location} to ${trip.dropoff_location}`}
                              value={trip.status}
                              disabled={statusMutation.isPending}
                              onChange={(event) => {
                                const nextStatus = event.target.value as Trip["status"];
                                if (editableStatuses.some((option) => option.value === nextStatus)) {
                                  statusMutation.mutate({
                                    tripId: trip.id,
                                    status: nextStatus as EditableStatus,
                                  });
                                }
                              }}
                            >
                              {!editableStatuses.some((option) => option.value === trip.status) && (
                                <option value={trip.status}>{statusLabels[trip.status]}</option>
                              )}
                              {editableStatuses.map((option) => (
                                <option value={option.value} key={option.value}>{option.label}</option>
                              ))}
                            </select>
                          )}
                        </div>
                      </td>
                      <td>
                        <div className="trip-row-actions">
                          <Link className="table-open" to={`/trips/${trip.id}`} aria-label={`View trip from ${trip.current_location} to ${trip.dropoff_location}`}>
                            <ArrowRight size={16} />
                          </Link>
                          {canManageTrip(trip) && (
                            <button
                              className="button button-danger button-small"
                              type="button"
                              aria-label={`Delete trip from ${trip.current_location} to ${trip.dropoff_location}`}
                              disabled={deleteTripMutation.isPending}
                              onClick={() => confirmDeleteTrip(trip)}
                            >
                              {deleteTripMutation.isPending && deleteTripMutation.variables === trip.id ? (
                                <LoaderCircle size={14} className="spin-icon" aria-hidden="true" />
                              ) : (
                                <Trash2 size={14} aria-hidden="true" />
                              )}
                              {deleteTripMutation.isPending && deleteTripMutation.variables === trip.id
                                ? "Deleting…"
                                : "Delete"}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
