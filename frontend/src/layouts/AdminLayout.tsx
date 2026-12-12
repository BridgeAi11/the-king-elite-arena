import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Award,
  BarChart3,
  Bell,
  Building2,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  ExternalLink,
  FileText,
  Fingerprint,
  Globe,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Receipt,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  UserCheck,
  Users,
  UsersRound,
  X,
} from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../hooks/useAuth";

const ADMIN_NAV_GROUPS = [
  {
    group: "Overview & Desk",
    items: [
      { label: "Dashboard", to: "/admin/dashboard", icon: LayoutDashboard },
      { label: "Active Sessions", to: "/admin/active-sessions", icon: Activity },
      { label: "Facility Occupancy", to: "/admin/facility", icon: Building2 },
    ],
  },
  {
    group: "Players & Bookings",
    items: [
      { label: "Customers", to: "/admin/customers", icon: Users },
      { label: "Bookings", to: "/admin/bookings", icon: CalendarDays },
      { label: "Group Bookings", to: "/admin/group-bookings", icon: UsersRound },
      { label: "Attendance History", to: "/admin/attendance", icon: History },
    ],
  },
  {
    group: "Billing & Memberships",
    items: [
      { label: "Payments", to: "/admin/payments", icon: CreditCard },
      { label: "Invoices", to: "/admin/invoices", icon: Receipt },
      { label: "Membership Plans", to: "/admin/membership-plans", icon: Award },
      { label: "Customer Memberships", to: "/admin/customer-memberships", icon: UserCheck },
      { label: "Revenue Reports", to: "/admin/reports", icon: BarChart3 },
    ],
  },
  {
    group: "Arena & Devices",
    items: [
      { label: "Capacity Settings", to: "/admin/capacity-settings", icon: SlidersHorizontal },
      { label: "Biometric Management", to: "/admin/biometrics", icon: Fingerprint },
    ],
  },
  {
    group: "Communication",
    items: [{ label: "Notifications", to: "/admin/notifications", icon: Bell }],
  },
  {
    group: "System",
    items: [
      { label: "Website Management", to: "/admin/website", icon: Globe },
      { label: "Staff & Users", to: "/admin/staff", icon: ShieldCheck },
      { label: "Audit Logs", to: "/admin/audit-logs", icon: FileText },
      { label: "Settings", to: "/admin/settings", icon: Settings },
    ],
  },
];

const ALL_ITEMS = ADMIN_NAV_GROUPS.flatMap((g) => g.items);

