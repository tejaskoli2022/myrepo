import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { CheckCircle2, Clock, Download, MessageSquarePlus, RefreshCw, Search, Star } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../api';
import {
  BeforeAfterSlider,
  Card,
  PriorityBadge,
  SLABadge,
  StatusBadge,
  formatDateTime,
} from '../../components/ui/Primitives';
import type { CitizenTracking } from '../../types';

const LIFECYCLE_STAGES = [
  'Complaint submitted',
  'AI classification completed',
  'Department assigned',
  'Work started',
  'Resolution submitted',
];

export const TrackComplaintPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [refId, setRefId] = useState(searchParams.get('id') || 'GRV-2026-0001');
  const [token, setToken] = useState(searchParams.get('token') || '');
  const [data, setData] = useState<CitizenTracking | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [rating, setRating] = useState<number>(5);
  const [comment, setComment] = useState('');
  const [reopenMode, setReopenMode] = useState(false);
  const [reopenReason, setReopenReason] = useState('');
  const [extraInfo, setExtraInfo] = useState('');

  const fetchTrack = async (idToFetch = refId, tok = token) => {
    if (!idToFetch.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.trackComplaint(idToFetch.trim().toUpperCase(), tok || undefined);
      setData(res);
    } catch (err) {
      setData(null);
      setError(err instanceof Error ? err.message : 'Complaint not found.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const paramId = searchParams.get('id');
    const paramToken = searchParams.get('token') || '';
    if (paramId) {
      setRefId(paramId);
      setToken(paramToken);
      fetchTrack(paramId, paramToken);
    } else {
      fetchTrack('GRV-2026-0001', '');
    }
  }, [searchParams]);

  const handleFeedback = async (reopen: boolean) => {
    if (!data) return;
    try {
      await api.submitFeedback(data.complaint_id, {
        rating: reopen ? undefined : rating,
        comment: comment || undefined,
        confirmed_resolved: !reopen,
        reopen_requested: reopen,
        reopen_reason: reopen ? reopenReason : undefined,
      });
      toast.success(reopen ? 'Reopening requested.' : 'Thank you for your feedback!');
      setReopenMode(false);
      setReopenReason('');
      setComment('');
      fetchTrack(data.complaint_id, token);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not submit feedback.');
    }
  };

  const completedCount = data
    ? data.status === 'Resolved'
      ? 5
      : data.status === 'In Progress'
        ? 4
        : data.status === 'Routed'
          ? 3
          : 2
    : 0;

  const beforeAtt = data?.attachments.find((a) => a.attachment_kind === 'before_photo');
  const afterAtt = data?.attachments.find((a) => a.attachment_kind === 'after_photo');

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Track Complaint Status</h1>
          <p className="text-sm text-[var(--cf-text-muted)]">
            Live timeline, SLA progress, resolution evidence, and feedback in your local timezone.
          </p>
        </div>
      </div>

      <Card className="p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            fetchTrack();
          }}
          className="flex flex-wrap gap-2"
        >
          <div className="flex-1 min-w-[200px] flex items-center gap-2 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2">
            <Search className="w-4 h-4 text-[var(--cf-text-muted)]" />
            <input
              type="text"
              value={refId}
              onChange={(e) => setRefId(e.target.value)}
              placeholder="Reference ID (e.g. GRV-2026-0001)"
              className="w-full bg-transparent text-sm mono-num focus:outline-none"
            />
          </div>
          <input
            type="text"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Optional Tracking Token"
            className="w-48 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2 text-xs mono-num"
          />
          <button
            type="submit"
            disabled={loading}
            className="px-5 py-2 rounded-lg bg-[var(--cf-blue)] text-white text-sm font-semibold cursor-pointer"
          >
            {loading ? 'Searching...' : 'Track'}
          </button>
        </form>
      </Card>

      {error && (
        <Card className="p-5 border-red-200 text-sm text-red-700 dark:text-red-300">{error}</Card>
      )}

      {data && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Main Column */}
          <div className="lg:col-span-7 space-y-5">
            <Card className="p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <h2 className="text-xl font-bold mono-num">{data.complaint_id}</h2>
                  <StatusBadge status={data.status} />
                  <PriorityBadge priority={data.priority} />
                </div>
                <a
                  href={`/api/complaints/${encodeURIComponent(data.complaint_id)}/receipt.pdf`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  <Download className="w-3.5 h-3.5" />
                  History PDF
                </a>
              </div>

              <p className="text-sm leading-relaxed">{data.complaint_text}</p>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs pt-1">
                <div className="rounded-lg border border-[var(--cf-border)] p-2.5">
                  <div className="text-[var(--cf-text-muted)]">Department</div>
                  <div className="font-semibold mt-0.5">{data.assigned_department ?? 'Under Officer Review'}</div>
                </div>
                <div className="rounded-lg border border-[var(--cf-border)] p-2.5">
                  <div className="text-[var(--cf-text-muted)]">Submitted</div>
                  <div className="font-semibold mt-0.5 mono-num">{formatDateTime(data.created_at)}</div>
                </div>
                <div className="rounded-lg border border-[var(--cf-border)] p-2.5">
                  <div className="text-[var(--cf-text-muted)]">Service Deadline</div>
                  <div className="font-semibold mt-0.5 mono-num">
                    {data.sla_deadline ? formatDateTime(data.sla_deadline) : formatDateTime(data.triage_deadline)}
                  </div>
                </div>
              </div>

              {/* SLA Progress Bar */}
              {data.sla_summary && (
                <div className="rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface-subtle)] p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-[var(--cf-teal)]" />
                      Service Deadline Status
                    </span>
                    <SLABadge badge={data.sla_summary.sla_badge} />
                  </div>
                  <div className="w-full h-2.5 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        data.sla_summary.sla_badge === 'Escalated' || data.sla_summary.sla_badge === 'Overdue'
                          ? 'bg-red-600'
                          : data.sla_summary.sla_badge === 'Approaching deadline'
                            ? 'bg-amber-500'
                            : 'bg-teal-600'
                      }`}
                      style={{ width: `${Math.min(100, data.sla_summary.percent_elapsed)}%` }}
                    />
                  </div>
                  <div className="flex justify-between text-[11px] text-[var(--cf-text-muted)] mono-num">
                    <span>{data.sla_summary.percent_elapsed}% elapsed</span>
                    <span>
                      {data.sla_summary.remaining_hours === null
                        ? 'Review clock active'
                        : data.sla_summary.remaining_hours >= 0
                          ? `${data.sla_summary.remaining_hours}h remaining`
                          : `${Math.abs(data.sla_summary.remaining_hours)}h overdue`}
                    </span>
                  </div>
                </div>
              )}
            </Card>

            {/* Officer Public Updates & Evidence */}
            {(data.public_updates.length > 0 || data.resolution_evidences.length > 0 || (beforeAtt && afterAtt)) && (
              <Card className="p-6 space-y-4">
                <h3 className="text-sm font-semibold">Department Updates & Resolution Evidence</h3>
                {beforeAtt && afterAtt && (
                  <BeforeAfterSlider beforeUrl={beforeAtt.url} afterUrl={afterAtt.url} />
                )}
                {data.resolution_evidences.map((ev) => (
                  <div key={ev.id} className="rounded-lg border border-emerald-200 bg-emerald-50/50 dark:bg-emerald-950/20 p-3 text-xs space-y-1">
                    <div className="font-semibold text-emerald-800 dark:text-emerald-300">
                      Resolution Submitted by {ev.submitted_by_name} · {formatDateTime(ev.submitted_at)}
                    </div>
                    <div><strong>Action Taken:</strong> {ev.action_taken}</div>
                    <div><strong>Summary:</strong> {ev.resolution_summary}</div>
                  </div>
                ))}
                {data.public_updates.map((u) => (
                  <div key={u.id} className="rounded-lg border border-[var(--cf-border)] p-3 text-xs">
                    <div className="flex justify-between font-medium">
                      <span>{u.author_name}</span>
                      <span className="text-[var(--cf-text-muted)] mono-num">{formatDateTime(u.created_at)}</span>
                    </div>
                    <p className="mt-1 text-[var(--cf-text-muted)]">{u.content}</p>
                  </div>
                ))}
              </Card>
            )}

            {/* Citizen Feedback / Reopen */}
            {data.status === 'Resolved' && (
              <Card className="p-6 space-y-4">
                <h3 className="text-sm font-semibold">Verify Resolution & Feedback</h3>
                {!reopenMode ? (
                  <div className="space-y-3">
                    <div className="flex items-center gap-1.5">
                      {[1, 2, 3, 4, 5].map((star) => (
                        <button
                          key={star}
                          type="button"
                          onClick={() => setRating(star)}
                          aria-label={`Rate ${star} stars`}
                          className="p-1 cursor-pointer"
                        >
                          <Star
                            className={`w-5 h-5 ${
                              star <= rating ? 'fill-amber-400 text-amber-400' : 'text-slate-300'
                            }`}
                          />
                        </button>
                      ))}
                      <span className="text-xs text-[var(--cf-text-muted)] ml-2">{rating} / 5</span>
                    </div>
                    <input
                      type="text"
                      value={comment}
                      onChange={(e) => setComment(e.target.value)}
                      placeholder="Optional feedback on service quality..."
                      className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2 text-sm"
                    />
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => handleFeedback(false)}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold cursor-pointer"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Confirm Resolved & Rate
                      </button>
                      <button
                        type="button"
                        onClick={() => setReopenMode(true)}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-[var(--cf-border)] text-xs font-semibold cursor-pointer"
                      >
                        <RefreshCw className="w-3.5 h-3.5" /> Issue Persists? Request Reopen
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <textarea
                      rows={2}
                      value={reopenReason}
                      onChange={(e) => setReopenReason(e.target.value)}
                      placeholder="Explain why the issue needs reopening..."
                      className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] p-2.5 text-sm"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleFeedback(true)}
                        className="px-4 py-2 rounded-lg bg-red-600 text-white text-xs font-semibold cursor-pointer"
                      >
                        Submit Reopen Request
                      </button>
                      <button
                        type="button"
                        onClick={() => setReopenMode(false)}
                        className="px-3 py-2 rounded-lg border border-[var(--cf-border)] text-xs cursor-pointer"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}
              </Card>
            )}
          </div>

          {/* Right Vertical Timeline */}
          <div className="lg:col-span-5 space-y-5">
            <Card className="p-6 space-y-4">
              <h3 className="text-sm font-semibold">Live Case Timeline</h3>
              <ol className="relative border-l-2 border-[var(--cf-border)] ml-2.5 space-y-4">
                {data.status_timeline.map((ev, i) => (
                  <li key={i} className="ml-5">
                    <span className="absolute -left-[9px] w-4 h-4 rounded-full bg-[var(--cf-teal)] ring-4 ring-[var(--cf-surface)]" />
                    <div className="flex justify-between text-xs font-semibold">
                      <span>{ev.status}</span>
                      <span className="text-[var(--cf-text-muted)] mono-num">{formatDateTime(ev.timestamp)}</span>
                    </div>
                    <p className="text-xs text-[var(--cf-text-muted)] mt-0.5">{ev.summary}</p>
                  </li>
                ))}
                {LIFECYCLE_STAGES.slice(completedCount).map((future) => (
                  <li key={future} className="ml-5 opacity-55">
                    <span className="absolute -left-[9px] w-4 h-4 rounded-full bg-slate-200 dark:bg-slate-700 ring-4 ring-[var(--cf-surface)]" />
                    <div className="text-xs font-medium text-[var(--cf-text-muted)]">{future} (Pending)</div>
                  </li>
                ))}
              </ol>
            </Card>

            <Card className="p-5 space-y-3">
              <div className="text-xs font-semibold flex items-center gap-1.5">
                <MessageSquarePlus className="w-3.5 h-3.5 text-[var(--cf-blue)]" />
                Add Relevant Context
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={extraInfo}
                  onChange={(e) => setExtraInfo(e.target.value)}
                  placeholder="Optional landmark or status note..."
                  className="flex-1 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-1.5 text-xs"
                />
                <button
                  type="button"
                  onClick={async () => {
                    if (!extraInfo.trim()) return;
                    await api.submitFeedback(data.complaint_id, {
                      comment: `Citizen update: ${extraInfo.trim()}`,
                      confirmed_resolved: data.status === 'Resolved',
                      reopen_requested: false,
                    });
                    setExtraInfo('');
                    toast.success('Additional information recorded.');
                    fetchTrack(data.complaint_id, token);
                  }}
                  className="px-3 py-1.5 rounded-lg bg-[var(--cf-navy)] text-white text-xs font-medium cursor-pointer"
                >
                  Save
                </button>
              </div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
};
