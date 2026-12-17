import type {
  AdminDashboardData,
  AuditLogItem,
  AuthUser,
  CitizenTracking,
  CommunityIssue,
  ComplaintDetail,
  DuplicateMatch,
  EscalationItem,
  EvaluationReport,
  EvaluationReportV2,
  GeoData,
  NotificationFeed,
  PreviewIntelligence,
  PublicStats,
  SLAConfigItem,
  SystemInfo,
  TestMatrixReport,
} from './types';

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'));
  return match ? decodeURIComponent(match[1]) : null;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const csrfToken = readCookie('civicflow_csrf');
  const isFormData = options.body instanceof FormData;

  const headers: Record<string, string> = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {}),
    ...(options.headers as Record<string, string> | undefined),
  };

  const res = await fetch(path, {
    ...options,
    credentials: 'include',
    headers,
  });
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }

  if (!res.ok) {
    const detail =
      typeof data === 'object' && data !== null && 'detail' in data
        ? String((data as { detail: unknown }).detail)
        : `HTTP ${res.status}`;
    throw new Error(detail);
  }
  return data as T;
}

export const api = {
  // System & Public
  getSystemInfo: () => request<SystemInfo>('/api/system/info'),
  getPublicStats: () => request<PublicStats>('/api/public/stats'),
  getDepartments: () =>
    request<{ id: number; name: string; description: string; resolution_hours: number; triage_hours: number }[]>(
      '/api/departments'
    ),
  getCommunityIssues: (params?: { ward?: string; department?: string; status?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.ward) qs.set('ward', params.ward);
    if (params?.department) qs.set('department', params.department);
    if (params?.status) qs.set('status', params.status);
    if (params?.search) qs.set('search', params.search);
    return request<CommunityIssue[]>(`/api/public/community?${qs.toString()}`);
  },
  supportCommunityIssue: (complaintId: string, supportType: 'FOLLOW' | 'AFFECTED' = 'AFFECTED') =>
    request<{ complaint_id: string; support_count: number; already_supported: boolean }>(
      `/api/public/community/${encodeURIComponent(complaintId)}/support`,
      { method: 'POST', body: JSON.stringify({ support_type: supportType }) }
    ),

  // Auth
  getMe: () => request<{ authenticated: boolean; user: AuthUser | null; demo_mode: boolean }>('/api/auth/me'),
  getDemoAccounts: () => request<AuthUser[]>('/api/auth/demo-accounts'),
  register: (payload: { email: string; full_name: string; password: string }) =>
    request<{ authenticated: boolean; user: AuthUser }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    request<{ authenticated: boolean; user: AuthUser }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  demoLogin: (email: string) =>
    request<{ authenticated: boolean; user: AuthUser }>('/api/auth/demo-login', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),
  logout: () => request<{ authenticated: boolean }>('/api/auth/logout', { method: 'POST' }),

  // Citizen Submission & Tracking
  previewComplaint: (complaint_text: string) =>
    request<PreviewIntelligence>('/api/complaints/preview', {
      method: 'POST',
      body: JSON.stringify({ complaint_text }),
    }),
  checkDuplicates: (payload: {
    complaint_text: string;
    area_or_ward?: string | null;
    latitude?: number | null;
    longitude?: number | null;
    department_hint?: string | null;
  }) =>
    request<DuplicateMatch[]>('/api/complaints/check-duplicates', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitComplaint: (payload: {
    complaint_text: string;
    area_or_ward?: string | null;
    address_text?: string | null;
    latitude?: number | null;
    longitude?: number | null;
    source_channel?: string;
    is_public?: boolean;
  }) =>
    request<ComplaintDetail>('/api/complaints', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  uploadAttachment: (complaintId: string, file: File, kind = 'evidence', description = '') => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('attachment_kind', kind);
    if (description) fd.append('description', description);
    return request<{ id: number; url: string; file_name: string }>(
      `/api/complaints/${encodeURIComponent(complaintId)}/attachments`,
      { method: 'POST', body: fd }
    );
  },
  trackComplaint: (complaintId: string, token?: string) =>
    request<CitizenTracking>(
      `/api/complaints/${encodeURIComponent(complaintId)}/track${token ? `?token=${encodeURIComponent(token)}` : ''}`
    ),
  getMyComplaints: () => request<ComplaintDetail[]>('/api/citizen/my-complaints'),
  submitFeedback: (
    complaintId: string,
    payload: {
      rating?: number;
      comment?: string;
      confirmed_resolved: boolean;
      reopen_requested: boolean;
      reopen_reason?: string;
    }
  ) =>
    request<{ status: string; complaint_status: string; reopened: boolean }>(
      `/api/complaints/${encodeURIComponent(complaintId)}/feedback`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),

  // Staff Operations
  listComplaints: (params?: {
    department?: string;
    status?: string;
    route_status?: string;
    area_or_ward?: string;
    priority?: string;
    search?: string;
    escalated_only?: boolean;
  }) => {
    const qs = new URLSearchParams();
    if (params?.department) qs.set('department', params.department);
    if (params?.status) qs.set('status', params.status);
    if (params?.route_status) qs.set('route_status', params.route_status);
    if (params?.area_or_ward) qs.set('area_or_ward', params.area_or_ward);
    if (params?.priority) qs.set('priority', params.priority);
    if (params?.search) qs.set('search', params.search);
    if (params?.escalated_only) qs.set('escalated_only', 'true');
    return request<ComplaintDetail[]>(`/api/complaints?${qs.toString()}`);
  },
  getComplaintDetail: (complaintId: string) =>
    request<ComplaintDetail>(`/api/complaints/${encodeURIComponent(complaintId)}`),
  listReviewQueue: () => request<ComplaintDetail[]>('/api/review-queue'),
  acquireReviewLock: (complaintId: string) =>
    request<{ locked: boolean }>(`/api/complaints/${encodeURIComponent(complaintId)}/review-lock`, {
      method: 'POST',
    }),
  reviewComplaint: (
    complaintId: string,
    payload: { department_name: string; action: 'CONFIRM' | 'OVERRIDE'; reason: string; override_category?: string }
  ) =>
    request<ComplaintDetail>(`/api/complaints/${encodeURIComponent(complaintId)}/review`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateComplaintStatus: (
    complaintId: string,
    payload: { new_status: string; note: string; reassign_department?: string | null; kanban_stage?: string }
  ) =>
    request<ComplaintDetail>(`/api/complaints/${encodeURIComponent(complaintId)}/status`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  moveKanban: (complaintId: string, kanban_stage: string, reason = '') =>
    request<ComplaintDetail>(`/api/complaints/${encodeURIComponent(complaintId)}/kanban`, {
      method: 'POST',
      body: JSON.stringify({ kanban_stage, reason }),
    }),
  listOfficers: () =>
    request<{ id: number; full_name: string; email: string; role: string; department: string | null }[]>(
      '/api/staff/officers'
    ),
  assignOfficer: (complaintId: string, officerId: number) =>
    request<ComplaintDetail>(`/api/complaints/${encodeURIComponent(complaintId)}/assign-officer`, {
      method: 'POST',
      body: JSON.stringify({ officer_id: officerId }),
    }),
  overridePriority: (complaintId: string, priority: string, reason: string) =>
    request<ComplaintDetail>(`/api/complaints/${encodeURIComponent(complaintId)}/priority`, {
      method: 'POST',
      body: JSON.stringify({ priority, reason }),
    }),
  bulkAssign: (payload: { complaint_ids: string[]; department_name?: string; officer_id?: number }) =>
    request<{ updated_count: number }>('/api/complaints/bulk-assign', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getNotes: (complaintId: string) =>
    request<{ id: number; author_name: string; author_role: string; visibility: string; content: string; created_at: string }[]>(
      `/api/complaints/${encodeURIComponent(complaintId)}/notes`
    ),
  addNote: (complaintId: string, content: string, visibility: 'INTERNAL' | 'CITIZEN_VISIBLE') =>
    request<{ id: number }>(`/api/complaints/${encodeURIComponent(complaintId)}/notes`, {
      method: 'POST',
      body: JSON.stringify({ content, visibility }),
    }),
  resolveWithEvidence: (
    complaintId: string,
    payload: {
      action_taken: string;
      resolution_summary: string;
      before_attachment_id?: number | null;
      after_attachment_id?: number | null;
    }
  ) =>
    request<ComplaintDetail>(`/api/complaints/${encodeURIComponent(complaintId)}/resolve-evidence`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  splitMultiIssue: (complaintId: string) =>
    request<{ parent_complaint_id: string; child_complaint_ids: string[] }>(
      `/api/complaints/${encodeURIComponent(complaintId)}/split-multi-issue`,
      { method: 'POST' }
    ),
  listDuplicates: () =>
    request<
      {
        id: number;
        relationship_type: string;
        status: string;
        similarity_score: number | null;
        matching_reasons: string[];
        reviewed_by: string | null;
        source: { complaint_id: string; text: string; status: string };
        target: { complaint_id: string; text: string; status: string };
        created_at: string;
      }[]
    >('/api/duplicates'),
  decideDuplicate: (relId: number, decision: string) =>
    request<{ id: number; status: string }>(`/api/duplicates/${relId}/decide`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }),

  // Notifications
  getNotifications: () => request<NotificationFeed>('/api/notifications'),
  markNotificationRead: (id: number) => request<{ ok: boolean }>(`/api/notifications/${id}/read`, { method: 'POST' }),
  markAllNotificationsRead: () => request<{ ok: boolean }>('/api/notifications/read-all', { method: 'POST' }),

  // Admin & Analytics
  getAdminDashboard: (params: {
    days: number;
    department?: string;
    ward?: string;
    priority?: string;
    status?: string;
    channel?: string;
    route_status?: string;
  }) => {
    const qs = new URLSearchParams({ days: String(params.days) });
    if (params.department) qs.set('department', params.department);
    if (params.ward) qs.set('ward', params.ward);
    if (params.priority) qs.set('priority', params.priority);
    if (params.status) qs.set('status', params.status);
    if (params.channel) qs.set('channel', params.channel);
    if (params.route_status) qs.set('route_status', params.route_status);
    return request<AdminDashboardData>(`/api/admin/dashboard?${qs.toString()}`);
  },
  getGeospatial: (params?: { department?: string; priority?: string; status?: string; ward?: string }) => {
    const qs = new URLSearchParams();
    if (params?.department) qs.set('department', params.department);
    if (params?.priority) qs.set('priority', params.priority);
    if (params?.status) qs.set('status', params.status);
    if (params?.ward) qs.set('ward', params.ward);
    return request<GeoData>(`/api/admin/geospatial?${qs.toString()}`);
  },
  getSLAConfigs: () => request<SLAConfigItem[]>('/api/admin/sla'),
  updateSLAConfig: (payload: {
    department_name: string;
    acknowledgment_hours: number;
    resolution_hours: number;
    triage_hours: number;
    working_hours_only: boolean;
  }) => request<SLAConfigItem>('/api/admin/sla', { method: 'PUT', body: JSON.stringify(payload) }),
  runSLACheck: (offsetHours: number) =>
    request<{
      checked_at: string;
      evaluated_open_cases: number;
      new_escalations_created: number;
      already_escalated_skipped: number;
      escalated_complaint_ids: string[];
    }>('/api/admin/sla/run-check', { method: 'POST', body: JSON.stringify({ offset_hours: offsetHours }) }),
  listEscalations: () => request<EscalationItem[]>('/api/admin/escalations'),
  acknowledgeEscalation: (id: number) =>
    request<{ id: number; status: string }>(`/api/admin/escalations/${id}/acknowledge`, { method: 'POST' }),
  toggleModelOutage: (unavailable: boolean) =>
    request<{ model_simulated_unavailable: boolean }>('/api/admin/model/outage', {
      method: 'POST',
      body: JSON.stringify({ unavailable }),
    }),
  getAuditLogs: (limit = 60) => request<AuditLogItem[]>(`/api/admin/audit-logs?limit=${limit}`),
  listUsers: () =>
    request<{ id: number; email: string; full_name: string; role: string; department: string | null; is_active: boolean; is_demo_account: boolean; created_at: string }[]>(
      '/api/admin/users'
    ),
  updateUser: (userId: number, payload: { role?: string; is_active?: boolean }) =>
    request<{ id: number; role: string; is_active: boolean }>(`/api/admin/users/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // ML Lab, Feedback & Demo
  getEvaluationReportV1: () => request<EvaluationReport>('/api/evaluation/report'),
  getEvaluationReportV2: () => request<EvaluationReportV2>('/api/evaluation/report-v2'),
  getTestMatrix: () => request<TestMatrixReport>('/api/evaluation/test-matrix'),
  runPlayground: (complaint_text: string, threshold?: number) =>
    request<{
      stages: {
        original_input: string;
        pii_redacted: string;
        pii_fields_detected: string[];
        detected_language: string;
        normalized_text: string;
        tokens: string[];
        token_count: number;
      };
      deployed_prediction: {
        model_name: string;
        model_version: string;
        predicted_department: string;
        confidence_score: number;
        threshold_used: number;
        route_decision: string;
        class_scores: Record<string, number>;
        top_terms: { term: string; tfidf: number; impact: number }[];
      };
      model_comparisons: {
        model_name: string;
        is_deployed: boolean;
        predicted_department: string;
        confidence: number;
        route_decision: string;
        top_3: { department: string; score: number }[];
      }[];
    }>('/api/evaluation/playground', { method: 'POST', body: JSON.stringify({ complaint_text, threshold }) }),
  listTrainingFeedback: () =>
    request<{ id: number; complaint_text: string; original_prediction: string | null; corrected_label: string; review_status: string; reviewed_by: string | null; created_at: string }[]>(
      '/api/admin/feedback-queue'
    ),
  moderateTrainingFeedback: (id: number, status: 'APPROVED' | 'REJECTED') =>
    request<{ id: number; review_status: string }>(`/api/admin/feedback-queue/${id}/moderate`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),
  listModelVersions: () =>
    request<{ id: number; version_tag: string; model_name: string; artifact_path: string; accuracy: number; macro_f1: number; threshold: number; is_deployed: boolean; trained_at: string; notes: string | null }[]>(
      '/api/admin/models/versions'
    ),
  trainCandidateModel: () =>
    request<{ version_tag: string; accuracy: number; macro_f1: number; approved_feedback_used: number }>(
      '/api/admin/models/train-candidate',
      { method: 'POST' }
    ),
  deployModelVersion: (versionTag: string) =>
    request<{ deployed_version: string; model_name: string }>(
      `/api/admin/models/${encodeURIComponent(versionTag)}/deploy`,
      { method: 'POST' }
    ),
  seedOperationalDemo: () => request<{ seeded_complaints: number }>('/api/demo/seed-operational', { method: 'POST' }),
  resetDemoData: () => request<{ deleted_demo_complaints: number }>('/api/demo/reset', { method: 'POST' }),
  runDemoScenario: (key: string) =>
    request<{ scenario: string; summary: string; complaint: ComplaintDetail }>(
      `/api/demo/scenario/${encodeURIComponent(key)}`,
      { method: 'POST' }
    ),
};
