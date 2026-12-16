import { useEffect } from "react";
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Navigate,
  Outlet,
  Route,
  Routes,
  useOutletContext,
} from "react-router-dom";

import { apiGet } from "./api/client";
import { AppShell } from "./components/AppShell";
import { LoadingState } from "./components/ui";
import { useAuthStore } from "./stores/authStore";
import { useUiStore } from "./stores/uiStore";
import type { User } from "./types/api";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { LogbookPage } from "./pages/LogbookPage";
import { PlannerPage } from "./pages/PlannerPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ReportsPage } from "./pages/ReportsPage";
import { RoutePage } from "./pages/RoutePage";
import { SettingsPage } from "./pages/SettingsPage";
import { TeamPage } from "./pages/TeamPage";
import { TripDetailPage } from "./pages/TripDetailPage";
import { TripsPage } from "./pages/TripsPage";

function ThemeRoot() {
  const theme = useUiStore((state) => state.theme);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
  }, [theme]);
  return null;
}

function PrivateRoutes() {
  const token = useAuthStore((state) => state.accessToken);
  const cachedUser = useAuthStore((state) => state.user);
  const setUser = useAuthStore((state) => state.setUser);
  const currentUser = useQuery({
    queryKey: ["current-user"],
    queryFn: () => apiGet<User>("/auth/me/"),
    enabled: Boolean(token),
  });

  useEffect(() => {
    if (currentUser.data) setUser(currentUser.data);
  }, [currentUser.data, setUser]);

  if (!token) return <Navigate to="/login" replace />;
  if (currentUser.isPending && !cachedUser) {
    return <LoadingState label="Opening your workspace" />;
  }
  if (currentUser.isError && !cachedUser) {
    return <Navigate to="/login" replace />;
  }

  const user = currentUser.data ?? cachedUser;
  if (!user) return <Navigate to="/login" replace />;

  return <Outlet context={user} />;
}

function WorkspaceLayout() {
  const user = useOutletContext<User>();
  return <AppShell user={user} />;
}

function AdminTeamRoute() {
  const user = useOutletContext<User>();
  return user.role === "admin"
    ? <TeamPage />
    : <Navigate to="/dashboard" replace />;
}

function PublicRoute({ children }: { children: ReactNode }) {
  const token = useAuthStore((state) => state.accessToken);
  return token ? <Navigate to="/dashboard" replace /> : children;
}

export default function App() {
  return (
    <>
      <ThemeRoot />
      <Routes>
        <Route
          path="/login"
          element={
            <PublicRoute>
              <LoginPage />
            </PublicRoute>
          }
        />
        <Route
          path="/register"
          element={
            <PublicRoute>
              <RegisterPage />
            </PublicRoute>
          }
        />
        <Route element={<PrivateRoutes />}>
          <Route element={<WorkspaceLayout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="planner" element={<PlannerPage />} />
            <Route path="trips" element={<TripsPage />} />
            <Route path="trips/:tripId" element={<TripDetailPage />} />
            <Route path="trips/:tripId/route" element={<RoutePage />} />
            <Route path="logs" element={<LogbookPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="team" element={<AdminTeamRoute />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Route>
        </Route>
      </Routes>
    </>
  );
}
