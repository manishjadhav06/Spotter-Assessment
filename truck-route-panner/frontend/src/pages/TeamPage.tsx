import { useQuery } from "@tanstack/react-query";
import { Mail, Shield, Truck, Users } from "lucide-react";

import { apiList } from "../api/client";
import { Card, EmptyState, ErrorNotice, LoadingState, PageHeading } from "../components/ui";
import { formatNumber } from "../lib/format";
import type { DriverProfile, User } from "../types/api";

export function TeamPage() {
  const usersQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: () => apiList<User>("/admin/users/"),
  });
  const driversQuery = useQuery({
    queryKey: ["admin-drivers"],
    queryFn: () => apiList<DriverProfile>("/admin/drivers/"),
  });

  return (
    <div className="page-stack">
      <PageHeading
        eyebrow="FLEET ACCESS"
        title="Team management"
        description="Fleet-wide account and driver access is disabled for this build; only your own account is visible."
      />
      {usersQuery.isError && <ErrorNotice message={usersQuery.error.message} onRetry={() => void usersQuery.refetch()} />}
      {driversQuery.isError && <ErrorNotice message={driversQuery.error.message} onRetry={() => void driversQuery.refetch()} />}
      <div className="team-metrics">
        <Card className="team-metric"><span className="team-metric-icon"><Users size={18} /></span><span>Accounts</span><strong>{usersQuery.data ? formatNumber(usersQuery.data.length) : "—"}</strong></Card>
        <Card className="team-metric"><span className="team-metric-icon team-metric-icon-violet"><Truck size={18} /></span><span>Driver profiles</span><strong>{driversQuery.data ? formatNumber(driversQuery.data.length) : "—"}</strong></Card>
        <Card className="team-metric"><span className="team-metric-icon team-metric-icon-green"><Shield size={18} /></span><span>Active accounts</span><strong>{usersQuery.data ? formatNumber(usersQuery.data.filter((user) => user.is_active).length) : "—"}</strong></Card>
      </div>
      <Card className="team-card">
        <div className="report-toolbar">
        <div><strong>Your account</strong><span>Fleet-wide visibility is reserved for a future build</span></div>
        </div>
        {usersQuery.isPending || driversQuery.isPending ? (
          <LoadingState label="Loading team accounts" />
        ) : usersQuery.data?.length ? (
          <div className="table-scroll">
            <table className="data-table">
              <thead><tr><th>Member</th><th>Role</th><th>Driver details</th><th>Cycle hours</th><th>Account</th></tr></thead>
              <tbody>
                {usersQuery.data.map((user) => {
                  const profile = driversQuery.data?.find((driver) => driver.user.id === user.id);
                  return (
                    <tr key={user.id}>
                      <td><strong className="table-primary-text">{user.name}</strong><small className="table-subtext"><Mail size={12} /> {user.email}</small></td>
                      <td><span className={`role-pill role-${user.role}`}>{user.role}</span></td>
                      <td>{profile ? `${profile.carrier_name || "No carrier"} · ${profile.truck_number || "No truck"}` : "No driver profile"}</td>
                      <td>{profile ? `${formatNumber(profile.current_cycle_hours, 1)}h` : "—"}</td>
                      <td><span className={`account-state${user.is_active ? " account-state-active" : ""}`}><i />{user.is_active ? "Active" : "Inactive"}</span></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState title="No accounts to show" description="Accounts appear here as your organization joins LogPilot." />
        )}
      </Card>
      <p className="team-permissions-note">Other drivers' account and log data are not available to administrators in this build.</p>
    </div>
  );
}
