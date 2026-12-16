import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, FileBarChart2, Search, ShieldAlert, Truck } from "lucide-react";

import { apiList } from "../api/client";
import { Card, EmptyState, ErrorNotice, LoadingState, PageHeading } from "../components/ui";
import { formatNumber, numeric } from "../lib/format";
import type { DriverProfile, HosAnalysis, Trip } from "../types/api";

type ReportTab = "trips" | "drivers" | "compliance";

export function ReportsPage() {
  const [activeTab, setActiveTab] = useState<ReportTab>("trips");
  const [query, setQuery] = useState("");
  const tripsQuery = useQuery({
    queryKey: ["report-trips"],
    queryFn: () => apiList<Trip>("/reports/trips/"),
  });
  const driversQuery = useQuery({
    queryKey: ["report-drivers"],
    queryFn: () => apiList<DriverProfile>("/reports/drivers/"),
  });
  const complianceQuery = useQuery({
    queryKey: ["report-compliance"],
    queryFn: () => apiList<HosAnalysis>("/reports/compliance/"),
  });
  const filteredTrips = useMemo(() => {
    const text = query.trim().toLowerCase();
    return (tripsQuery.data ?? []).filter((trip) =>
      `${trip.current_location} ${trip.pickup_location} ${trip.dropoff_location} ${trip.driver?.user.name ?? ""}`
        .toLowerCase()
        .includes(text),
    );
  }, [query, tripsQuery.data]);
  const filteredDrivers = useMemo(() => {
    const text = query.trim().toLowerCase();
    return (driversQuery.data ?? []).filter((driver) =>
      `${driver.user.name} ${driver.user.email} ${driver.truck_number}`
        .toLowerCase()
        .includes(text),
    );
  }, [driversQuery.data, query]);

  const activeQuery =
    activeTab === "trips"
      ? tripsQuery
      : activeTab === "drivers"
        ? driversQuery
        : complianceQuery;
  const tabItems: { key: ReportTab; label: string; icon: typeof Truck }[] = [
    { key: "trips", label: "Trip report", icon: Truck },
    { key: "drivers", label: "Driver report", icon: FileBarChart2 },
    { key: "compliance", label: "Compliance", icon: CheckCircle2 },
  ];

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="OPERATIONS INTELLIGENCE"
        title="Reports"
        description="Review route activity, driver profiles and HOS analysis from your workspace."
      />

      <Card className="report-card">
        <div className="report-tabs" role="tablist" aria-label="Report type">
          {tabItems.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              role="tab"
              aria-selected={activeTab === key}
              className={`report-tab${activeTab === key ? " report-tab-active" : ""}`}
              onClick={() => {
                setActiveTab(key);
                setQuery("");
              }}
            >
              <Icon size={16} /> {label}
            </button>
          ))}
        </div>
        <div className="report-toolbar">
          <div>
            <strong>{tabItems.find((item) => item.key === activeTab)?.label}</strong>
            <span>Live data from your LogPilot workspace</span>
          </div>
          {activeTab !== "compliance" && (
            <label className="search-field">
              <Search size={16} aria-hidden="true" />
              <input
                type="search"
                placeholder={activeTab === "trips" ? "Search routes" : "Search drivers"}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>
          )}
        </div>

        {activeQuery.isPending ? (
          <LoadingState label="Loading report data" />
        ) : activeQuery.isError ? (
          <ErrorNotice message={activeQuery.error.message} onRetry={() => void activeQuery.refetch()} />
        ) : activeTab === "trips" ? (
          filteredTrips.length === 0 ? (
            <EmptyState title="No trips to report" description="Calculated trips will appear here with route distance and HOS status." />
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Route</th><th>Driver</th><th>Distance</th><th>Drive time</th><th>Compliance</th><th>Status</th></tr></thead>
                <tbody>
                  {filteredTrips.map((trip) => (
                    <tr key={trip.id}>
                      <td><strong className="table-primary-text">{trip.current_location} → {trip.dropoff_location}</strong><small className="table-subtext">Pickup: {trip.pickup_location}</small></td>
                      <td>{trip.driver?.user.name ?? "Unassigned"}</td>
                      <td>{trip.route ? `${formatNumber(trip.route.distance_miles)} mi` : "—"}</td>
                      <td>{trip.route ? `${formatNumber(trip.route.duration_hours, 1)}h` : "—"}</td>
                      <td>{trip.hos_analysis ? (trip.hos_analysis.is_compliant ? "Within limits" : "Review") : "Not analyzed"}</td>
                      <td><span className={`status-pill status-${trip.status}`}>{trip.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : activeTab === "drivers" ? (
          filteredDrivers.length === 0 ? (
            <EmptyState title="No driver profiles found" description="Driver profiles associated with trips in your workspace will appear here." />
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead><tr><th>Driver</th><th>Carrier</th><th>Truck</th><th>Trailer</th><th>Cycle used</th></tr></thead>
                <tbody>
                  {filteredDrivers.map((driver) => (
                    <tr key={driver.id}>
                      <td><strong className="table-primary-text">{driver.user.name}</strong><small className="table-subtext">{driver.user.email}</small></td>
                      <td>{driver.carrier_name || "—"}</td>
                      <td>{driver.truck_number || "—"}</td>
                      <td>{driver.trailer_number || "—"}</td>
                      <td>{formatNumber(driver.current_cycle_hours, 1)}h / 70h</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : (complianceQuery.data ?? []).length === 0 ? (
          <EmptyState title="No HOS analyses yet" description="Once a route is calculated, its compliance analysis will be available in this report." />
        ) : (
          <div className="compliance-report-list">
            {(complianceQuery.data ?? []).map((analysis, index) => (
              <div className="compliance-report-row" key={`${analysis.planned_driving_hours}-${index}`}>
                <span className={`compliance-report-icon ${analysis.is_compliant ? "is-compliant" : "is-review"}`}>
                  {analysis.is_compliant ? <CheckCircle2 size={18} /> : <ShieldAlert size={18} />}
                </span>
                <div className="compliance-report-copy">
                  <strong>HOS analysis {String(index + 1).padStart(2, "0")}</strong>
                  <span>{formatNumber(analysis.planned_driving_hours, 1)} drive hours · {analysis.required_break_count} breaks · {analysis.required_overnight_rest_count} daily rests</span>
                </div>
                <div className="compliance-report-cycle">
                  <span>Cycle remaining</span>
                  <strong>{formatNumber(analysis.remaining_cycle_hours, 1)}h</strong>
                </div>
                <span className={`compliance-label ${analysis.is_compliant ? "compliance-good" : "compliance-bad"}`}>
                  <i /> {analysis.is_compliant ? "Within limits" : "Review"}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="report-note">
        <span className="report-note-icon"><FileBarChart2 size={17} /></span>
        <div><strong>Numbers that stay connected</strong><span>Reports reflect saved trips and HOS calculations. Route distance totals {formatNumber((tripsQuery.data ?? []).reduce((total, trip) => total + numeric(trip.route?.distance_miles), 0))} miles in this view.</span></div>
      </div>
    </div>
  );
}
