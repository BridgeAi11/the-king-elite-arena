import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ExternalLink, LogOut, Menu, ShieldCheck, UserCheck, X } from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";

const STAFF_NAV_ITEMS = [
  { label: "Dashboard", to: "/staff/dashboard" },
  { label: "Active Sessions", to: "/staff/active-sessions" },
  { label: "Occupancy", to: "/staff/facility" },
  { label: "Bookings", to: "/staff/bookings" },
  { label: "Group Bookings", to: "/staff/group-bookings" },
  { label: "Customers", to: "/staff/customers" },
  { label: "Memberships", to: "/staff/customer-memberships" },
  { label: "Plans", to: "/staff/membership-plans" },
  { label: "Payments", to: "/staff/payments" },
  { label: "Invoices", to: "/staff/invoices" },
  { label: "Attendance", to: "/staff/attendance" },
];

export function StaffLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-[#F7F8FA] text-[#171717] overflow-x-hidden">
      <header className="sticky top-0 z-40 border-b border-[#E5E7EB] bg-white shadow-sm">
        <div className="mx-auto flex min-h-[64px] max-w-7xl items-center justify-between gap-2.5 px-3 py-2 sm:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-2.5 sm:gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#171717] hover:bg-[#F7F8FA] xl:hidden"
              aria-label="Toggle staff navigation menu"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            <Link to="/staff/dashboard" className="min-w-0 flex-1 sm:flex-initial">
              <BrandLogo
                variant="full"
                theme="light"
                size="sm"
                subtitle="Front Desk Operations"
              />
            </Link>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <Link
              to="/"
              target="_blank"
              rel="noopener noreferrer"
              className="hidden h-9 items-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-white px-3 text-xs font-semibold text-[#252525] hover:bg-[#F3F4F6] sm:inline-flex"
            >
              <ExternalLink className="h-3.5 w-3.5 text-[#E52424]" />
              Public Site
            </Link>
            {user?.role.name === "ADMIN" ? (
              <NavLink
                to="/admin/dashboard"
                className="hidden h-9 items-center gap-1.5 rounded-lg bg-[#E52424] px-3 text-xs font-semibold text-white hover:bg-red-700 sm:inline-flex"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                <span>Admin Console</span>
              </NavLink>
            ) : null}
            <div className="hidden items-center gap-2 md:flex">
              <UserCheck className="h-4 w-4 text-[#4B5563]" />
              <span className="max-w-[140px] truncate text-xs font-semibold text-[#171717]">
                {user?.full_name}
              </span>
              <StatusBadge label={user?.role.name ?? "STAFF"} tone="crimson" />
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-white px-2.5 sm:px-3 text-xs font-semibold text-[#252525] hover:border-[#E52424] hover:text-[#E52424]"
              aria-label="Sign Out"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        </div>

        {/* Desktop Sub-bar Navigation */}
        <div className="hidden border-t border-[#E5E7EB] bg-[#F9FAFB] xl:block">
          <nav
            className="mx-auto flex max-w-7xl items-center gap-1 overflow-x-auto px-4 py-2 sm:px-6 no-scrollbar"
            aria-label="Staff Navigation"
          >
            {STAFF_NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `shrink-0 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    isActive
                      ? "bg-[#E52424] text-white"
                      : "text-[#252525] hover:bg-[#E5E7EB]/60 hover:text-[#171717]"
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>

        {/* Tablet & Mobile Drawer Navigation */}
        {mobileMenuOpen ? (
          <div className="border-t border-[#E5E7EB] bg-white p-3 xl:hidden">
            <div className="mb-2.5 flex flex-wrap gap-2 border-b border-[#E5E7EB] pb-2.5 sm:hidden">
              {user?.role.name === "ADMIN" ? (
                <NavLink
                  to="/admin/dashboard"
                  onClick={() => setMobileMenuOpen(false)}
                  className="inline-flex h-8 flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#E52424] px-3 text-xs font-semibold text-white"
                >
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Admin Console
                </NavLink>
              ) : null}
              <Link
                to="/"
                target="_blank"
                rel="noopener noreferrer"
                onClick={() => setMobileMenuOpen(false)}
                className="inline-flex h-8 flex-1 items-center justify-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-[#F9FAFB] px-3 text-xs font-semibold text-[#252525]"
              >
                <ExternalLink className="h-3.5 w-3.5 text-[#E52424]" />
                Public Site
              </Link>
            </div>
            <nav
              className="grid grid-cols-2 gap-2 sm:grid-cols-3"
              aria-label="Mobile Staff Navigation"
            >
              {STAFF_NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
                      isActive
                        ? "bg-[#E52424] text-white"
                        : "border border-[#E5E7EB] bg-[#F9FAFB] text-[#252525] hover:bg-[#F3F4F6]"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </div>
        ) : null}
      </header>

      <main className="mx-auto max-w-7xl min-w-0 p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  );
}
