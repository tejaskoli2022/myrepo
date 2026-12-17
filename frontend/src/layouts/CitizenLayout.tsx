import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { LogOut, Menu, Moon, Search, ShieldCheck, Sun, User, X } from 'lucide-react';
import { CivicFlowLogo } from '../components/BrandAssets';
import { NotificationMenu } from '../components/ui/NotificationMenu';
import { useAuth } from '../context/AuthContext';
import { UI_COPY, useTheme, type UiLanguage } from '../context/ThemeContext';

export const CitizenLayout: React.FC<{ onOpenCommand: () => void }> = ({ onOpenCommand }) => {
  const { user, authenticated, logout, isStaff, systemInfo } = useAuth();
  const { theme, toggleTheme, language, setLanguage } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navigate = useNavigate();
  const copy = UI_COPY[language];

  const navItems = [
    { to: '/', label: copy.navHome, end: true },
    { to: '/report', label: copy.navReport },
    { to: '/track', label: copy.navTrack },
    ...(authenticated ? [{ to: '/my-complaints', label: copy.navMy }] : []),
    { to: '/community', label: copy.navCommunity },
    { to: '/help', label: copy.navHelp },
  ];

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-30 border-b border-[var(--cf-border)] bg-[var(--cf-surface)]/95 backdrop-blur-xs">
        <div className="max-w-[1400px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <Link to="/" className="flex items-center gap-2.5">
              <CivicFlowLogo className="w-8 h-8" />
              <div className="leading-tight">
                <span className="font-bold text-base tracking-tight block">CivicFlow</span>
                <span className="text-[11px] text-[var(--cf-text-muted)] hidden 2xl:block">
                  AI-Powered Public Grievance Management
                </span>
              </div>
            </Link>
          </div>

          <nav className="hidden xl:flex items-center gap-1" aria-label="Citizen navigation">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `px-2.5 py-1.5 rounded-lg text-sm font-medium whitespace-nowrap transition ${
                    isActive
                      ? 'bg-blue-50 text-[var(--cf-blue)] dark:bg-blue-950/60 dark:text-blue-300'
                      : 'text-[var(--cf-text-muted)] hover:text-[var(--cf-text)] hover:bg-slate-100 dark:hover:bg-slate-800'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={onOpenCommand}
              aria-label="Open command palette"
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs text-[var(--cf-text-muted)] hover:text-[var(--cf-text)] cursor-pointer"
            >
              <Search className="w-3.5 h-3.5" />
              <kbd className="px-1 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px]">⌘K</kbd>
            </button>

            <select
              aria-label="Language selector"
              value={language}
              onChange={(e) => setLanguage(e.target.value as UiLanguage)}
              className="hidden sm:block rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2 py-1.5 text-xs font-medium cursor-pointer"
            >
              <option value="en">EN</option>
              <option value="hi">हिंदी</option>
              <option value="mr">मराठी</option>
            </select>

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="p-2 rounded-lg border border-[var(--cf-border)] hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
            >
              {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            </button>

            <NotificationMenu />

            {isStaff && (
              <Link
                to="/staff/dashboard"
                className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[var(--cf-navy)] text-white text-xs font-medium whitespace-nowrap hover:opacity-95"
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                Staff Portal
              </Link>
            )}

            {authenticated && user ? (
              <div className="hidden sm:flex items-center gap-1.5">
                <Link
                  to="/profile"
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  <User className="w-3.5 h-3.5 shrink-0" />
                  <span className="hidden lg:inline max-w-[85px] truncate">{user.full_name}</span>
                </Link>
                <button
                  type="button"
                  onClick={async () => {
                    await logout();
                    navigate('/');
                  }}
                  aria-label="Sign out"
                  className="p-2 rounded-lg border border-[var(--cf-border)] text-[var(--cf-text-muted)] hover:text-red-600 cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <Link
                to="/login"
                className="px-3 py-1.5 rounded-lg bg-[var(--cf-blue)] text-white text-xs font-semibold hover:opacity-95"
              >
                Sign In
              </Link>
            )}

            <button
              type="button"
              onClick={() => setMobileOpen((m) => !m)}
              aria-label="Toggle mobile menu"
              className="xl:hidden p-2 rounded-lg border border-[var(--cf-border)] cursor-pointer"
            >
              {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="xl:hidden border-t border-[var(--cf-border)] px-4 py-3 space-y-1 bg-[var(--cf-surface)]">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `block px-3 py-2 rounded-lg text-sm font-medium ${
                    isActive ? 'bg-blue-50 text-[var(--cf-blue)] dark:bg-blue-950/60' : ''
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
            <div className="pt-2 mt-2 border-t border-[var(--cf-border)] flex items-center justify-between gap-2">
              <select
                aria-label="Mobile language selector"
                value={language}
                onChange={(e) => setLanguage(e.target.value as UiLanguage)}
                className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5 text-xs font-medium"
              >
                <option value="en">English (EN)</option>
                <option value="hi">हिंदी (HI)</option>
                <option value="mr">मराठी (MR)</option>
              </select>
              {authenticated && user && (
                <button
                  type="button"
                  onClick={async () => {
                    await logout();
                    setMobileOpen(false);
                    navigate('/');
                  }}
                  className="px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium text-red-600"
                >
                  Sign Out
                </button>
              )}
            </div>
            {isStaff && (
              <Link
                to="/staff/dashboard"
                onClick={() => setMobileOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-semibold text-[var(--cf-teal)]"
              >
                Open Staff Workspace →
              </Link>
            )}
          </div>
        )}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-[var(--cf-border)] bg-[var(--cf-surface)] py-8 px-4 sm:px-6 text-xs text-[var(--cf-text-muted)]">
        <div className="max-w-7xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2 font-semibold text-[var(--cf-text)]">
              <CivicFlowLogo className="w-6 h-6" />
              <span>CivicFlow</span>
            </div>
            <p>
              Academic prototype of the <strong>Public Grievance Auto-Routing System</strong> (Team 11: Sohail Shaikh, Tejas Koli, Shadab Shaikh).
            </p>
          </div>
          <div className="space-y-1">
            <div className="font-semibold text-[var(--cf-text)]">Citizen Resources</div>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link to="/report" className="hover:underline">Report an Issue</Link>
              <Link to="/track" className="hover:underline">Track Complaint</Link>
              <Link to="/community" className="hover:underline">Community Issues</Link>
              <Link to="/help" className="hover:underline">Help, Privacy & About</Link>
            </div>
          </div>
          <div className="space-y-1">
            <div className="font-semibold text-[var(--cf-text)]">Academic Demonstration Disclosure</div>
            <p>
              {systemInfo?.disclaimer ??
                'Standalone academic demonstrator with configurable SLA rules. Not affiliated with an actual government authority.'}
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
};