export function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const currentTitle =
    ALL_ITEMS.find((item) => location.pathname.startsWith(item.to))?.label ?? "Admin Console";

  // Lock background page scroll while the mobile navigation drawer is open
  useEffect(() => {
    if (!mobileMenuOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [mobileMenuOpen]);

  // Close mobile drawer automatically when route changes
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const renderSidebar = (isMobileDrawer: boolean) => {
    const isCompact = !isMobileDrawer && collapsed;

    return (
      <div className="flex h-full w-full flex-col bg-white text-[#252525]">
        {/* Brand & Collapse/Close Header */}
        <div
          className={`flex min-h-[68px] shrink-0 items-center border-b border-[#E5E7EB] bg-white py-2 ${
            isCompact ? "justify-center px-2" : "justify-between gap-2 px-4"
          }`}
        >
          <Link to="/admin/dashboard" className="min-w-0 flex-1 focus:outline-none">
            <BrandLogo
              variant={isCompact ? "compact" : "full"}
              theme="light"
              size="sm"
              subtitle="Admin Console"
            />
          </Link>

          {isMobileDrawer ? (
            <button
              type="button"
              onClick={() => setMobileMenuOpen(false)}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#252525] hover:bg-[#F3F4F6] lg:hidden"
              aria-label="Close navigation menu"
            >
              <X className="h-5 w-5" />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              className="hidden h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#525252] hover:bg-[#F3F4F6] hover:text-[#171717] lg:inline-flex"
              aria-label={isCompact ? "Expand sidebar" : "Collapse sidebar"}
              title={isCompact ? "Expand sidebar" : "Collapse sidebar"}
            >
              {isCompact ? (
                <ChevronRight className="h-4 w-4" />
              ) : (
                <ChevronLeft className="h-4 w-4" />
              )}
            </button>
          )}
        </div>

        {/* Mobile Quick Links Section at Top of Drawer */}
        {isMobileDrawer ? (
          <div className="grid grid-cols-2 gap-2 border-b border-[#E5E7EB] bg-[#F9FAFB] p-3">
            <NavLink
              to="/staff/dashboard"
              onClick={() => setMobileMenuOpen(false)}
              className="flex h-9 items-center justify-center rounded-lg bg-[#171717] px-3 text-xs font-semibold text-white hover:bg-[#E52424]"
            >
              Staff Desk
            </NavLink>
            <Link
              to="/"
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setMobileMenuOpen(false)}
              className="flex h-9 items-center justify-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-white px-3 text-xs font-semibold text-[#252525] hover:bg-[#F3F4F6]"
            >
              <ExternalLink className="h-3.5 w-3.5 text-[#E52424]" />
              Public Site
            </Link>
          </div>
        ) : null}

        {/* Independently Scrollable Navigation List */}
        <nav
          className="min-h-0 flex-1 space-y-5 overflow-y-auto px-3 py-4"
          aria-label="Admin Navigation"
        >
          {ADMIN_NAV_GROUPS.map((section) => (
            <div key={section.group}>
              {!isCompact ? (
                <p className="mb-1.5 px-2.5 text-[11px] font-bold uppercase tracking-wider text-[#525252]">
                  {section.group}
                </p>
              ) : null}
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      title={isCompact ? item.label : undefined}
                      onClick={() => setMobileMenuOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center rounded-lg py-2.5 text-sm font-medium transition-colors ${
                          isCompact ? "justify-center px-2" : "gap-3 px-3"
                        } ${
                          isActive
                            ? "bg-[#E52424] text-white"
                            : "text-[#252525] hover:bg-[#F3F4F6] hover:text-[#171717]"
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <Icon
                            className={`h-4 w-4 shrink-0 ${
                              isActive ? "text-white" : "text-[#525252]"
                            }`}
                          />
                          {!isCompact ? <span className="truncate">{item.label}</span> : null}
                        </>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Fixed Bottom Profile & Sign Out */}
        <div className="shrink-0 border-t border-[#E5E7EB] bg-[#F9FAFB] p-3">
          {isCompact ? (
            <button
              type="button"
              onClick={handleLogout}
              title="Sign Out"
              aria-label="Sign Out"
              className="flex h-10 w-full items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#252525] hover:border-[#E52424] hover:text-[#E52424]"
            >
              <LogOut className="h-4 w-4" />
            </button>
          ) : (
            <div className="rounded-lg border border-[#E5E7EB] bg-white p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="truncate text-sm font-semibold text-[#171717]">
                  {user?.full_name || "Administrator"}
                </p>
                <StatusBadge label={user?.role.name ?? "ADMIN"} tone="crimson" />
              </div>
              <p className="mt-0.5 truncate text-xs text-[#525252]">{user?.email}</p>
              <button
                type="button"
                onClick={handleLogout}
                className="mt-3 flex h-9 w-full items-center justify-center gap-2 rounded-lg border border-[#E5E7EB] bg-[#F9FAFB] px-3 text-xs font-semibold text-[#252525] transition hover:border-[#E52424] hover:bg-red-50 hover:text-[#E52424]"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-[#F7F8FA] text-[#171717] lg:flex overflow-x-hidden">
      {/* Persistent Desktop Sidebar */}
      <aside
        className={`hidden shrink-0 border-r border-[#E5E7EB] bg-white transition-all duration-200 lg:block ${
          collapsed ? "w-20" : "w-[276px]"
        }`}
      >
        <div className="sticky top-0 h-screen">{renderSidebar(false)}</div>
      </aside>

      {/* Mobile Navigation Drawer + Separate Dark Solid-Opacity Backdrop (Zero Blur) */}
      {mobileMenuOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 z-40 bg-black/50"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="fixed inset-y-0 left-0 z-50 flex h-full w-72 max-w-[85vw] flex-col border-r border-[#E5E7EB] bg-white shadow-xl">
            {renderSidebar(true)}
          </aside>
        </div>
      ) : null}

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-2.5 border-b border-[#E5E7EB] bg-white px-3 sm:gap-3 sm:px-6 lg:px-8">
          <div className="flex min-w-0 flex-1 items-center gap-2.5 sm:gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#252525] hover:bg-[#F3F4F6] lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[11px] font-medium text-[#4B5563]">
                <span className="font-semibold text-[#E52424]">Admin Console</span>
                <span className="mx-1 text-[#9CA3AF]">/</span>
                <span>{currentTitle}</span>
              </p>
              <h1 className="truncate text-sm font-bold leading-tight text-[#171717] sm:text-base">
                {currentTitle}
              </h1>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <Link
              to="/admin/notifications"
              title="Notifications"
              aria-label="Notifications"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#525252] hover:bg-[#F3F4F6] hover:text-[#171717]"
            >
              <Bell className="h-4 w-4" />
            </Link>
            <Link
              to="/"
              target="_blank"
              rel="noopener noreferrer"
              className="hidden h-9 items-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-white px-3 text-xs font-semibold text-[#252525] hover:bg-[#F3F4F6] sm:inline-flex"
            >
              <ExternalLink className="h-3.5 w-3.5 text-[#E52424]" />
              Public Site
            </Link>
            <NavLink
              to="/staff/dashboard"
              className="hidden h-9 items-center rounded-lg bg-[#171717] px-3 text-xs font-semibold text-white transition hover:bg-[#E52424] sm:inline-flex"
            >
              Staff Desk
            </NavLink>
          </div>
        </header>

        <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl min-w-0">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
