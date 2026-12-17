import React, { useEffect, useState } from 'react';
import { Split, Upload } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../api';
import {
  PriorityBadge,
  RouteBadge,
  SLABadge,
  SideDrawer,
  StatusBadge,
  formatDateTime,
} from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { ComplaintDetail } from '../../types';

interface CaseDetailDrawerProps {
  complaint: ComplaintDetail | null;
  onClose: () => void;
  onUpdated: (updated: ComplaintDetail) => void;
}

export const CaseDetailDrawer: React.FC<CaseDetailDrawerProps> = ({
  complaint,
  onClose,
  onUpdated,
}) => {
  const { systemInfo } = useAuth();
  const [tab, setTab] = useState<'overview' | 'ai' | 'notes' | 'resolve' | 'audit'>('overview');
  const [notes, setNotes] = useState<
    { id: number; author_name: string; author_role: string; visibility: string; content: string; created_at: string }[]
  >([]);
  const [officers, setOfficers] = useState<
    { id: number; full_name: string; department: string | null }[]
  >([]);
  const [noteText, setNoteText] = useState('');
  const [noteVis, setNoteVis] = useState<'INTERNAL' | 'CITIZEN_VISIBLE'>('INTERNAL');

  const [newStatus, setNewStatus] = useState('In Progress');
  const [reassignDept, setReassignDept] = useState('');
  const [statusNote, setStatusNote] = useState('');
  const [priorityVal, setPriorityVal] = useState('Medium');
  const [priorityReason, setPriorityReason] = useState('');

  const [actionTaken, setActionTaken] = useState('');
  const [resSummary, setResSummary] = useState('');
  const [beforeFile, setBeforeFile] = useState<File | null>(null);
  const [afterFile, setAfterFile] = useState<File | null>(null);

  useEffect(() => {
    if (!complaint) return;
    setTab('overview');
    setNewStatus(complaint.status === 'Routed' ? 'In Progress' : complaint.status);
    setPriorityVal(complaint.priority);
    setReassignDept('');
    api.getNotes(complaint.complaint_id).then(setNotes).catch(() => setNotes([]));
    api.listOfficers().then(setOfficers).catch(() => setOfficers([]));
  }, [complaint?.complaint_id]);

  if (!complaint) return null;

  const handleStatusSave = async () => {
    try {
      const updated = await api.updateComplaintStatus(complaint.complaint_id, {
        new_status: newStatus,
        note: statusNote,
        reassign_department: reassignDept || null,
      });
      toast.success('Case updated.');
      setStatusNote('');
      onUpdated(updated);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Update failed.');
    }
  };

  const handleAddNote = async () => {
    if (!noteText.trim()) return;
    try {
      await api.addNote(complaint.complaint_id, noteText.trim(), noteVis);
      setNoteText('');
      const fresh = await api.getNotes(complaint.complaint_id);
      setNotes(fresh);
      toast.success('Note added.');
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not add note.');
    }
  };

  const handleResolveEvidence = async () => {
    try {
      let beforeId: number | null = null;
      let afterId: number | null = null;
      if (beforeFile) {
        const up = await api.uploadAttachment(complaint.complaint_id, beforeFile, 'before_photo', 'Before work');
        beforeId = up.id;
      }
      if (afterFile) {
        const up = await api.uploadAttachment(complaint.complaint_id, afterFile, 'after_photo', 'After resolution');
        afterId = up.id;
      }
      const updated = await api.resolveWithEvidence(complaint.complaint_id, {
        action_taken: actionTaken,
        resolution_summary: resSummary,
        before_attachment_id: beforeId,
        after_attachment_id: afterId,
      });
      toast.success('Resolution evidence recorded and case marked Resolved.');
      onUpdated(updated);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Resolution upload failed.');
    }
  };

  return (
    <SideDrawer
      open={Boolean(complaint)}
      onClose={onClose}
      title={`${complaint.complaint_id} — ${complaint.assigned_department ?? 'Manual Review'}`}
      subtitle={`Submitted ${formatDateTime(complaint.created_at)} · ${complaint.area_or_ward ?? 'Mumbai'} · ${complaint.detected_language.toUpperCase()}`}
    >
      <div className="space-y-5">
        {/* Sub-tabs */}
        <div className="flex flex-wrap gap-1 border-b border-[var(--cf-border)] pb-2 text-xs">
          {[
            { k: 'overview', label: 'Overview & Actions' },
            { k: 'ai', label: 'AI Analysis' },
            { k: 'notes', label: `Notes (${notes.length})` },
            { k: 'resolve', label: 'Resolve & Evidence' },
            { k: 'audit', label: 'Audit & Timeline' },
          ].map((t) => (
            <button
              key={t.k}
              type="button"
              onClick={() => setTab(t.k as typeof tab)}
              className={`px-3 py-1.5 rounded-lg font-medium cursor-pointer ${
                tab === t.k ? 'bg-[var(--cf-blue)] text-white' : 'hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {tab === 'overview' && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={complaint.status} />
              <RouteBadge routeStatus={complaint.route_status} />
              <PriorityBadge priority={complaint.priority} />
              {complaint.sla_summary && <SLABadge badge={complaint.sla_summary.sla_badge} />}
            </div>

            <div className="rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface-subtle)] p-4">
              <div className="text-xs font-semibold text-[var(--cf-text-muted)] mb-1">SANITIZED COMPLAINT TEXT</div>
              <p>{complaint.complaint_text}</p>
            </div>

            {complaint.attachments.length > 0 && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {complaint.attachments.map((att) => (
                  <a key={att.id} href={att.url} target="_blank" rel="noreferrer" className="block rounded-lg border border-[var(--cf-border)] overflow-hidden">
                    <img src={att.url} alt={att.file_name} className="w-full h-24 object-cover" />
                  </a>
                ))}
              </div>
            )}

            {/* Status & Reassignment Controls */}
            <div className="rounded-xl border border-[var(--cf-border)] p-4 space-y-3">
              <h3 className="text-xs font-semibold uppercase text-[var(--cf-text-muted)]">Update Status / Reassign</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <select
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value)}
                  className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-2"
                >
                  {['Received', 'Routed', 'In Progress', 'Resolved'].map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
                <select
                  value={reassignDept}
                  onChange={(e) => setReassignDept(e.target.value)}
                  className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-3 py-2"
                >
                  <option value="">Keep ({complaint.assigned_department ?? 'Unassigned'})</option>
                  {(systemInfo?.departments ?? []).map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
              <input
                type="text"
                value={statusNote}
                onChange={(e) => setStatusNote(e.target.value)}
                placeholder="Action or reassignment note..."
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-2 text-xs"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={handleStatusSave}
                  className="px-4 py-2 rounded-lg bg-[var(--cf-blue)] text-white text-xs font-semibold cursor-pointer"
                >
                  Save Status Update
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      const res = await api.splitMultiIssue(complaint.complaint_id);
                      toast.success(`Created child cases: ${res.child_complaint_ids.join(', ')}`);
                    } catch (err) {
                      toast.error(err instanceof Error ? err.message : 'Single-issue complaint.');
                    }
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[var(--cf-border)] text-xs font-medium cursor-pointer"
                >
                  <Split className="w-3.5 h-3.5" /> Detect & Split Multi-Issue
                </button>
              </div>
            </div>

            {/* Officer Assignment & Priority Override */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl border border-[var(--cf-border)] p-3 space-y-2">
                <div className="font-semibold text-[var(--cf-text-muted)]">Assign Field Officer</div>
                <select
                  defaultValue=""
                  onChange={async (e) => {
                    if (!e.target.value) return;
                    const updated = await api.assignOfficer(complaint.complaint_id, Number(e.target.value));
                    toast.success('Officer assigned.');
                    onUpdated(updated);
                  }}
                  className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5"
                >
                  <option value="">Current: {complaint.assigned_officer ?? 'Unassigned'}</option>
                  {officers.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.full_name} ({o.department ?? 'All'})
                    </option>
                  ))}
                </select>
              </div>

              <div className="rounded-xl border border-[var(--cf-border)] p-3 space-y-2">
                <div className="font-semibold text-[var(--cf-text-muted)]">Override Priority</div>
                <div className="flex gap-1.5">
                  <select
                    value={priorityVal}
                    onChange={(e) => setPriorityVal(e.target.value)}
                    className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2 py-1"
                  >
                    {['Critical', 'High', 'Medium', 'Low'].map((p) => (
                      <option key={p} value={p}>{p}</option>
                    ))}
                  </select>
                  <input
                    type="text"
                    value={priorityReason}
                    onChange={(e) => setPriorityReason(e.target.value)}
                    placeholder="Reason"
                    className="flex-1 rounded-lg border border-[var(--cf-border)] px-2 py-1 bg-transparent"
                  />
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        const updated = await api.overridePriority(complaint.complaint_id, priorityVal, priorityReason);
                        toast.success('Priority updated.');
                        setPriorityReason('');
                        onUpdated(updated);
                      } catch (err) {
                        toast.error(err instanceof Error ? err.message : 'Reason required.');
                      }
                    }}
                    className="px-2.5 py-1 rounded-lg bg-[var(--cf-navy)] text-white cursor-pointer"
                  >
                    Set
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === 'ai' && (
          <div className="space-y-4 text-xs">
            <div className="rounded-xl border border-[var(--cf-border)] p-4 space-y-2">
              <div className="font-semibold text-sm">Why this department?</div>
              {complaint.latest_routing ? (
                <>
                  <div>
                    Model: <strong>{complaint.latest_routing.model_version}</strong> · Confidence:{' '}
                    <strong className="mono-num">
                      {complaint.latest_routing.confidence_score != null
                        ? `${(complaint.latest_routing.confidence_score * 100).toFixed(1)}%`
                        : 'Unavailable'}
                    </strong>{' '}
                    (Threshold τ = {((complaint.latest_routing.threshold_used ?? 0.55) * 100).toFixed(0)}%)
                  </div>
                  <p className="text-[var(--cf-text-muted)]">{complaint.latest_routing.reason}</p>
                  {complaint.latest_routing.top_terms.length > 0 && (
                    <div className="pt-2">
                      <div className="font-semibold mb-1">Influential TF-IDF Features (not causal SHAP):</div>
                      <div className="flex flex-wrap gap-1.5">
                        {complaint.latest_routing.top_terms.map((t) => (
                          <span key={t.term} className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 mono-num">
                            {t.term} ({t.impact >= 0 ? '+' : ''}{t.impact.toFixed(2)})
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p>No ML routing trace recorded.</p>
              )}
            </div>
            {complaint.priority_reason && (
              <div className="rounded-xl border border-[var(--cf-border)] p-4">
                <div className="font-semibold mb-1">Severity Assessment Reason</div>
                <p className="text-[var(--cf-text-muted)]">{complaint.priority_reason}</p>
              </div>
            )}
          </div>
        )}

        {tab === 'notes' && (
          <div className="space-y-4 text-xs">
            <div className="space-y-2">
              <div className="flex gap-2">
                <select
                  value={noteVis}
                  onChange={(e) => setNoteVis(e.target.value as 'INTERNAL' | 'CITIZEN_VISIBLE')}
                  className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5"
                >
                  <option value="INTERNAL">Internal Staff Note</option>
                  <option value="CITIZEN_VISIBLE">Citizen-Visible Update</option>
                </select>
                <input
                  type="text"
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder="Write note..."
                  className="flex-1 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-3 py-1.5"
                />
                <button
                  type="button"
                  onClick={handleAddNote}
                  className="px-3.5 py-1.5 rounded-lg bg-[var(--cf-blue)] text-white font-semibold cursor-pointer"
                >
                  Add
                </button>
              </div>
            </div>

            <div className="space-y-2">
              {notes.map((n) => (
                <div key={n.id} className="rounded-lg border border-[var(--cf-border)] p-3">
                  <div className="flex justify-between">
                    <span className="font-semibold">{n.author_name}</span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                        n.visibility === 'CITIZEN_VISIBLE'
                          ? 'bg-teal-100 text-teal-800'
                          : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {n.visibility}
                    </span>
                  </div>
                  <p className="mt-1">{n.content}</p>
                  <div className="text-[10px] text-[var(--cf-text-muted)] mt-1 mono-num">{formatDateTime(n.created_at)}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === 'resolve' && (
          <div className="space-y-3 text-xs">
            <div>
              <label className="block font-medium mb-1">Action Taken</label>
              <textarea
                rows={2}
                value={actionTaken}
                onChange={(e) => setActionTaken(e.target.value)}
                placeholder="Describe repair or field action completed..."
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] p-2.5"
              />
            </div>
            <div>
              <label className="block font-medium mb-1">Resolution Summary</label>
              <textarea
                rows={2}
                value={resSummary}
                onChange={(e) => setResSummary(e.target.value)}
                placeholder="Citizen-facing summary of verified resolution..."
                className="w-full rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] p-2.5"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="rounded-lg border border-dashed border-[var(--cf-border)] p-3 cursor-pointer text-center">
                <Upload className="w-4 h-4 mx-auto mb-1" />
                <span>{beforeFile ? beforeFile.name : 'Before Photo (Optional)'}</span>
                <input type="file" accept="image/*" className="hidden" onChange={(e) => setBeforeFile(e.target.files?.[0] || null)} />
              </label>
              <label className="rounded-lg border border-dashed border-[var(--cf-border)] p-3 cursor-pointer text-center">
                <Upload className="w-4 h-4 mx-auto mb-1" />
                <span>{afterFile ? afterFile.name : 'After Photo (Optional)'}</span>
                <input type="file" accept="image/*" className="hidden" onChange={(e) => setAfterFile(e.target.files?.[0] || null)} />
              </label>
            </div>
            <button
              type="button"
              onClick={handleResolveEvidence}
              className="px-4 py-2 rounded-lg bg-emerald-600 text-white font-semibold cursor-pointer"
            >
              Submit Resolution Evidence & Mark Resolved
            </button>
          </div>
        )}

        {tab === 'audit' && (
          <div className="space-y-4 text-xs">
            <div>
              <h4 className="font-semibold text-[var(--cf-text-muted)] uppercase mb-2">Routing Decisions</h4>
              <div className="space-y-2">
                {complaint.routing_decisions.map((d) => (
                  <div key={d.id} className="rounded-lg border border-[var(--cf-border)] p-2.5">
                    <div className="flex justify-between font-semibold">
                      <span>{d.decision} → {d.assigned_department ?? d.predicted_department ?? 'Manual Review'}</span>
                      <span className="mono-num text-[var(--cf-text-muted)]">{formatDateTime(d.created_at)}</span>
                    </div>
                    <div className="text-[var(--cf-text-muted)]">{d.actor_role} ({d.actor_name}) · {d.reason}</div>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <h4 className="font-semibold text-[var(--cf-text-muted)] uppercase mb-2">Status History</h4>
              <div className="space-y-1.5">
                {complaint.status_history.map((h) => (
                  <div key={h.id} className="flex justify-between border-b border-[var(--cf-border)] pb-1">
                    <div>
                      <strong>{h.old_status ? `${h.old_status} → ${h.new_status}` : h.new_status}</strong>
                      <div className="text-[var(--cf-text-muted)]">{h.note}</div>
                    </div>
                    <span className="mono-num text-[var(--cf-text-muted)]">{formatDateTime(h.created_at)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </SideDrawer>
  );
};
