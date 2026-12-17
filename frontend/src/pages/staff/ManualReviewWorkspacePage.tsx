import React, { useEffect, useState } from 'react';
import { CheckCircle2, Clock, RefreshCw, Search, ShieldAlert } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../api';
import {
  Card,
  EmptyState,
  PriorityBadge,
  SLABadge,
  formatDateTime,
} from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { ComplaintDetail } from '../../types';

const OVERRIDE_CATEGORIES = [
  'Incorrect classification',
  'Multiple civic issues',
  'Insufficient information',
  'Wrong jurisdiction',
  'Ambiguous description',
  'Model unavailable',
  'Other',
];

function highlightTerms(text: string, terms: string[]): React.ReactNode {
  if (!terms.length) return text;
  const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).filter(Boolean);
  if (!escaped.length) return text;
  const re = new RegExp(`\\b(${escaped.join('|')})\\b`, 'gi');
  const parts = text.split(re);
  return parts.map((part, i) =>
    re.test(part) ? (
      <mark key={i} className="bg-amber-200/70 dark:bg-amber-900/70 px-0.5 rounded">
        {part}
      </mark>
    ) : (
      part
    )
  );
}

export const ManualReviewWorkspacePage: React.FC = () => {
  const { systemInfo } = useAuth();
  const [queue, setQueue] = useState<ComplaintDetail[]>([]);
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [targetDept, setTargetDept] = useState('Roads');
  const [overrideCategory, setOverrideCategory] = useState(OVERRIDE_CATEGORIES[0]);
  const [reason, setReason] = useState('');
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const items = await api.listReviewQueue();
      setQueue(items);
      if (items.length > 0) {
        const cur = items.find((c) => c.complaint_id === selectedId) ?? items[0];
        selectCase(cur);
      } else {
        setSelectedId(null);
      }
    } catch {
      setQueue([]);
    } finally {
      setLoading(false);
    }
  };

  const selectCase = async (c: ComplaintDetail) => {
    setSelectedId(c.complaint_id);
    setTargetDept(c.latest_routing?.predicted_department ?? systemInfo?.departments[0] ?? 'Roads');
    setReason('');
    try {
      await api.acquireReviewLock(c.complaint_id);
    } catch (err) {
      toast.warning(err instanceof Error ? err.message : 'Case locked by another reviewer.');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = queue.filter(
    (c) =>
      !search.trim() ||
      c.complaint_id.toLowerCase().includes(search.toLowerCase()) ||
      c.complaint_text.toLowerCase().includes(search.toLowerCase())
  );
  const selected = filtered.find((c) => c.complaint_id === selectedId) ?? filtered[0] ?? null;

  const submitDecision = async (action: 'CONFIRM' | 'OVERRIDE') => {
    if (!selected || submitting) return;
    setSubmitting(true);
    try {
      await api.reviewComplaint(selected.complaint_id, {
        department_name: targetDept,
        action,
        reason,
        override_category: action === 'OVERRIDE' ? overrideCategory : undefined,
      });
      toast.success(`${selected.complaint_id} assigned to ${targetDept}`);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not save review decision.');
    } finally {
      setSubmitting(false);
    }
  };

  // Keyboard shortcuts: J next, K prev, C confirm if matching predicted
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement)?.tagName)) return;
      if (!filtered.length || !selected) return;
      const idx = filtered.findIndex((c) => c.complaint_id === selected.complaint_id);
      if (e.key.toLowerCase() === 'j' && idx < filtered.length - 1) selectCase(filtered[idx + 1]);
      if (e.key.toLowerCase() === 'k' && idx > 0) selectCase(filtered[idx - 1]);
      if (e.key.toLowerCase() === 'c' && selected.latest_routing?.predicted_department === targetDept) {
        submitDecision('CONFIRM');
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [filtered, selected, targetDept]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Manual Review Workspace</h1>
          <p className="text-xs text-[var(--cf-text-muted)]">
            Focused 3-panel triage with independent triage SLA tracking, concurrent review lock, and keyboard shortcuts (J/K navigate, C confirm).
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] text-xs font-medium cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh ({queue.length})
        </button>
      </div>

      {queue.length === 0 ? (
        <EmptyState
          title="Manual review queue is clear"
          description="All incoming complaints exceeded the confidence threshold or have already been verified by an intake officer."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* LEFT PANEL: Queue */}
          <Card className="lg:col-span-4 p-3 space-y-3 max-h-[720px] flex flex-col">
            <div className="flex items-center gap-2 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-2.5 py-1.5">
              <Search className="w-3.5 h-3.5 text-[var(--cf-text-muted)]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search pending reviews..."
                className="w-full bg-transparent text-xs focus:outline-none"
              />
            </div>

            <div className="flex-1 overflow-y-auto space-y-2 pr-1">
              {filtered.map((item) => {
                const isActive = item.complaint_id === selected?.complaint_id;
                const conf = item.latest_routing?.confidence_score;
                return (
                  <button
                    key={item.complaint_id}
                    type="button"
                    onClick={() => selectCase(item)}
                    className={`w-full text-left rounded-xl border p-3 transition cursor-pointer ${
                      isActive
                        ? 'border-[var(--cf-blue)] bg-blue-50/50 dark:bg-blue-950/30'
                        : 'border-[var(--cf-border)] hover:border-slate-400'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-xs font-bold mono-num">{item.complaint_id}</span>
                      <PriorityBadge priority={item.priority} />
                    </div>
                    <p className="text-xs line-clamp-2 mb-2">{item.complaint_text}</p>
                    <div className="flex items-center justify-between text-[11px] text-[var(--cf-text-muted)]">
                      <span>{conf != null ? `${(conf * 100).toFixed(0)}% conf.` : 'Fallback'}</span>
                      {item.sla_summary && <SLABadge badge={item.sla_summary.sla_badge} />}
                    </div>
                  </button>
                );
              })}
            </div>
          </Card>

          {/* CENTRE PANEL: Context & Highlighted Terms */}
          <Card className="lg:col-span-4 p-5 space-y-4">
            {selected && (
              <>
                <div className="flex items-center justify-between border-b border-[var(--cf-border)] pb-3">
                  <div>
                    <div className="text-[11px] text-[var(--cf-text-muted)]">Complaint Details</div>
                    <h2 className="text-lg font-bold mono-num">{selected.complaint_id}</h2>
                  </div>
                  <PriorityBadge priority={selected.priority} />
                </div>

                <div className="rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface-subtle)] p-4 text-sm leading-relaxed">
                  {highlightTerms(
                    selected.complaint_text,
                    (selected.latest_routing?.top_terms ?? []).map((t) => t.term)
                  )}
                </div>

                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-lg border border-[var(--cf-border)] p-2.5">
                    <div className="text-[var(--cf-text-muted)]">Area / Ward</div>
                    <div className="font-semibold mt-0.5">{selected.area_or_ward ?? 'Mumbai'}</div>
                  </div>
                  <div className="rounded-lg border border-[var(--cf-border)] p-2.5">
                    <div className="text-[var(--cf-text-muted)] flex items-center gap-1">
                      <Clock className="w-3 h-3" /> Triage Deadline
                    </div>
                    <div className="font-semibold mt-0.5 mono-num">{formatDateTime(selected.triage_deadline)}</div>
                  </div>
                </div>

                {selected.attachments.length > 0 && (
                  <div className="grid grid-cols-2 gap-2">
                    {selected.attachments.map((a) => (
                      <img key={a.id} src={a.url} alt={a.file_name} className="w-full h-24 object-cover rounded-lg border border-[var(--cf-border)]" />
                    ))}
                  </div>
                )}

                {selected.priority_reason && (
                  <div className="rounded-lg border border-[var(--cf-border)] p-3 text-xs text-[var(--cf-text-muted)]">
                    <strong>Priority Basis:</strong> {selected.priority_reason}
                  </div>
                )}
              </>
            )}
          </Card>

          {/* RIGHT PANEL: AI Recommendation & Decision */}
          <Card className="lg:col-span-4 p-5 space-y-4">
            {selected && (
              <>
                <div className="border-b border-[var(--cf-border)] pb-3">
                  <div className="text-[11px] text-[var(--cf-text-muted)]">Classifier Recommendation</div>
                  <div className="text-base font-bold mt-0.5">
                    {selected.latest_routing?.predicted_department ?? 'Model Unavailable (Fallback)'}
                  </div>
                  <p className="text-xs text-[var(--cf-text-muted)] mt-1">
                    {selected.latest_routing?.reason ?? 'Manual verification required.'}
                  </p>
                </div>

                {/* Probability Distribution + Threshold Marker */}
                {selected.latest_routing && Object.keys(selected.latest_routing.class_scores).length > 0 ? (
                  <div className="space-y-2">
                    <div className="flex justify-between text-[11px] font-semibold text-[var(--cf-text-muted)]">
                      <span>TOP PREDICTIONS</span>
                      <span className="mono-num">
                        Threshold τ = {((selected.latest_routing.threshold_used ?? 0.55) * 100).toFixed(0)}%
                      </span>
                    </div>
                    {Object.entries(selected.latest_routing.class_scores)
                      .slice(0, 5)
                      .map(([dept, score]) => {
                        const pct = Math.round(score * 1000) / 10;
                        const thresholdPct = (selected.latest_routing?.threshold_used ?? 0.55) * 100;
                        return (
                          <div key={dept} className="space-y-1 text-xs">
                            <div className="flex justify-between">
                              <span className="font-medium">{dept}</span>
                              <span className="mono-num">{pct.toFixed(1)}%</span>
                            </div>
                            <div className="relative h-2 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden">
                              <div className="h-full bg-amber-500 rounded-full" style={{ width: `${Math.max(2, pct)}%` }} />
                              <div
                                className="absolute top-0 bottom-0 w-0.5 bg-slate-900 dark:bg-white"
                                style={{ left: `${thresholdPct}%` }}
                                title="Threshold τ"
                              />
                            </div>
                          </div>
                        );
                      })}
                  </div>
                ) : (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs flex items-start gap-2">
                    <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0" />
                    <span>Model prediction unavailable; original fallback log is preserved.</span>
                  </div>
                )}

                {/* Decision Form */}
                <div className="space-y-3 pt-2 border-t border-[var(--cf-border)] text-xs">
                  <div>
                    <label className="block font-medium mb-1">Assign Department</label>
                    <select
                      value={targetDept}
                      onChange={(e) => setTargetDept(e.target.value)}
                      className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-2 text-sm"
                    >
                      {(systemInfo?.departments ?? []).map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block font-medium mb-1">Override Category (when changing prediction)</label>
                    <select
                      value={overrideCategory}
                      onChange={(e) => setOverrideCategory(e.target.value)}
                      className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-2"
                    >
                      {OVERRIDE_CATEGORIES.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block font-medium mb-1">Reviewer Notes (Required on Override)</label>
                    <textarea
                      rows={2}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder="Explain department choice..."
                      className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] p-2.5"
                    />
                  </div>

                  <div className="flex flex-col gap-2">
                    {selected.latest_routing?.predicted_department === targetDept && (
                      <button
                        type="button"
                        disabled={submitting}
                        onClick={() => submitDecision('CONFIRM')}
                        className="w-full inline-flex items-center justify-center gap-1.5 py-2 rounded-lg bg-[var(--cf-teal)] text-white font-semibold cursor-pointer"
                      >
                        <CheckCircle2 className="w-4 h-4" />
                        Confirm Prediction ({targetDept})
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={submitting}
                      onClick={() => submitDecision('OVERRIDE')}
                      className="w-full py-2 rounded-lg bg-[var(--cf-navy)] text-white font-semibold cursor-pointer"
                    >
                      Save Assignment & Preserve Original Score ({targetDept})
                    </button>
                  </div>
                </div>
              </>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};
