import { useEffect } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { setUnauthorizedHandler } from "@/api/client";
import { useAuthStatus } from "@/api/hooks";
import { AppShell } from "@/components/layout/AppShell";
import { ClientsPage } from "@/pages/ClientsPage";
import { ControlsPage } from "@/pages/ControlsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DiagnosticsPage } from "@/pages/DiagnosticsPage";
import { ListsPage } from "@/pages/ListsPage";
import { LoginPage } from "@/pages/LoginPage";
import { LogsPage } from "@/pages/LogsPage";
import { RulesPage } from "@/pages/RulesPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { ThreatsPage } from "@/pages/ThreatsPage";

function ProtectedRoutes() {
  const { data, isLoading } = useAuthStatus();
  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center font-mono text-xs tracking-widest text-cyan-400">
        INITIALIZING NULLROUTE CONTROL DECK...
      </div>
    );
  }
  if (!data?.authenticated) {
    return <Navigate to="/login" replace />;
  }
  return <AppShell username={data.username} />;
}

export function App() {
  const navigate = useNavigate();

  useEffect(() => {
    setUnauthorizedHandler(() => navigate("/login"));
  }, [navigate]);

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoutes />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="/rules" element={<RulesPage />} />
        <Route path="/lists" element={<ListsPage />} />
        <Route path="/clients" element={<ClientsPage />} />
        <Route path="/controls" element={<ControlsPage />} />
        <Route path="/threats" element={<ThreatsPage />} />
        <Route path="/diagnostics" element={<DiagnosticsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
