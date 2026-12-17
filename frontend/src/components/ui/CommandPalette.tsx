import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Moon, Search, Sun } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';

export const CommandPalette: React.FC<{ open: boolean; onClose: () => void }> = ({ open, onClose }) => {
  const [query, setQuery] = useState('');
  const navigate = useNavigate();
  const { isStaff, user } = useAuth();
  const { toggleTheme, theme } = useTheme();

  useEffect(() => {
    if (!open) setQuery('');
  }, [open]);

  if (!open) return null;

  const actions = [
    { label: 'Citizen Home', path: '/' },
    { label: 'Report an Issue (4-Step Wizard)', path: '/report' },
    { label: 'Track Complaint', path: '/track' },
    { label: 'Community Issues', path: '/community' },
    { label: 'Help & Academic Info', path: '/help' },
    ...(isStaff
      ? [
          { label: 'Staff Dashboard', path: '/staff/dashboard' },
          { label: 'Department Workspace & Kanban', path: '/staff/complaints' },
          { label: 'Manual Review Workspace', path: '/staff/review' },
          { label: 'Escalations Queue', path: '/staff/escalations' },
          { label: 'Geographic Insights (Mumbai)', path: '/staff/geo' },
          { label: 'ML Intelligence Lab', path: '/staff/ml-lab' },
          ...(user?.role === 'admin'
            ? [
                { label: 'SLA Configuration & Demo Mode', path: '/staff/settings' },
                { label: 'Model Feedback & Retraining', path: '/staff/feedback' },
              ]
            : []),
        ]
      : []),
  ].filter((a) => a.label.toLowerCase().includes(query.toLowerCase()));

  const isRefQuery = /^GRV-\d{4}-\d+$/i.test(query.trim());

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-20 bg-slate-950/50 p-4" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
        className="w-full max-w-lg rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface)] shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-[var(--cf-border)]">
          <Search className="w-4 h-4 text-[var(--cf-text-muted)]" />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to page or enter GRV-2026-0001..."
            className="flex-1 bg-transparent text-sm focus:outline-none"
          />
          <kbd className="text-[11px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[var(--cf-text-muted)]">
            ESC
          </kbd>
        </div>

        <div className="max-h-72 overflow-y-auto p-2 space-y-1">
          {isRefQuery && (
            <button
              type="button"
              onClick={() => {
                navigate(`/track?id=${encodeURIComponent(query.trim().toUpperCase())}`);
                onClose();
              }}
              className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm bg-blue-50 dark:bg-blue-950/50 text-[var(--cf-blue)] font-medium cursor-pointer"
            >
              <span>Track Reference {query.trim().toUpperCase()}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          )}

          {actions.map((item) => (
            <button
              key={item.path}
              type="button"
              onClick={() => {
                navigate(item.path);
                onClose();
              }}
              className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm hover:bg-slate-100 dark:hover:bg-slate-800 text-left cursor-pointer"
            >
              <span>{item.label}</span>
              <ArrowRight className="w-3.5 h-3.5 text-[var(--cf-text-muted)]" />
            </button>
          ))}

          <button
            type="button"
            onClick={() => {
              toggleTheme();
              onClose();
            }}
            className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm hover:bg-slate-100 dark:hover:bg-slate-800 text-left cursor-pointer border-t border-[var(--cf-border)] mt-1 pt-2"
          >
            <span className="flex items-center gap-2">
              {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
              Switch to {theme === 'light' ? 'Dark' : 'Light'} Theme
            </span>
          </button>
        </div>
      </div>
    </div>
  );
};
