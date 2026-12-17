import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck } from 'lucide-react';
import { api } from '../../api';
import type { NotificationFeed } from '../../types';
import { formatDateTime } from './Primitives';

export const NotificationMenu: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [feed, setFeed] = useState<NotificationFeed>({ unread_count: 0, items: [] });
  const navigate = useNavigate();

  const load = async () => {
    try {
      const data = await api.getNotifications();
      setFeed(data);
    } catch {
      // ignore if offline
    }
  };

  useEffect(() => {
    load();
    let es: EventSource | null = null;
    try {
      es = new EventSource('/api/notifications/stream');
      es.addEventListener('notification', () => {
        load();
      });
    } catch {
      // fallback polling
    }
    const timer = window.setInterval(load, 30000);
    return () => {
      es?.close();
      window.clearInterval(timer);
    };
  }, []);

  const handleMarkRead = async (id: number, complaintId: string | null) => {
    await api.markNotificationRead(id);
    await load();
    setOpen(false);
    if (complaintId) {
      navigate(`/track?id=${encodeURIComponent(complaintId)}`);
    }
  };

  const handleMarkAll = async () => {
    await api.markAllNotificationsRead();
    await load();
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-label="Notifications"
        className="relative p-2 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
      >
        <Bell className="w-4 h-4" />
        {feed.unread_count > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center mono-num">
            {feed.unread_count > 99 ? '99+' : feed.unread_count}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface)] shadow-xl z-40 overflow-hidden">
          <div className="px-4 py-2.5 border-b border-[var(--cf-border)] flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[var(--cf-text-muted)]">
              Notifications ({feed.unread_count} unread)
            </span>
            <button
              type="button"
              onClick={handleMarkAll}
              className="inline-flex items-center gap-1 text-xs text-[var(--cf-blue)] hover:underline cursor-pointer"
            >
              <CheckCheck className="w-3.5 h-3.5" />
              Mark all read
            </button>
          </div>
          <div className="max-h-80 overflow-y-auto divide-y divide-[var(--cf-border)]">
            {feed.items.length === 0 ? (
              <div className="p-6 text-center text-xs text-[var(--cf-text-muted)]">No notifications yet.</div>
            ) : (
              feed.items.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => handleMarkRead(n.id, n.complaint_id)}
                  className={`w-full text-left px-4 py-3 hover:bg-slate-50 dark:hover:bg-slate-800/60 transition cursor-pointer ${
                    !n.is_read ? 'bg-blue-50/40 dark:bg-blue-950/20' : ''
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold">{n.title}</span>
                    <span className="text-[11px] text-[var(--cf-text-muted)] mono-num">
                      {formatDateTime(n.created_at)}
                    </span>
                  </div>
                  <p className="text-xs text-[var(--cf-text-muted)] mt-0.5 line-clamp-2">{n.message}</p>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};
