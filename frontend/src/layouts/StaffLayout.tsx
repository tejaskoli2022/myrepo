import React, { useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  CopyCheck,
  FlaskConical,
  Inbox,
  Layers,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Moon,
  Search,
  Settings,
  ShieldAlert,
  Sparkles,
  Sun,
  Users,
} from 'lucide-react';
import { CivicFlowLogo } from '../components/BrandAssets';
import { NotificationMenu } from '../components/ui/NotificationMenu';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import type { UserRole } from '../types';

interface NavGroup {
  heading: string;
  items: { to: string; label: string; icon: React.ReactNode; roles: UserRole[] }[];
}

export const StaffLayout: React.FC<{ onOpenCommand: () => void }> = ({ onOpenCommand }) => {
  const { user, logout, demoMode } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quickRef, setQuickRef] = useState('');
  const location = useLocation();
  const navigate = useNavigate();

  const role = user?.role ?? 'citizen';

  const groups: NavGroup[] = [
    {
      heading: 'OVERVIEW',
      items: [
        {
          to: '/staff/dashboard',
          label: 'Dashboard',
          icon: <LayoutDashboard className="w-4 h-4" />,
          roles: ['operator', 'department_officer', 'department_manager', 'admin'],
        },
      ],
    },
    {
      heading: 'GRIEVANCE MANAGEMENT',
      items: [
        {
          to: '/staff/complaints',
          label: 'Department Workspace',
          icon: <Layers className="w-4 h-4" />,
          roles: ['operator', 'department_officer', 'department_manager', 'admin'],
        },
        {
          to: '/staff/review',
          label: 'Manual Review',
          icon: <Inbox className="w-4 h-4" />,
          roles: ['operator', 'admin'],
        },
        {
          to: '/staff/escalations',
          label: 'Escalations',
          icon: <AlertOctagon className="w-4 h-4" />,
          roles: ['operator', 'department_officer', 'department_manager', 'admin'],
        },
        {
          to: '/staff/duplicates',
          label: 'Duplicate Cases',
          icon: <CopyCheck className="w-4 h-4" />,
          roles: ['operator', 'department_manager', 'admin'],
        },
      ],
    },
    {
      heading: 'INTELLIGENCE',
      items: [
        {
          to: '/staff/geo',
          label: 'Geographic Insights',
          icon: <MapPin className="w-4 h-4" />,
          roles: ['operator', 'department_officer', 'department_manager', 'admin'],
        },
        {
          to: '/staff/analytics',
          label: 'Analytics & Reports',
          icon: <BarChart3 className="w-4 h-4" />,
          roles: ['operator', 'department_manager', 'admin'],
        },
        {
          to: '/staff/ml-lab',
          label: 'ML Intelligence Lab',
          icon: <FlaskConical className="w-4 h-4" />,
          roles: ['operator', 'department_manager', 'admin'],
        },
        {
          to: '/staff/feedback',
          label: 'Model Feedback',
          icon: <Sparkles className="w-4 h-4" />,
          roles: ['operator', 'admin'],
        },
      ],
    },
    {
      heading: 'ADMINISTRATION',
      items: [
        {
          to: '/staff/users',
          label: 'Users & Roles',
          icon: <Users className="w-4 h-4" />,
          roles: ['admin'],
        },
        {
          to: '/staff/audit',
          label: 'Audit Logs',
          icon: <Activity className="w-4 h-4" />,
          roles: ['admin'],
        },
        {
          to: '/staff/settings',
          label: 'SLA & Demo Controls',
          icon: <Settings className="w-4 h-4" />,
          roles: ['admin', 'operator'],
        },
      ],
    },
  ];

  const pathPart = location.pathname.split('/').pop() || 'dashboard';

  return (
    <div className="min-h-screen flex bg-[var(--cf-bg)]">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden md:flex flex-col border-r border-[var(--cf-border)] bg-[var(--cf-surface)] transition-all duration-200 ${
          collapsed ? 'w-16' : 'w-64'
        }`}
      >
        <div className="h-16 px-3.5 border-b border-[var(--cf-border)] flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5 overflow-hidden">
            <CivicFlowLogo className="w-8 h-8 shrink-0" />
            {!collapsed && (
              <div className="leading-tight truncate">
                <span className="font-bold text-sm block">CivicFlow</span>
                <span className="text-[10px] text-[var(--cf-text-muted)] uppercase tracking-wider">
                  Staff Console
                </span>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label="Toggle sidebar"
            className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-2.5 space-y-5" aria-label="Staff sidebar">
          {groups.map((grp) => {
            const visibleItems = grp.items.filter((it) => it.roles.includes(role));
            if (visibleItems.length === 0) return null;
            return (
              <div key={grp.heading}>
                {!collapsed && (
                  <div className="px-2.5 mb-1.5 text-[10px] font-semibold tracking-wider text-[var(--cf-text-muted)] uppercase">
                    {grp.heading}
                  </div>
                )}
                <div className="space-y-0.5">
                  {visibleItems.map((it) => (
                    <NavLink
                      key={it.to}
                      to={it.to}
                      title={it.label}
                      className={({ isActive }) =>
                        `flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-sm font-medium transition ${
                          isActive
                            ? 'bg-blue-50 text-[var(--cf-blue)] dark:bg-blue-950/60 dark:text-blue-300'
                            : 'text-[var(--cf-text-muted)] hover:text-[var(--cf-text)] hover:bg-slate-100 dark:hover:bg-slate-800'
                        }`
                      }
                    >
                      {it.icon}
                      {!collapsed && <span className="truncate">{it.label}</span>}
                    </NavLink>
                  ))}
                </div>
              </div>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[var(--cf-border)]">
          <Link
            to="/"
            className="flex items-center justify-center gap-2 px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {!collapsed ? 'Citizen Portal' : 'Home'}
          </Link>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-16 border-b border-[var(--cf-border)] bg-[var(--cf-surface)]/95 backdrop-blur-xs px-4 sm:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen((o) => !o)}
              aria-label="Open menu"
              className="md:hidden p-2 rounded-lg border border-[var(--cf-border)]"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="text-xs sm:text-sm flex items-center gap-1.5 truncate">
              <span className="text-[var(--cf-text-muted)]">Staff</span>
              <span className="text-[var(--cf-text-muted)]">/</span>
              <span className="font-semibold capitalize">{pathPart.replace('-', ' ')}</span>
              {demoMode && (
                <span className="hidden sm:inline-block ml-2 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                  DEMO MODE
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (quickRef.trim()) {
                  navigate(`/staff/complaints?search=${encodeURIComponent(quickRef.trim())}`);
                }
              }}
              className="hidden sm:flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)]"
            >
              <Search className="w-3.5 h-3.5 text-[var(--cf-text-muted)]" />
              <input
                type="text"
                value={quickRef}
                onChange={(e) => setQuickRef(e.target.value)}
                placeholder="Search ID or keyword..."
                className="bg-transparent text-xs w-36 focus:outline-none"
              />
            </form>

            <button
              type="button"
              onClick={onOpenCommand}
              className="hidden lg:inline-flex items-center gap-1 px-2 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs text-[var(--cf-text-muted)] cursor-pointer"
            >
              <kbd className="text-[11px]">⌘K</kbd>
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="p-2 rounded-lg border border-[var(--cf-border)] hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
            >
              {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            </button>

            <NotificationMenu />

            {user && (
              <div className="flex items-center gap-2 pl-2 border-l border-[var(--cf-border)]">
                <div className="hidden sm:block text-right leading-tight">
                  <div className="text-xs font-semibold truncate max-w-[130px]">{user.full_name}</div>
                  <div className="text-[10px] text-[var(--cf-text-muted)] capitalize">
                    {user.role.replace('_', ' ')}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await logout();
                    navigate('/login');
                  }}
                  aria-label="Logout"
                  className="p-2 rounded-lg border border-[var(--cf-border)] text-[var(--cf-text-muted)] hover:text-red-600 cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>
        </header>

        {mobileOpen && (
          <div className="md:hidden border-b border-[var(--cf-border)] bg-[var(--cf-surface)] p-3 space-y-2">
            {groups.map((grp) =>
              grp.items
                .filter((it) => it.roles.includes(role))
                .map((it) => (
                  <NavLink
                    key={it.to}
                    to={it.to}
                    onClick={() => setMobileOpen(false)}
                    className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    {it.icon}
                    <span>{it.label}</span>
                  </NavLink>
                ))
            )}
          </div>
        )}

        <main className="flex-1 p-4 sm:p-6 max-w-[1600px] w-full mx-auto">
          {!user || user.role === 'citizen' ? (
            <div className="max-w-lg mx-auto mt-12 rounded-xl border border-amber-200 bg-[var(--cf-surface)] p-8 text-center space-y-3">
              <ShieldAlert className="w-10 h-10 text-amber-600 mx-auto" />
              <h2 className="text-lg font-bold">Staff Authentication Required</h2>
              <p className="text-sm text-[var(--cf-text-muted)]">
                Please sign in with an authorized Intake Operator, Department Officer, Manager, or Administrator account.
              </p>
              <Link
                to="/login"
                className="inline-block px-4 py-2 rounded-lg bg-[var(--cf-blue)] text-white text-sm font-medium"
              >
                Go to Sign In
              </Link>
            </div>
          ) : (
            <Outlet />
          )}
        </main>
      </div>
    </div>
  );
};
