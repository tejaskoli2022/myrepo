import React, { useEffect, useState } from 'react';
import { Flame, MapPin } from 'lucide-react';
import { api } from '../../api';
import { CivicMap } from '../../components/ui/CivicMap';
import { Card, PriorityBadge, StatusBadge } from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { GeoData } from '../../types';

export const GeoInsightsPage: React.FC = () => {
  const { systemInfo } = useAuth();
  const [geo, setGeo] = useState<GeoData | null>(null);
  const [dept, setDept] = useState('');
  const [priority, setPriority] = useState('');
  const [status, setStatus] = useState('');
  const [ward, setWard] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [heatmap, setHeatmap] = useState(true);

  const load = async () => {
    try {
      const res = await api.getGeospatial({
        department: dept || undefined,
        priority: priority || undefined,
        status: status || undefined,
        ward: ward || undefined,
      });
      setGeo(res);
    } catch {
      setGeo(null);
    }
  };

  useEffect(() => {
    load();
  }, [dept, priority, status, ward]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Mumbai Geographic Insights</h1>
          <p className="text-xs text-[var(--cf-text-muted)]">
            {geo?.synthetic_disclosure ?? 'Synchronized map and list view with privacy-safe ward coordinates.'}
          </p>
        </div>
        <button
          type="button"
          onClick={() => setHeatmap((h) => !h)}
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium cursor-pointer ${
            heatmap ? 'bg-amber-50 border-amber-300 text-amber-800' : 'border-[var(--cf-border)] bg-[var(--cf-surface)]'
          }`}
        >
          <Flame className="w-3.5 h-3.5" />
          {heatmap ? 'Density Overlay: ON' : 'Density Overlay: OFF'}
        </button>
      </div>

      <Card className="p-3.5 flex flex-wrap gap-2.5 items-center text-xs">
        <select value={dept} onChange={(e) => setDept(e.target.value)} className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5">
          <option value="">All Departments</option>
          {(systemInfo?.departments ?? []).map((d) => <option key={d} value={d}>{d}</option>)}
        </select>
        <select value={priority} onChange={(e) => setPriority(e.target.value)} className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5">
          <option value="">All Priorities</option>
          {['Critical', 'High', 'Medium', 'Low'].map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5">
          <option value="">All Statuses</option>
          {['Received', 'Routed', 'In Progress', 'Resolved'].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select value={ward} onChange={(e) => setWard(e.target.value)} className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5">
          <option value="">All Wards</option>
          {(systemInfo?.wards ?? []).map((w) => <option key={w} value={w}>{w}</option>)}
        </select>
        <span className="ml-auto text-[var(--cf-text-muted)] mono-num">{geo?.markers.length ?? 0} markers shown</span>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 space-y-4">
          <CivicMap
            center={geo?.center ?? [19.076, 72.8777]}
            zoom={11}
            markers={geo?.markers ?? []}
            selectedId={selectedId}
            onSelectMarker={setSelectedId}
            showHeatmapDensity={heatmap}
            heightClass="h-[460px]"
          />

          <Card className="p-4 overflow-x-auto">
            <h2 className="text-xs font-semibold uppercase text-[var(--cf-text-muted)] mb-2">Ward Hotspots & Escalations</h2>
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-[var(--cf-border)] text-[var(--cf-text-muted)]">
                  <th className="py-1.5">Ward</th>
                  <th className="py-1.5">Total</th>
                  <th className="py-1.5">Open</th>
                  <th className="py-1.5">Escalated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--cf-border)]">
                {(geo?.ward_clusters ?? []).map((w) => (
                  <tr key={w.ward}>
                    <td className="py-1.5 font-medium">{w.ward}</td>
                    <td className="py-1.5 mono-num">{w.total}</td>
                    <td className="py-1.5 mono-num">{w.open}</td>
                    <td className="py-1.5 mono-num text-red-600">{w.escalated}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>

        <Card className="lg:col-span-5 p-4 space-y-2.5 max-h-[680px] overflow-y-auto">
          <h2 className="text-xs font-semibold uppercase text-[var(--cf-text-muted)] flex items-center gap-1.5">
            <MapPin className="w-3.5 h-3.5 text-[var(--cf-blue)]" /> Synchronized Case List
          </h2>
          {(geo?.markers ?? []).slice(0, 60).map((m) => (
            <button
              key={m.complaint_id}
              type="button"
              onClick={() => setSelectedId(m.complaint_id)}
              className={`w-full text-left rounded-lg border p-3 text-xs space-y-1 transition cursor-pointer ${
                selectedId === m.complaint_id
                  ? 'border-[var(--cf-blue)] bg-blue-50/50 dark:bg-blue-950/30'
                  : 'border-[var(--cf-border)] hover:border-slate-400'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold mono-num">{m.complaint_id} · {m.ward}</span>
                <div className="flex gap-1">
                  <PriorityBadge priority={m.priority} />
                  <StatusBadge status={m.status} />
                </div>
              </div>
              <p className="text-[var(--cf-text-muted)] line-clamp-2">{m.summary}</p>
            </button>
          ))}
        </Card>
      </div>
    </div>
  );
};
