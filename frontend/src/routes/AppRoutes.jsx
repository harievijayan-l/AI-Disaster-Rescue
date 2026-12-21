import { Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute, PublicOnlyRoute, useAuth } from "../auth";
import { AdminDashboardPage } from "../pages/AdminDashboardPage";
import { AssignmentHistoryPage } from "../pages/AssignmentHistoryPage";
import { CitizenDashboardPage } from "../pages/CitizenDashboardPage";
import { GisDisasterMapPage } from "../pages/GisDisasterMapPage";
import { LoginPage } from "../pages/LoginPage";
import { OfficerDashboardPage } from "../pages/OfficerDashboardPage";
import { OfflineCommSimPage } from "../pages/OfflineCommSimPage";
import { RealAnalyticsDashboardPage } from "../pages/RealAnalyticsDashboardPage";
import { RegisterPage } from "../pages/RegisterPage";
import { RescueAssignmentPage } from "../pages/RescueAssignmentPage";
import { RescueDashboardPage } from "../pages/RescueDashboardPage";
import { RescueTeamManagementPage } from "../pages/RescueTeamManagementPage";
import { TeamDetailsPage } from "../pages/TeamDetailsPage";
import { UnauthorizedPage } from "../pages/UnauthorizedPage";

function RoleIndexRedirect() {
  const { user, authLoading, getDashboardPathForRole } = useAuth();

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-sm text-slate-300">
        Verifying session...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <Navigate to={getDashboardPathForRole(user.role)} replace />;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<RoleIndexRedirect />} />
      <Route
        path="/login"
        element={
          <PublicOnlyRoute>
            <LoginPage />
          </PublicOnlyRoute>
        }
      />
      <Route
        path="/register"
        element={
          <PublicOnlyRoute>
            <RegisterPage />
          </PublicOnlyRoute>
        }
      />
      <Route path="/unauthorized" element={<UnauthorizedPage />} />

      <Route
        path="/admin"
        element={
          <ProtectedRoute allowedRoles={["ADMIN"]}>
            <AdminDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/officer"
        element={
          <ProtectedRoute allowedRoles={["OFFICER"]}>
            <OfficerDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/rescue"
        element={
          <ProtectedRoute allowedRoles={["RESCUE_MEMBER"]}>
            <RescueDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/citizen"
        element={
          <ProtectedRoute allowedRoles={["CITIZEN"]}>
            <CitizenDashboardPage />
          </ProtectedRoute>
        }
      />

      <Route
        path="/map"
        element={
          <ProtectedRoute allowedRoles={["ADMIN", "OFFICER", "RESCUE_MEMBER", "CITIZEN"]}>
            <GisDisasterMapPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/teams"
        element={
          <ProtectedRoute allowedRoles={["ADMIN", "OFFICER", "RESCUE_MEMBER"]}>
            <RescueTeamManagementPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/teams/:teamId"
        element={
          <ProtectedRoute allowedRoles={["ADMIN", "OFFICER", "RESCUE_MEMBER"]}>
            <TeamDetailsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/assignments"
        element={
          <ProtectedRoute allowedRoles={["ADMIN", "OFFICER", "RESCUE_MEMBER"]}>
            <RescueAssignmentPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/assignments/history"
        element={
          <ProtectedRoute allowedRoles={["ADMIN", "OFFICER", "RESCUE_MEMBER"]}>
            <AssignmentHistoryPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/analytics"
        element={
          <ProtectedRoute allowedRoles={["ADMIN", "OFFICER"]}>
            <RealAnalyticsDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/offline-sim"
        element={
          <ProtectedRoute allowedRoles={["ADMIN", "OFFICER", "RESCUE_MEMBER", "CITIZEN"]}>
            <OfflineCommSimPage />
          </ProtectedRoute>
        }
      />

      <Route path="*" element={<RoleIndexRedirect />} />
    </Routes>
  );
}
