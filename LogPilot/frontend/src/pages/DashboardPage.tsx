import { useQuery } from "@tanstack/react-query";
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Clock3,
  Compass,
  Route as RouteIcon,
  ShieldCheck,
  Truck,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Link } from "react-router-dom";

import { apiGet, apiList } from "../api/client";
import { RouteMap } from "../components/RouteMap";
import {
  Card,
  EmptyState,
  ErrorNotice,
  LoadingState,
  PageHeading,
  SectionTitle,
  StatusPill,
} from "../components/ui";
import { formatDateTime, formatNumber, numeric } from "../lib/format";
import { useAuthStore } from "../stores/authStore";
import type { DashboardSummary, Trip } from "../types/api";

function createWeekData(trips: Trip[]) {
  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date();
    date.setHours(0, 0, 0, 0);
    date.setDate(date.getDate() - (6 - index));
    return {
      date,
      label: new Intl.DateTimeFormat("en-US", { weekday: "short" }).format(date),
      totalMiles: 0,
      completedMiles: 0,
    };
  });

  trips.forEach((trip) => {
    const tripDate = new Date(trip.created_at);
    const day = days.find(
      (item) => item.date.toDateString() === tripDate.toDateString(),
    );
    if (!day || !trip.route) return;

    if (
      trip.status !== "completed" &&
      trip.status !== "planned" &&
      trip.status !== "in_progress"
    ) {
      return;
    }

    const miles = numeric(trip.route.distance_miles);
    day.totalMiles += miles;
    if (trip.status === "completed") {
      day.completedMiles += miles;
    }
  });
  return days.map(({ totalMiles, ...day }) => ({
    ...day,
    projectedMiles: Math.max(0, totalMiles - day.completedMiles),
  }));
}

type MileageBarShapeProps = {
  x: number;
  y: number;
  width: number;
  height: number;
};

function isMileageBarShapeProps(value: unknown): value is MileageBarShapeProps {
  return (
    typeof value === "object" &&
    value !== null &&
    "x" in value &&
    typeof value.x === "number" &&
    "y" in value &&
    typeof value.y === "number" &&
    "width" in value &&
    typeof value.width === "number" &&
    "height" in value &&
    typeof value.height === "number"
  );
}

function ProjectedMileageBar(props: unknown) {
  if (!isMileageBarShapeProps(props)) return <g />;

  const { x, y, width, height } = props;
  const radius = Math.min(7, width / 2, height / 2);
  const outlinePath = [
    `M ${x} ${y + height}`,
    `L ${x} ${y + radius}`,
    `Q ${x} ${y} ${x + radius} ${y}`,
    `L ${x + width - radius} ${y}`,
    `Q ${x + width} ${y} ${x + width} ${y + radius}`,
    `L ${x + width} ${y + height}`,
  ].join(" ");

  return (
    <g>
      <rect
        x={x}
        y={y}
        width={width}
        height={height}
        fill="transparent"
        pointerEvents="all"
      />
      <path
        d={outlinePath}
        fill="none"
        stroke="#f59e0b"
        strokeDasharray="5 3"
        strokeWidth={2}
        pointerEvents="none"
      />
    </g>
  );
}

