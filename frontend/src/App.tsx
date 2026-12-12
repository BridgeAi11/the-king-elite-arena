import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AdminLayout } from "./layouts/AdminLayout";
import { PublicLayout } from "./layouts/PublicLayout";
import { StaffLayout } from "./layouts/StaffLayout";
import { LoginPage } from "./pages/LoginPage";
import { UnauthorizedPage } from "./pages/UnauthorizedPage";
import { HomePage } from "./pages/public/HomePage";
import { AboutPage } from "./pages/public/AboutPage";
import { SportsPage } from "./pages/public/SportsPage";
import { FacilitiesPage } from "./pages/public/FacilitiesPage";
import { MembershipsPublicPage } from "./pages/public/MembershipsPublicPage";
import { MembershipDetailPublicPage } from "./pages/public/MembershipDetailPublicPage";
import { ContactPage } from "./pages/public/ContactPage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { StaffManagementPage } from "./pages/admin/StaffManagementPage";
import { SportsPricingPage } from "./pages/admin/SportsPricingPage";
import { CapacitySettingsPage } from "./pages/admin/CapacitySettingsPage";
import { WebsiteManagementPage } from "./pages/admin/WebsiteManagementPage";
import { StaffDashboardPage } from "./pages/staff/StaffDashboardPage";
import { CustomersPage } from "./pages/shared/CustomersPage";
import { BookingsPage } from "./pages/shared/BookingsPage";
import { ActiveSessionsPage } from "./pages/shared/ActiveSessionsPage";
import { AttendancePage } from "./pages/shared/AttendancePage";
import { FacilityOccupancyPage } from "./pages/shared/FacilityOccupancyPage";
import { MembershipPlansPage } from "./pages/shared/MembershipPlansPage";
import { CustomerMembershipsPage } from "./pages/shared/CustomerMembershipsPage";
import { PaymentsPage } from "./pages/shared/PaymentsPage";
import { InvoicesPage } from "./pages/shared/InvoicesPage";
import { RevenueSummaryPage } from "./pages/admin/RevenueSummaryPage";
import { BiometricsAdminPage } from "./pages/admin/BiometricsAdminPage";
import { NotificationsAdminPage } from "./pages/admin/NotificationsAdminPage";
import { AuditLogsPage } from "./pages/admin/AuditLogsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              {/* Public-facing Dynamic Website Routes */}
              <Route element={<PublicLayout />}>
                <Route path="/" element={<HomePage />} />
                <Route path="/about" element={<AboutPage />} />
                <Route path="/sports" element={<SportsPage />} />
                <Route path="/sports/:slug" element={<SportsPage />} />
                <Route path="/facilities" element={<FacilitiesPage />} />
                <Route path="/memberships" element={<MembershipsPublicPage />} />
                <Route path="/memberships/:id" element={<MembershipDetailPublicPage />} />
                <Route path="/contact" element={<ContactPage />} />
              </Route>

              {/* Auth & Utility */}
              <Route path="/login" element={<LoginPage />} />
              <Route path="/unauthorized" element={<UnauthorizedPage />} />

              {/* Admin-only routes */}
              <Route element={<ProtectedRoute allowedRoles={["ADMIN"]} />}>
                <Route path="/admin" element={<AdminLayout />}>
                  <Route index element={<Navigate to="/admin/dashboard" replace />} />
                  <Route path="dashboard" element={<AdminDashboardPage />} />
                  <Route path="website" element={<WebsiteManagementPage />} />
                  <Route path="staff" element={<StaffManagementPage />} />
                  <Route path="bookings" element={<BookingsPage defaultType="ALL" />} />
                  <Route path="customers" element={<CustomersPage />} />
                  <Route path="group-bookings" element={<BookingsPage defaultType="GROUP" />} />
                  <Route path="active-sessions" element={<ActiveSessionsPage />} />
                  <Route path="biometrics" element={<BiometricsAdminPage />} />
                  <Route path="notifications" element={<NotificationsAdminPage />} />
                  <Route path="facility" element={<FacilityOccupancyPage />} />
                  <Route path="attendance" element={<AttendancePage />} />
                  <Route path="capacity-settings" element={<CapacitySettingsPage />} />
                  <Route path="membership-plans" element={<MembershipPlansPage />} />
                  <Route path="customer-memberships" element={<CustomerMembershipsPage />} />
                  <Route path="payments" element={<PaymentsPage />} />
                  <Route path="invoices" element={<InvoicesPage />} />
                  <Route path="reports" element={<RevenueSummaryPage />} />
                  <Route path="settings" element={<SportsPricingPage />} />
                  <Route path="audit-logs" element={<AuditLogsPage />} />
                </Route>
              </Route>

              {/* Staff + Admin routes */}
              <Route element={<ProtectedRoute allowedRoles={["ADMIN", "STAFF"]} />}>
                <Route path="/staff" element={<StaffLayout />}>
                  <Route index element={<Navigate to="/staff/dashboard" replace />} />
                  <Route path="dashboard" element={<StaffDashboardPage />} />
                  <Route path="bookings" element={<BookingsPage defaultType="ALL" />} />
                  <Route path="group-bookings" element={<BookingsPage defaultType="GROUP" />} />
                  <Route path="customers" element={<CustomersPage />} />
                  <Route path="active-sessions" element={<ActiveSessionsPage />} />
                  <Route path="facility" element={<FacilityOccupancyPage />} />
                  <Route path="membership-plans" element={<MembershipPlansPage />} />
                  <Route path="customer-memberships" element={<CustomerMembershipsPage />} />
                  <Route path="payments" element={<PaymentsPage />} />
                  <Route path="invoices" element={<InvoicesPage />} />
                  <Route path="attendance" element={<AttendancePage />} />
                </Route>
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  );
}

export default App;
