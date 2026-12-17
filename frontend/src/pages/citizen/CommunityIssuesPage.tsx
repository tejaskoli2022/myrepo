import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { MapPin, Search, ThumbsUp } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../api';
import { Card, EmptyState, PriorityBadge, StatusBadge, formatDateTime } from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { CommunityIssue } from '../../types';

export const CommunityIssuesPage: React.FC = () => {
  const { systemInfo } = useAuth();
  const [issues, setIssues] = useState<CommunityIssue[]>([]);
  const [ward, setWard] = useState('');
  const [dept, setDept] = useState('');
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const data = await api.getCommunityIssues({
        ward: ward || undefined,
        department: dept || undefined,
        status: status || undefined,
        search: search || undefined,
      });
      setIssues(data);
    } catch {
      setIssues([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [ward, dept, status]);

  const handleSupport = async (id: string) => {
    try {
      const res = await api.supportCommunityIssue(id, 'AFFECTED');
      if (res.already_supported) {
        toast.info(`You have already supported ${id}.`);
      } else {
        toast.success(`Recorded support on ${id}.`);
        load();
      }
    } catch {
      toast.error('Could not record support.');
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Community Issues</h1>
        <p className="text-sm text-[var(--cf-text-muted)]">
          Privacy-safe public reports showing approximate ward locations and sanitized descriptions. No personal details are ever exposed.
        </p>
      </div>

      <Card className="p-4 flex flex-wrap gap-3 items-center">
        <div className="flex-1 min-w-[200px] flex items-center gap-2 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-1.5">
          <Search className="w-4 h-4 text-[var(--cf-text-muted)]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') load();
            }}
            placeholder="Search neighbourhood issues..."
            className="w-full bg-transparent text-sm focus:outline-none"
          />
        </div>
        <select
          value={ward}
          onChange={(e) => setWard(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-1.5 text-sm"
        >
          <option value="">All Wards</option>
          {(systemInfo?.wards ?? []).map((w) => (
            <option key={w} value={w}>{w}</option>
          ))}
        </select>
        <select
          value={dept}
          onChange={(e) => setDept(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-1.5 text-sm"
        >
          <option value="">All Departments</option>
          {(systemInfo?.departments ?? []).map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-1.5 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="Received">Received</option>
          <option value="Routed">Routed</option>
          <option value="In Progress">In Progress</option>
          <option value="Resolved">Resolved</option>
        </select>
        <button
          type="button"
          onClick={load}
          className="px-3.5 py-1.5 rounded-lg bg-[var(--cf-navy)] text-white text-xs font-semibold cursor-pointer"
        >
          Apply
        </button>
      </Card>

      {loading ? (
        <div className="text-sm text-[var(--cf-text-muted)] py-8 text-center">Loading community reports...</div>
      ) : issues.length === 0 ? (
        <EmptyState title="No matching public issues" description="Try clearing your ward or department filters." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {issues.map((item) => (
            <Card key={item.complaint_id} className="p-5 flex flex-col justify-between gap-4">
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <Link
                    to={`/track?id=${encodeURIComponent(item.complaint_id)}`}
                    className="text-xs font-bold mono-num text-[var(--cf-blue)] hover:underline"
                  >
                    {item.complaint_id}
                  </Link>
                  <div className="flex gap-1.5">
                    <StatusBadge status={item.status} />
                    <PriorityBadge priority={item.priority} />
                  </div>
                </div>
                <p className="text-sm leading-relaxed">{item.summary}</p>
              </div>

              <div className="space-y-3 pt-2 border-t border-[var(--cf-border)]">
                <div className="flex items-center justify-between text-xs text-[var(--cf-text-muted)]">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5" />
                    {item.area_or_ward} · {item.department}
                  </span>
                  <span className="mono-num">{formatDateTime(item.created_at)}</span>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => handleSupport(item.complaint_id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--cf-border)] hover:border-[var(--cf-teal)] text-xs font-medium cursor-pointer"
                  >
                    <ThumbsUp className="w-3.5 h-3.5 text-[var(--cf-teal)]" />
                    I&apos;m also affected ({item.support_count})
                  </button>
                  <Link
                    to={`/track?id=${encodeURIComponent(item.complaint_id)}`}
                    className="text-xs font-medium text-[var(--cf-blue)] hover:underline"
                  >
                    View progress →
                  </Link>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