function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
  tone,
  trend,
}: {
  label: string;
  value: string;
  detail: string;
  icon: typeof Truck;
  tone: string;
  trend?: "up" | "down";
}) {
  return (
    <Card className="metric-card">
      <div className="metric-topline">
        <span className="metric-label">{label}</span>
        <span className={`metric-icon metric-icon-${tone}`}>
          <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
        </span>
      </div>
      <div className="metric-value">{value}</div>
      <div className="metric-foot">
        {trend && (
          <span className={`metric-trend metric-trend-${trend}`}>
            {trend === "up" ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
          </span>
        )}
        <span>{detail}</span>
      </div>
    </Card>
  );
}

export function DashboardPage() {
  const user = useAuthStore((state) => state.user);
  const summaryQuery = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => apiGet<DashboardSummary>("/reports/dashboard/summary/"),
  });
  const tripsQuery = useQuery({
    queryKey: ["trips"],
    queryFn: () => apiList<Trip>("/trips/"),
  });

  if (summaryQuery.isPending || tripsQuery.isPending) {
    return <LoadingState label="Gathering your trip overview" />;
  }
  if (summaryQuery.isError || tripsQuery.isError) {
    const error = summaryQuery.error ?? tripsQuery.error;
    return <ErrorNotice message={error?.message ?? "Dashboard data could not be loaded."} onRetry={() => {
      void summaryQuery.refetch();
      void tripsQuery.refetch();
    }} />;
  }

  const summary = summaryQuery.data;
  const trips = tripsQuery.data;
  const activeTrips = trips.filter(
    (trip) => trip.status === "planned" || trip.status === "in_progress",
  );
  const latestAnalyzedTrip = [...trips]
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .find((trip) => trip.hos_analysis);
  const remainingHours = latestAnalyzedTrip?.hos_analysis?.remaining_driving_hours;
  const latestRoute =
    activeTrips.find((trip) => Boolean(trip.route)) ??
    trips.find((trip) => Boolean(trip.route));
  const recentTrips = [...trips]
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .slice(0, 5);
  const weeklyData = createWeekData(trips);

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="FLEET SNAPSHOT"
        title={`Good ${new Date().getHours() < 12 ? "morning" : "afternoon"}, ${user?.name.split(" ")[0] ?? "there"}`}
        description="A clear view of what's planned, what's moving, and what's next."
        action={
          <Link className="button button-primary" to="/planner">
            <Compass size={17} /> Plan a trip
          </Link>
        }
      />

      <div className="metric-grid">
        <MetricCard
          label="Active trips"
          value={formatNumber(activeTrips.length)}
          detail={`${formatNumber(summary.trips)} total in your workspace`}
          icon={Truck}
          tone="blue"
          trend="up"
        />
        <MetricCard
          label="Miles planned"
          value={formatNumber(summary.miles)}
          detail="Across calculated routes"
          icon={RouteIcon}
          tone="violet"
        />
        <MetricCard
          label="Drive hours left"
          value={remainingHours === undefined ? "—" : `${formatNumber(remainingHours, 1)}h`}
          detail="From your latest HOS plan"
          icon={Clock3}
          tone="amber"
        />
        <MetricCard
          label="Compliance score"
          value={`${formatNumber(summary.compliance_score)}%`}
          detail="Based on analyzed trip plans"
          icon={ShieldCheck}
          tone="green"
          trend={summary.compliance_score >= 90 ? "up" : undefined}
        />
      </div>

      <div className="dashboard-grid">
        <Card className="chart-card">
          <SectionTitle
            title="Miles on the move"
            detail="Completed miles and projected miles from this week's trips"
          />
          {weeklyData.some(
            (day) => day.completedMiles + day.projectedMiles > 0,
          ) ? (
            <>
              <div className="mileage-legend" aria-label="Mileage chart legend">
                <span className="mileage-legend-item">
                  <span
                    className="mileage-legend-swatch mileage-legend-swatch-completed"
                    aria-hidden="true"
                  />
                  Completed
                </span>
                <span className="mileage-legend-item">
                  <span
                    className="mileage-legend-swatch mileage-legend-swatch-projected"
                    aria-hidden="true"
                  />
                  Remaining
                </span>
              </div>
              <div className="chart-area">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={weeklyData} margin={{ top: 18, right: 12, left: -18, bottom: 0 }}>
                    <CartesianGrid stroke="var(--line-subtle)" vertical={false} />
                    <XAxis
                      dataKey="label"
                      axisLine={false}
                      tickLine={false}
                      tick={{ fill: "var(--text-muted)", fontSize: 12 }}
                      dy={10}
                    />
                    <YAxis
                      axisLine={false}
                      tickLine={false}
                      tick={{ fill: "var(--text-muted)", fontSize: 11 }}
                    />
                    <Tooltip
                      shared={false}
                      cursor={{ fill: "var(--surface-hover)" }}
                      formatter={(value, name) => [
                        `${formatNumber(Number(value))} mi`,
                        name,
                      ]}
                      contentStyle={{
                        background: "var(--surface)",
                        border: "1px solid var(--line)",
                        borderRadius: 12,
                        color: "var(--text)",
                      }}
                    />
                    <Bar
                      dataKey="completedMiles"
                      name="Completed"
                      stackId="miles"
                      fill="#2ca778"
                      radius={[0, 0, 3, 3]}
                      maxBarSize={38}
                    />
                    <Bar
                      dataKey="projectedMiles"
                      name="Remaining"
                      stackId="miles"
                      fill="transparent"
                      shape={ProjectedMileageBar}
                      maxBarSize={38}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </>
          ) : (
            <EmptyState
              title="Your mileage story starts here"
              description="Complete a trip or plan an active route to see weekly miles here."
              action={<Link className="text-link" to="/planner">Plan your first trip <ArrowRight size={14} /></Link>}
            />
          )}
        </Card>

        <Card className="route-card">
          <SectionTitle title="Route at a glance" detail="A live look at your latest plan" />
          {latestRoute ? (
            <>
              <div className="route-card-stats">
                <div>
                  <span>{formatNumber(latestRoute.route?.distance_miles ?? 0)} mi</span>
                  <small>Distance</small>
                </div>
                <div>
                  <span>{formatNumber(latestRoute.route?.duration_hours ?? 0, 1)}h</span>
                  <small>Wheel time</small>
                </div>
                <Link to={`/trips/${latestRoute.id}/route`} aria-label="Open full route">
                  <ArrowUpRight size={17} />
                </Link>
              </div>
              <RouteMap trip={latestRoute} height={220} />
            </>
          ) : (
            <EmptyState
              title="No route to preview"
              description="Your calculated route and stops will show up here."
              action={<Link className="text-link" to="/planner">Start planning <ArrowRight size={14} /></Link>}
            />
          )}
        </Card>
      </div>

      <Card className="recent-trips-card">
        <SectionTitle
          title="Recent trips"
          detail="The latest plans in your workspace"
          href="/trips"
        />
        {recentTrips.length === 0 ? (
          <EmptyState
            title="Nothing on the board yet"
            description="Create your first trip to see route details and HOS planning here."
            action={<Link className="button button-primary button-small" to="/planner">Create a trip</Link>}
          />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Trip</th>
                  <th>Driver</th>
                  <th>Distance</th>
                  <th>ETA</th>
                  <th>Status</th>
                  <th><span className="sr-only">Open trip</span></th>
                </tr>
              </thead>
              <tbody>
                {recentTrips.map((trip) => (
                  <tr key={trip.id}>
                    <td>
                      <Link className="table-primary" to={`/trips/${trip.id}`}>
                        <span className="trip-route-dot" />
                        <span>{trip.current_location} <b>→</b> {trip.dropoff_location}</span>
                      </Link>
                    </td>
                    <td>{trip.driver?.user.name ?? "Unassigned"}</td>
                    <td>{trip.route ? `${formatNumber(trip.route.distance_miles)} mi` : "—"}</td>
                    <td>{formatDateTime(trip.route?.estimated_arrival_at)}</td>
                    <td><StatusPill status={trip.status} /></td>
                    <td>
                      <Link className="table-open" to={`/trips/${trip.id}`} aria-label={`Open trip to ${trip.dropoff_location}`}>
                        <ArrowRight size={16} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
