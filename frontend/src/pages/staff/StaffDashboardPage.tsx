import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, AlertTriangle, Clock, Download, RefreshCw, Table as TableIcon } from 'lucide-react';
import { api } from '../../api';
import { AnimatedCounter, Card, ErrorState, SkeletonCard, formatDateTime } from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { AdminDashboardData } from '../../types';

const COLORS = ['#2563eb', '#0d9488', '#d97706', '#dc2626', '#7c3aed', '#0891b2', '#64748b'];

export const StaffDashboardPage: React.FC = () => {
  const { systemInfo } = useAuth();
  const navigate = useNavigate();
  const [days, setDays] = useState(90);
  const [department, setDepartment] = useState('');
  const [ward, setWard] = useState('');
  const [priority, setPriority] = useState('');
  const [status, setStatus] = useState('');
  const [data, setData] = useState<AdminDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showTableAlt, setShowTableAlt] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAdminDashboard({
        days,
        department: department || undefined,
        ward: ward || undefined,
        priority: priority || undefined,
        status: status || undefined,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [days, department, ward, priority, status]);

  const exportCsv = () => {
    if (!data) return;
    const rows = [
      ['Department', 'Total', 'Open', 'Resolved', 'Escalated'],
      ...data.department_performance.map((d) => [d.department, d.total, d.open, d.resolved, d.escalated]),
    ];
    const csv = rows.map((r) => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `civicflow_dashboard_${days}d.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading && !data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <SkeletonCard rows={2} />
        <SkeletonCard rows={2} />
        <SkeletonCard rows={2} />
        <SkeletonCard rows={2} />
      </div>
    );
  }

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const { kpis } = data;
  const kpiCards = [
    { label: 'Total Complaints', val: kpis.total_complaints, to: '/staff/complaints', color: 'text-[var(--cf-text)]' },
    { label: 'Open Complaints', val: kpis.open_complaints, to: '/staff/complaints?status=In%20Progress', color: 'text-[var(--cf-blue)]' },
    { label: 'Resolved Complaints', val: kpis.resolved_complaints, to: '/staff/complaints?status=Resolved', color: 'text-emerald-600' },
    { label: 'Pending Manual Review', val: kpis.pending_manual_review, to: '/staff/review', color: 'text-amber-600' },
    { label: 'Escalated Cases', val: kpis.escalated_complaints, to: '/staff/escalations', color: 'text-red-600' },
    { label: 'SLA Compliance Rate', val: kpis.sla_compliance_rate ?? 0, suffix: '%', dec: 1, to: '/staff/escalations', color: 'text-[var(--cf-teal)]' },
    { label: 'Median Resolution Time', val: kpis.median_resolution_hours ?? 0, suffix: 'h', dec: 1, to: '/staff/analytics', color: 'text-[var(--cf-text)]' },
    { label: 'Auto-Routing Rate', val: kpis.auto_routing_rate, suffix: '%', dec: 1, to: '/staff/ml-lab', color: 'text-[var(--cf-blue)]' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Operations Dashboard</h1>
          <p className="text-xs text-[var(--cf-text-muted)]">
            Live database telemetry across departments, SLAs, manual reviews, and ward trends.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowTableAlt((s) => !s)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] text-xs font-medium cursor-pointer"
          >
            <TableIcon className="w-3.5 h-3.5" />
            {showTableAlt ? 'Show Charts' : 'Accessible Tables'}
          </button>
          <button
            type="button"
            onClick={exportCsv}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] text-xs font-medium cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={load}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[var(--cf-navy)] text-white text-xs font-medium cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      {/* Filters */}
      <Card className="p-3.5 flex flex-wrap gap-2.5 items-center">
        {[
          { label: 'Today', v: 1 },
          { label: 'Last 7d', v: 7 },
          { label: 'Last 30d', v: 30 },
          { label: 'Last 90d', v: 90 },
        ].map((opt) => (
          <button
            key={opt.v}
            type="button"
            onClick={() => setDays(opt.v)}
            className={`px-3 py-1 rounded-lg text-xs font-medium border cursor-pointer ${
              days === opt.v
                ? 'bg-[var(--cf-blue)] text-white border-[var(--cf-blue)]'
                : 'border-[var(--cf-border)] hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            {opt.label}
          </button>
        ))}

        <select
          value={department}
          onChange={(e) => setDepartment(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1 text-xs"
        >
          <option value="">All Departments</option>
          {(systemInfo?.departments ?? []).map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>

        <select
          value={ward}
          onChange={(e) => setWard(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1 text-xs"
        >
          <option value="">All Wards</option>
          {(systemInfo?.wards ?? []).map((w) => (
            <option key={w} value={w}>{w}</option>
          ))}
        </select>

        <select
          value={priority}
          onChange={(e) => setPriority(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1 text-xs"
        >
          <option value="">All Priorities</option>
          {['Critical', 'High', 'Medium', 'Low'].map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>

        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1 text-xs"
        >
          <option value="">All Statuses</option>
          {['Received', 'Routed', 'In Progress', 'Resolved'].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </Card>

      {/* 8 Clickable KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
        {kpiCards.map((c) => (
          <button
            key={c.label}
            type="button"
            onClick={() => navigate(c.to)}
            className="text-left rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface)] p-4 hover:border-[var(--cf-blue)] transition cursor-pointer"
          >
            <div className="text-xs text-[var(--cf-text-muted)]">{c.label}</div>
            <div className={`text-2xl font-bold mt-1 ${c.color}`}>
              <AnimatedCounter value={c.val} suffix={c.suffix} decimals={c.dec} />
            </div>
          </button>
        ))}
      </div>

      {/* Charts or Accessible Table Alternative */}
      {showTableAlt ? (
        <Card className="p-5 overflow-x-auto">
          <h2 className="text-sm font-semibold mb-3">Department Performance Summary Table</h2>
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="border-b border-[var(--cf-border)] text-[var(--cf-text-muted)]">
                <th className="py-2">Department</th>
                <th className="py-2">Total</th>
                <th className="py-2">Open</th>
                <th className="py-2">Resolved</th>
                <th className="py-2">Escalated</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--cf-border)]">
              {data.department_performance.map((d) => (
                <tr key={d.department}>
                  <td className="py-2 font-medium">{d.department}</td>
                  <td className="py-2 mono-num">{d.total}</td>
                  <td className="py-2 mono-num">{d.open}</td>
                  <td className="py-2 mono-num">{d.resolved}</td>
                  <td className="py-2 mono-num">{d.escalated}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <Card className="lg:col-span-7 p-5">
            <h2 className="text-sm font-semibold mb-3">Received vs Resolved Trend</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.daily_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--cf-border)" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="received" stroke="#2563eb" fill="#2563eb" fillOpacity={0.18} name="Received" />
                  <Area type="monotone" dataKey="resolved" stroke="#0d9488" fill="#0d9488" fillOpacity={0.22} name="Resolved" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="lg:col-span-5 p-5">
            <h2 className="text-sm font-semibold mb-3">Department Load (Open vs Resolved)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.department_performance} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--cf-border)" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="department" type="category" width={95} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="resolved" stackId="a" fill="#0d9488" name="Resolved" />
                  <Bar dataKey="open" stackId="a" fill="#2563eb" name="Open" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="lg:col-span-4 p-5">
            <h2 className="text-sm font-semibold mb-3">Priority Breakdown</h2>
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={data.priority_distribution} dataKey="value" nameKey="name" innerRadius={42} outerRadius={72}>
                    {data.priority_distribution.map((_, idx) => (
                      <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="lg:col-span-4 p-5">
            <h2 className="text-sm font-semibold mb-3">Open Complaint Ageing</h2>
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.ageing_buckets}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--cf-border)" />
                  <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#d97706" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="lg:col-span-4 p-5">
            <h2 className="text-sm font-semibold mb-3">Routing Method Split</h2>
            <div className="h-52">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.routing_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--cf-border)" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="value" fill="#0d9488" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>
      )}

      {/* Attention Panel & Activity Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-7 p-5 space-y-4">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600" />
            <h2 className="text-sm font-semibold">Requires Immediate Attention</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="space-y-2">
              <div className="font-semibold text-[var(--cf-text-muted)] uppercase">Critical Open Cases</div>
              {data.attention_panel.critical_open.length === 0 ? (
                <p className="text-[var(--cf-text-muted)]">No critical open cases.</p>
              ) : (
                data.attention_panel.critical_open.map((c) => (
                  <button
                    key={c.complaint_id}
                    type="button"
                    onClick={() => navigate(`/staff/complaints?search=${c.complaint_id}`)}
                    className="w-full text-left rounded-lg border border-red-200 dark:border-red-900 p-2.5 hover:bg-red-50/40 cursor-pointer"
                  >
                    <div className="font-bold mono-num text-red-700 dark:text-red-300">
                      {c.complaint_id} · {c.department}
                    </div>
                    <div className="truncate text-[var(--cf-text-muted)]">{c.summary}</div>
                  </button>
                ))
              )}
            </div>

            <div className="space-y-2">
              <div className="font-semibold text-[var(--cf-text-muted)] uppercase flex items-center gap-1">
                <Clock className="w-3.5 h-3.5" /> Nearing SLA Breach (&lt; 12h)
              </div>
              {data.attention_panel.nearing_sla.length === 0 ? (
                <p className="text-[var(--cf-text-muted)]">No cases within 12h of deadline.</p>
              ) : (
                data.attention_panel.nearing_sla.map((c) => (
                  <button
                    key={c.complaint_id}
                    type="button"
                    onClick={() => navigate(`/staff/complaints?search=${c.complaint_id}`)}
                    className="w-full text-left rounded-lg border border-amber-200 dark:border-amber-900 p-2.5 hover:bg-amber-50/40 cursor-pointer"
                  >
                    <div className="flex justify-between font-bold mono-num">
                      <span>{c.complaint_id}</span>
                      <span className="text-amber-700">{c.hours_remaining}h left</span>
                    </div>
                    <div className="text-[var(--cf-text-muted)]">{c.department} · {c.priority}</div>
                  </button>
                ))
              )}
            </div>
          </div>
        </Card>

        <Card className="lg:col-span-5 p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-[var(--cf-blue)]" />
            <h2 className="text-sm font-semibold">Live Audit Activity Feed</h2>
          </div>
          <div className="space-y-2 max-h-64 overflow-y-auto text-xs">
            {data.activity_feed.map((ev) => (
              <div key={ev.id} className="rounded-lg border border-[var(--cf-border)] p-2.5 flex justify-between gap-2">
                <div>
                  <span className="font-semibold">{ev.event_type}</span>
                  <div className="text-[var(--cf-text-muted)]">
                    {ev.actor_name} {ev.target_id ? `· ${ev.target_id}` : ''}
                  </div>
                </div>
                <span className="mono-num text-[var(--cf-text-muted)] shrink-0">{formatDateTime(ev.created_at)}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
