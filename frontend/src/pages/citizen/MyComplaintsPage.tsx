import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../api';
import { Card, EmptyState, PriorityBadge, StatusBadge, formatDateTime } from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { ComplaintDetail } from '../../types';

export const MyComplaintsPage: React.FC = () => {
  const { authenticated } = useAuth();
  const [items, setItems] = useState<ComplaintDetail[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!authenticated) {
      setLoading(false);
      return;
    }
    api
      .getMyComplaints()
      .then(setItems)
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  }, [authenticated]);

  if (!authenticated) {
    return (
      <div className="max-w-xl mx-auto px-4 py-12">
        <EmptyState
          title="Sign in to view your complaints"
          description="Your personal complaint history is protected behind authenticated session cookies."
          action={
            <Link to="/login" className="px-4 py-2 rounded-lg bg-[var(--cf-blue)] text-white text-sm font-medium">
              Sign In
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">My Complaints</h1>
          <p className="text-sm text-[var(--cf-text-muted)]">Grievances submitted under your authenticated account.</p>
        </div>
        <Link to="/report" className="px-4 py-2 rounded-lg bg-[var(--cf-blue)] text-white text-xs font-semibold">
          Report New Issue
        </Link>
      </div>

      {loading ? (
        <div className="text-sm text-[var(--cf-text-muted)]">Loading your grievances...</div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No complaints submitted yet"
          description="Submit a civic grievance using the 4-step guided wizard to track it here."
        />
      ) : (
        <div className="space-y-3">
          {items.map((c) => (
            <Card key={c.complaint_id} className="p-5 flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1 max-w-2xl">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-sm mono-num">{c.complaint_id}</span>
                  <StatusBadge status={c.status} />
                  <PriorityBadge priority={c.priority} />
                </div>
                <p className="text-sm">{c.complaint_text}</p>
                <div className="text-xs text-[var(--cf-text-muted)]">
                  {c.assigned_department ?? 'Pending Officer Review'} · Submitted {formatDateTime(c.created_at)}
                </div>
              </div>
              <Link
                to={`/track?id=${encodeURIComponent(c.complaint_id)}&token=${encodeURIComponent(c.tracking_token || '')}`}
                className="px-3.5 py-2 rounded-lg border border-[var(--cf-border)] text-xs font-semibold hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                Track Details →
              </Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
