import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertOctagon,
  Clock,
  Play,
  Power,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Users,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../api';
import { Card, EmptyState, formatDateTime } from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { AuditLogItem, EscalationItem, SLAConfigItem } from '../../types';

export const EscalationsPage: React.FC = () => {
  const [items, setItems] = useState<EscalationItem[]>([]);

  const load = () => api.listEscalations().then(setItems).catch(() => setItems([]));
  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
        <AlertOctagon className="w-5 h-5 text-red-600" /> SLA Escalations ({items.length})
      </h1>
      {items.length === 0 ? (
        <EmptyState title="No active escalations" description="All open complaints are currently within configured SLA deadlines." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {items.map((esc) => (
            <Card key={esc.id} className="p-4 text-xs space-y-2 border-red-200 dark:border-red-900">
              <div className="flex items-center justify-between">
                <span className="font-bold mono-num">{esc.complaint_id} · {esc.department_name}</span>
                <span className={`px-2 py-0.5 rounded font-semibold ${esc.status === 'OPEN' ? 'bg-red-100 text-red-800' : 'bg-slate-200 text-slate-700'}`}>
                  {esc.status}
                </span>
              </div>
              <div className="font-semibold text-amber-700 dark:text-amber-300">{esc.escalation_level}</div>
              <div className="text-[var(--cf-text-muted)]">
                Rule v{esc.sla_config_version} · Deadline: {formatDateTime(esc.sla_deadline)} · Detected: {formatDateTime(esc.detected_at)}
              </div>
              <p>{esc.note}</p>
              {esc.status === 'OPEN' && (
                <button
                  type="button"
                  onClick={async () => {
                    await api.acknowledgeEscalation(esc.id);
                    toast.success('Escalation acknowledged.');
                    load();
                  }}
                  className="px-3 py-1 rounded bg-[var(--cf-navy)] text-white font-medium cursor-pointer"
                >
                  Acknowledge
                </button>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export const DuplicatesPage: React.FC = () => {
  const [items, setItems] = useState<Awaited<ReturnType<typeof api.listDuplicates>>>([]);
  const load = () => api.listDuplicates().then(setItems).catch(() => setItems([]));
  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold tracking-tight">Duplicate & Related Cases</h1>
      {items.length === 0 ? (
        <EmptyState
          title="No flagged duplicate pairs yet"
          description="Duplicate candidates and split multi-issue child links appear here when detected or linked."
        />
      ) : (
        <div className="space-y-3">
          {items.map((rel) => (
            <Card key={rel.id} className="p-4 text-xs space-y-2">
              <div className="flex justify-between font-semibold">
                <span>{rel.relationship_type} ({rel.status})</span>
                <span className="mono-num">
                  {rel.similarity_score != null ? `Score ${(rel.similarity_score * 100).toFixed(0)}%` : ''}
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="rounded border border-[var(--cf-border)] p-2.5">
                  <strong>{rel.source.complaint_id}</strong> ({rel.source.status})
                  <p className="text-[var(--cf-text-muted)] mt-0.5">{rel.source.text}</p>
                </div>
                <div className="rounded border border-[var(--cf-border)] p-2.5">
                  <strong>{rel.target.complaint_id}</strong> ({rel.target.status})
                  <p className="text-[var(--cf-text-muted)] mt-0.5">{rel.target.text}</p>
                </div>
              </div>
              <div className="flex gap-2">
                {['CONFIRMED_DUPLICATE', 'REJECTED_DUPLICATE', 'RELATED'].map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={async () => {
                      await api.decideDuplicate(rel.id, d);
                      toast.success(`Marked ${d}`);
                      load();
                    }}
                    className="px-2.5 py-1 rounded border border-[var(--cf-border)] hover:border-[var(--cf-blue)] cursor-pointer"
                  >
                    {d.replace('_', ' ')}
                  </button>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export const ModelFeedbackPage: React.FC = () => {
  const [feedbacks, setFeedbacks] = useState<Awaited<ReturnType<typeof api.listTrainingFeedback>>>([]);
  const [versions, setVersions] = useState<Awaited<ReturnType<typeof api.listModelVersions>>>([]);
  const [training, setTraining] = useState(false);

  const load = () => {
    api.listTrainingFeedback().then(setFeedbacks).catch(() => {});
    api.listModelVersions().then(setVersions).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-[var(--cf-teal)]" /> Human-in-the-Loop Model Feedback
          </h1>
          <p className="text-xs text-[var(--cf-text-muted)]">
            Approve verified human overrides before training candidate models. Unverified citizen inputs are never auto-trained.
          </p>
        </div>
        <button
          type="button"
          disabled={training}
          onClick={async () => {
            setTraining(true);
            try {
              const res = await api.trainCandidateModel();
              toast.success(`Trained ${res.version_tag} (Acc ${(res.accuracy * 100).toFixed(1)}%)`);
              load();
            } catch (err) {
              toast.error(err instanceof Error ? err.message : 'Training failed.');
            } finally {
              setTraining(false);
            }
          }}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[var(--cf-blue)] text-white text-xs font-semibold cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${training ? 'animate-spin' : ''}`} />
          Train Candidate Model
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-7 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Override Feedback Queue ({feedbacks.length})</h2>
          <div className="space-y-2.5 max-h-[500px] overflow-y-auto text-xs">
            {feedbacks.map((fb) => (
              <div key={fb.id} className="rounded-lg border border-[var(--cf-border)] p-3 space-y-1.5">
                <div className="flex justify-between">
                  <span>
                    Pred: <strong>{fb.original_prediction ?? 'None'}</strong> → Corrected:{' '}
                    <strong className="text-[var(--cf-teal)]">{fb.corrected_label}</strong>
                  </span>
                  <span className="font-semibold">{fb.review_status}</span>
                </div>
                <p className="text-[var(--cf-text-muted)]">{fb.complaint_text}</p>
                {fb.review_status === 'PENDING' && (
                  <div className="flex gap-2 pt-1">
                    <button
                      type="button"
                      onClick={async () => {
                        await api.moderateTrainingFeedback(fb.id, 'APPROVED');
                        load();
                      }}
                      className="px-2.5 py-1 rounded bg-emerald-600 text-white cursor-pointer"
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await api.moderateTrainingFeedback(fb.id, 'REJECTED');
                        load();
                      }}
                      className="px-2.5 py-1 rounded bg-red-600 text-white cursor-pointer"
                    >
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>

        <Card className="lg:col-span-5 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Model Version Deployment & Rollback</h2>
          <div className="space-y-2.5 text-xs">
            {versions.map((v) => (
              <div key={v.version_tag} className="rounded-lg border border-[var(--cf-border)] p-3 space-y-1.5">
                <div className="flex justify-between font-bold mono-num">
                  <span>{v.version_tag}</span>
                  {v.is_deployed && <span className="text-emerald-600">ACTIVE</span>}
                </div>
                <div className="text-[var(--cf-text-muted)]">
                  Acc {(v.accuracy * 100).toFixed(2)}% · Macro-F1 {(v.macro_f1 * 100).toFixed(2)}%
                </div>
                {!v.is_deployed && (
                  <button
                    type="button"
                    onClick={async () => {
                      await api.deployModelVersion(v.version_tag);
                      toast.success(`Deployed ${v.version_tag}`);
                      load();
                    }}
                    className="px-3 py-1 rounded bg-[var(--cf-navy)] text-white cursor-pointer"
                  >
                    Deploy / Rollback Here
                  </button>
                )}
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};

export const UsersAdminPage: React.FC = () => {
  const [users, setUsers] = useState<Awaited<ReturnType<typeof api.listUsers>>>([]);
  const load = () => api.listUsers().then(setUsers).catch(() => {});
  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
        <Users className="w-5 h-5 text-[var(--cf-blue)]" /> Users & Roles
      </h1>
      <Card className="p-5 overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead>
            <tr className="border-b border-[var(--cf-border)] text-[var(--cf-text-muted)]">
              <th className="py-2">Name</th>
              <th className="py-2">Email</th>
              <th className="py-2">Role</th>
              <th className="py-2">Department</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--cf-border)]">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="py-2 font-medium">{u.full_name}</td>
                <td className="py-2 mono-num">{u.email}</td>
                <td className="py-2">
                  <select
                    value={u.role}
                    onChange={async (e) => {
                      await api.updateUser(u.id, { role: e.target.value });
                      toast.success('Role updated.');
                      load();
                    }}
                    className="rounded border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2 py-1"
                  >
                    {['citizen', 'operator', 'department_officer', 'department_manager', 'admin'].map((r) => (
                      <option key={r} value={r}>{r}</option>
                    ))}
                  </select>
                </td>
                <td className="py-2">{u.department ?? '—'}</td>
                <td className="py-2">
                  <button
                    type="button"
                    onClick={async () => {
                      await api.updateUser(u.id, { is_active: !u.is_active });
                      load();
                    }}
                    className={`px-2 py-0.5 rounded font-semibold cursor-pointer ${
                      u.is_active ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'
                    }`}
                  >
                    {u.is_active ? 'Active' : 'Disabled'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
};

export const AuditLogsPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  useEffect(() => {
    api.getAuditLogs(100).then(setLogs).catch(() => {});
  }, []);

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
        <Activity className="w-5 h-5 text-[var(--cf-blue)]" /> System Audit Trail
      </h1>
      <Card className="p-4 overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead>
            <tr className="border-b border-[var(--cf-border)] text-[var(--cf-text-muted)]">
              <th className="py-2">Event</th>
              <th className="py-2">Actor</th>
              <th className="py-2">Target</th>
              <th className="py-2">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--cf-border)]">
            {logs.map((l) => (
              <tr key={l.id}>
                <td className="py-2 font-semibold">{l.event_type}</td>
                <td className="py-2">{l.actor_role} ({l.actor_name})</td>
                <td className="py-2 mono-num">{l.target_id ?? '—'}</td>
                <td className="py-2 mono-num text-[var(--cf-text-muted)]">{formatDateTime(l.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
};

const DEMO_SCENARIOS = [
  { key: 'high_confidence', label: '1. High-Confidence Auto Route' },
  { key: 'low_confidence', label: '2. Low-Confidence Human Review' },
  { key: 'human_override', label: '3. Human Override & Audit Trail' },
  { key: 'pii_redaction', label: '4. Automatic PII Redaction' },
  { key: 'multilingual', label: '5. Multilingual (Hinglish) Complaint' },
  { key: 'critical_safety', label: '6. Critical Safety Priority' },
  { key: 'multi_department', label: '7. Multi-Department Complaint' },
  { key: 'model_outage', label: '8. Model Outage Fallback' },
  { key: 'sla_breach', label: '9. SLA Breach & Auto Escalation' },
  { key: 'resolution', label: '10. End-to-End Resolution Lifecycle' },
];

export const SettingsDemoPage: React.FC = () => {
  const { systemInfo, refreshSystemInfo, demoMode } = useAuth();
  const [slas, setSlas] = useState<SLAConfigItem[]>([]);
  const [offsetHours, setOffsetHours] = useState(48);
  const [scenarioOutput, setScenarioOutput] = useState<string | null>(null);

  const loadSlas = () => api.getSLAConfigs().then(setSlas).catch(() => {});
  useEffect(() => {
    loadSlas();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight">SLA Configuration & Demonstration Controls</h1>
        <p className="text-xs text-[var(--cf-text-muted)]">
          Versioned department SLA rules and isolated university evaluation scenarios.
        </p>
      </div>

      {/* SLA Table */}
      <Card className="p-5 overflow-x-auto space-y-3">
        <h2 className="text-sm font-semibold">Department SLA Rules (Versioned, Priority-Scaled)</h2>
        <table className="w-full text-xs text-left">
          <thead>
            <tr className="border-b border-[var(--cf-border)] text-[var(--cf-text-muted)]">
              <th className="py-2">Department</th>
              <th className="py-2">Triage (h)</th>
              <th className="py-2">Ack (h)</th>
              <th className="py-2">Resolution (h)</th>
              <th className="py-2">Version</th>
              <th className="py-2 text-right">Quick Adjust</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--cf-border)]">
            {slas.map((s) => (
              <tr key={s.department_id}>
                <td className="py-2 font-medium">{s.department_name}</td>
                <td className="py-2 mono-num">{s.triage_hours}h</td>
                <td className="py-2 mono-num">{s.acknowledgment_hours}h</td>
                <td className="py-2 mono-num">{s.resolution_hours}h</td>
                <td className="py-2 mono-num">v{s.version}</td>
                <td className="py-2 text-right">
                  <button
                    type="button"
                    onClick={async () => {
                      await api.updateSLAConfig({
                        department_name: s.department_name,
                        acknowledgment_hours: s.acknowledgment_hours,
                        resolution_hours: Math.max(12, s.resolution_hours - 12),
                        triage_hours: s.triage_hours,
                        working_hours_only: s.working_hours_only,
                      });
                      toast.success(`Updated SLA version for ${s.department_name}`);
                      loadSlas();
                    }}
                    className="text-[var(--cf-blue)] hover:underline cursor-pointer"
                  >
                    -12h (New Ver)
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {/* Isolated Presentation Mode */}
      {demoMode && (
        <Card className="p-5 space-y-4 border-amber-200 dark:border-amber-900">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold">University Presentation Mode (Isolated Demo Controls)</h2>
              <p className="text-xs text-[var(--cf-text-muted)]">
                Disabled automatically when <code className="px-1 rounded bg-slate-100 dark:bg-slate-800">CIVICFLOW_DEMO_MODE=false</code>.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={async () => {
                  const res = await api.seedOperationalDemo();
                  toast.success(`Seeded ${res.seeded_complaints} operational demo records.`);
                }}
                className="px-3 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs font-medium cursor-pointer"
              >
                Seed 320 Demo Cases
              </button>
              <button
                type="button"
                onClick={async () => {
                  const res = await api.resetDemoData();
                  toast.info(`Reset ${res.deleted_demo_complaints} demo records (real data preserved).`);
                }}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-red-200 text-red-700 text-xs font-medium cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" /> Reset Demo Data
              </button>
            </div>
          </div>

          {/* Virtual Clock & Outage Controls */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
            <div className="rounded-lg border border-[var(--cf-border)] p-3.5 space-y-2 text-xs">
              <div className="font-semibold flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-[var(--cf-blue)]" /> Virtual Clock SLA Overdue Check
              </div>
              <div className="flex gap-2">
                <select
                  value={offsetHours}
                  onChange={(e) => setOffsetHours(Number(e.target.value))}
                  className="rounded border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5"
                >
                  <option value={0}>Real-time (+0h)</option>
                  <option value={24}>+24 Hours</option>
                  <option value={48}>+48 Hours</option>
                  <option value={96}>+96 Hours</option>
                </select>
                <button
                  type="button"
                  onClick={async () => {
                    const res = await api.runSLACheck(offsetHours);
                    toast.success(`Evaluated ${res.evaluated_open_cases} open cases → ${res.new_escalations_created} new escalations.`);
                  }}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-[var(--cf-navy)] text-white font-medium cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5" /> Run Check
                </button>
              </div>
            </div>

            <div className="rounded-lg border border-[var(--cf-border)] p-3.5 space-y-2 text-xs">
              <div className="font-semibold flex items-center gap-1.5">
                <Power className="w-4 h-4 text-red-600" /> Classifier Outage Simulator
              </div>
              <button
                type="button"
                onClick={async () => {
                  const next = !(systemInfo?.model_simulated_unavailable ?? false);
                  await api.toggleModelOutage(next);
                  await refreshSystemInfo();
                  toast.info(next ? 'Model simulated offline (Fallback active)' : 'Model restored online');
                }}
                className={`px-3.5 py-1.5 rounded font-semibold text-white cursor-pointer ${
                  systemInfo?.model_simulated_unavailable ? 'bg-emerald-600' : 'bg-red-600'
                }`}
              >
                {systemInfo?.model_simulated_unavailable ? 'Restore Classifier Service' : 'Simulate Model Outage'}
              </button>
            </div>
          </div>

          {/* One-Click Scenarios */}
          <div className="space-y-2 pt-2">
            <div className="text-xs font-semibold">One-Click End-to-End Scenarios (Executes Real Services)</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
              {DEMO_SCENARIOS.map((sc) => (
                <button
                  key={sc.key}
                  type="button"
                  onClick={async () => {
                    const res = await api.runDemoScenario(sc.key);
                    setScenarioOutput(res.summary);
                    toast.success(res.summary);
                  }}
                  className="text-left rounded-lg border border-[var(--cf-border)] p-2.5 text-xs hover:border-[var(--cf-blue)] cursor-pointer"
                >
                  {sc.label}
                </button>
              ))}
            </div>
            {scenarioOutput && (
              <div className="rounded-lg bg-teal-50 dark:bg-teal-950/30 border border-teal-200 dark:border-teal-800 p-3 text-xs font-medium text-teal-800 dark:text-teal-200">
                Last Scenario Result: {scenarioOutput}
              </div>
            )}
          </div>
        </Card>
      )}
    </div>
  );
};
