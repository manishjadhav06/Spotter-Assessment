import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, CalendarDays, Clock3, Printer, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { apiList, apiPatch, apiPost } from "../api/client";
import { LogSvgPreview } from "../components/LogSvgPreview";
import { Card, EmptyState, ErrorNotice, LoadingState, PageHeading } from "../components/ui";
import { formatDate, formatDateTime, formatNumber } from "../lib/format";
import { useAuthStore } from "../stores/authStore";
import type { DailyLog, DutyEvent, Trip } from "../types/api";

const dutyStatusLabels: Record<DutyEvent["status"], string> = {
  off_duty: "Off duty",
  sleeper: "Sleeper berth",
  driving: "Driving",
  on_duty: "On duty, not driving",
};

function StatusSummary({ label, hours, tone }: { label: string; hours: string; tone: string }) {
  return (
    <div className="log-status-summary">
      <span className={`log-status-key log-status-key-${tone}`} />
      <span>{label}</span>
      <strong>{hours}h</strong>
    </div>
  );
}

export function LogbookPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [zoom, setZoom] = useState(1);
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const [locationDrafts, setLocationDrafts] = useState<Record<number, string>>({});
  const tripsQuery = useQuery({
    queryKey: ["trips"],
    queryFn: () => apiList<Trip>("/trips/"),
  });
  const selectedTripId = searchParams.get("trip") ?? tripsQuery.data?.[0]?.id ?? "";
  const selectedTrip = tripsQuery.data?.find((trip) => trip.id === selectedTripId);
  const logsQuery = useQuery({
    queryKey: ["trip-logs", selectedTripId],
    queryFn: () => apiList<DailyLog>(`/trips/${selectedTripId}/logs/`),
    enabled: Boolean(selectedTripId),
  });
  const logs = useMemo(
    () => [...(logsQuery.data ?? [])].sort((a, b) => a.log_date.localeCompare(b.log_date)),
    [logsQuery.data],
  );
  const [selectedIndex, setSelectedIndex] = useState(0);
  useEffect(() => setSelectedIndex(0), [selectedTripId]);
  useEffect(() => {
    setSelectedIndex((index) => Math.min(index, Math.max(logs.length - 1, 0)));
  }, [logs.length]);

  const generateMutation = useMutation({
    mutationFn: () =>
      apiPost(`/trips/${selectedTripId}/generate-logs/`, {
        timezone_name: selectedTrip?.route?.schedule_timezone || "UTC",
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["trip-logs", selectedTripId] });
      setSelectedIndex(0);
    },
  });
  const updateLocationMutation = useMutation({
    mutationFn: ({
      logId,
      eventId,
      location,
    }: {
      logId: number;
      eventId: number;
      location: string;
    }) => apiPatch<DutyEvent>(`/logs/${logId}/events/${eventId}/`, { location }),
    onSuccess: async (event) => {
      setLocationDrafts((drafts) => ({
        ...drafts,
        [event.id]: event.location,
      }));
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["trip-logs", selectedTripId] }),
        queryClient.invalidateQueries({ queryKey: ["log-svg"] }),
      ]);
    },
  });
  const selectedLog = logs[selectedIndex];
  const canEditLog =
    user?.role === "admin" ||
    selectedTrip?.created_by === user?.id ||
    selectedLog?.driver?.user.id === user?.id;
  const missingEventLocations = selectedLog
    ? selectedLog.duty_events.filter((event) => !event.location.trim())
    : [];

  function chooseTrip(tripId: string) {
    setSearchParams(tripId ? { trip: tripId } : {});
    setSelectedIndex(0);
  }

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="DRIVER LOGBOOK"
        title="Daily duty logs"
        description="Review the trip schedule as a clear, day-by-day duty status sheet."
        action={
          <button
            className="button button-primary"
            onClick={() => generateMutation.mutate()}
            disabled={!selectedTripId || generateMutation.isPending}
          >
            <RefreshCw size={16} className={generateMutation.isPending ? "spin-icon" : ""} />
            {generateMutation.isPending ? "Generating logs…" : "Generate logs"}
          </button>
        }
      />

      {tripsQuery.isPending ? (
        <LoadingState label="Finding your trips" />
      ) : tripsQuery.isError ? (
        <ErrorNotice message={tripsQuery.error.message} onRetry={() => void tripsQuery.refetch()} />
      ) : tripsQuery.data.length === 0 ? (
        <Card>
          <EmptyState title="No trips to log yet" description="Create a route plan first. Its HOS schedule can then become a daily log." />
        </Card>
      ) : (
        <>
          <div className="logbook-toolbar">
            <label className="log-trip-select">
              <span>Trip</span>
              <select value={selectedTripId} onChange={(event) => chooseTrip(event.target.value)}>
                {tripsQuery.data.map((trip) => (
                  <option value={trip.id} key={trip.id}>
                    {trip.current_location} → {trip.dropoff_location}
                  </option>
                ))}
              </select>
            </label>
            {selectedTrip?.route && (
              <div className="log-trip-meta">
                <span>{formatNumber(selectedTrip.route.distance_miles)} mi</span>
                <i />
                <span>{selectedTrip.driver?.user.name ?? "Driver"}</span>
              </div>
            )}
          </div>

          {logsQuery.isPending ? (
            <LoadingState label="Loading daily logs" />
          ) : logsQuery.isError ? (
            <ErrorNotice message={logsQuery.error.message} onRetry={() => void logsQuery.refetch()} />
          ) : logs.length === 0 ? (
            <Card>
              <EmptyState
                title="This trip has no daily logs yet"
                description="Generate logs from its stored HOS schedule. A calculated route is required first."
                action={
                  <button
                    className="button button-primary button-small"
                    onClick={() => generateMutation.mutate()}
                    disabled={generateMutation.isPending}
                  >
                    Generate ELD logs
                  </button>
                }
              />
            </Card>
          ) : (
            <>
              {generateMutation.isError && <ErrorNotice message={generateMutation.error.message} onRetry={() => generateMutation.mutate()} />}
              <div className="log-viewer-toolbar">
                <div className="log-day-switcher">
                  <button
                    className="icon-button"
                    aria-label="Previous log day"
                    onClick={() => setSelectedIndex((index) => Math.max(0, index - 1))}
                    disabled={selectedIndex === 0}
                  >
                    <ArrowLeft size={17} />
                  </button>
                  <div><CalendarDays size={16} /><strong>{formatDate(selectedLog.log_date)}</strong><span>Day {selectedIndex + 1} of {logs.length}</span></div>
                  <button
                    className="icon-button"
                    aria-label="Next log day"
                    onClick={() => setSelectedIndex((index) => Math.min(logs.length - 1, index + 1))}
                    disabled={selectedIndex === logs.length - 1}
                  >
                    <ArrowRight size={17} />
                  </button>
                </div>
                <div className="log-viewer-actions">
                  <div className="zoom-control" aria-label="Log preview zoom">
                    <button onClick={() => setZoom((value) => Math.max(0.7, value - 0.1))} aria-label="Zoom out">−</button>
                    <span>{Math.round(zoom * 100)}%</span>
                    <button onClick={() => setZoom((value) => Math.min(1.3, value + 0.1))} aria-label="Zoom in">+</button>
                  </div>
                  <button className="button button-secondary button-small" onClick={() => window.print()}>
                    <Printer size={15} /> Print
                  </button>
                </div>
              </div>

              <Card className="log-sheet-card printable-log">
                <div className="log-sheet-heading">
                  <div>
                    <span className="eyebrow">DRIVER DAILY LOG</span>
                    <h2>{selectedLog.driver_name || "Driver"} <span>·</span> {formatDate(selectedLog.log_date)}</h2>
                    <p>{selectedLog.carrier_name || "Carrier not specified"} · Truck {selectedLog.truck_number || "—"} · Trailer {selectedLog.trailer_number || "—"}</p>
                  </div>
                  <div className="log-timezone"><Clock3 size={14} /> {selectedLog.timezone_name}</div>
                </div>
                <div
                  className="log-image-zoom"
                  style={{
                    transform: `scale(${zoom})`,
                    marginBottom: zoom > 1 ? `${(zoom - 1) * 360}px` : undefined,
                  }}
                >
                  <LogSvgPreview logId={selectedLog.id} />
                </div>
                <div className="log-summary-strip">
                  <StatusSummary label="Driving" hours={formatNumber(selectedLog.total_drive_hours, 1)} tone="drive" />
                  <StatusSummary label="On duty" hours={formatNumber(selectedLog.total_on_duty_hours, 1)} tone="on" />
                  <StatusSummary label="Off duty" hours={formatNumber(selectedLog.total_off_duty_hours, 1)} tone="off" />
                  <StatusSummary label="Sleeper" hours={formatNumber(selectedLog.total_sleeper_hours, 1)} tone="sleep" />
                  <StatusSummary label="Miles" hours={formatNumber(selectedLog.total_miles)} tone="miles" />
                </div>
                <div className="log-cycle-note">
                  <span>Cycle hours remaining</span>
                  <strong>{selectedLog.cycle_hours_remaining === null ? "—" : `${formatNumber(selectedLog.cycle_hours_remaining, 1)}h`}</strong>
                  <span>{selectedLog.cycle_recap.cycle_restarts_completed ?? 0} cycle restarts completed on this log</span>
                </div>
                {canEditLog && missingEventLocations.length > 0 && (
                  <section className="log-location-editor" aria-labelledby="log-location-title">
                    <div>
                      <h3 id="log-location-title">Complete missing locations</h3>
                      <p>These locations appear in the report remarks at duty-status changes.</p>
                    </div>
                    {updateLocationMutation.isError && (
                      <ErrorNotice
                        title="Location couldn't be saved"
                        message={updateLocationMutation.error.message}
                      />
                    )}
                    {missingEventLocations.map((event) => {
                      const location = locationDrafts[event.id] ?? "";
                      return (
                        <label className="log-location-field" key={event.id}>
                          <span>
                            {event.remarks || dutyStatusLabels[event.status]}
                            {" · "}
                            {formatDateTime(event.start_at, selectedLog.timezone_name)}
                          </span>
                          <div>
                            <input
                              value={location}
                              maxLength={255}
                              placeholder="City, state or address"
                              onChange={(change) => setLocationDrafts((drafts) => ({
                                ...drafts,
                                [event.id]: change.target.value,
                              }))}
                            />
                            <button
                              className="button button-secondary button-small"
                              type="button"
                              disabled={!location.trim() || updateLocationMutation.isPending}
                              onClick={() => updateLocationMutation.mutate({
                                logId: selectedLog.id,
                                eventId: event.id,
                                location: location.trim(),
                              })}
                            >
                              Save location
                            </button>
                          </div>
                        </label>
                      );
                    })}
                  </section>
                )}
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
}
