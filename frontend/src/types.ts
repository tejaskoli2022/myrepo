export type UserRole =
  | 'citizen'
  | 'operator'
  | 'department_officer'
  | 'department_manager'
  | 'admin';

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  department: string | null;
  department_id: number | null;
  is_demo_account: boolean;
}

export interface TopTerm {
  term: string;
  tfidf: number;
  impact: number;
}

export interface RoutingDecision {
  id: number;
  model_version: string;
  predicted_department: string | null;
  assigned_department: string | null;
  confidence_score: number | null;
  class_scores: Record<string, number>;
  top_terms: TopTerm[];
  threshold_used: number | null;
  decision: string;
  actor_role: string;
  actor_name: string;
  reason: string | null;
  override_category?: string | null;
  created_at: string;
}

export interface StatusHistoryItem {
  id: number;
  old_status: string | null;
  new_status: string;
  actor_role: string;
  actor_name: string;
  note: string | null;
  created_at: string;
}

export interface EscalationItem {
  id: number;
  complaint_id: string;
  complaint_status?: string;
  area_or_ward?: string | null;
  department_name: string;
  sla_config_version: number;
  sla_deadline: string;
  detected_at: string;
  escalation_level: string;
  status: string;
  note: string | null;
}

export interface AttachmentItem {
  id: number;
  file_name: string;
  stored_name?: string;
  url: string;
  content_type?: string;
  file_size?: number;
  attachment_kind: string;
  description: string | null;
  created_at: string;
}

export interface SLASummary {
  sla_badge: 'Within deadline' | 'Approaching deadline' | 'Overdue' | 'Escalated' | 'Resolved';
  percent_elapsed: number;
  remaining_hours: number | null;
  rule_based_risk_score: number;
  risk_label: string;
}

export interface ComplaintDetail {
  complaint_id: string;
  tracking_token?: string | null;
  complaint_text: string;
  pii_redacted_fields: string[];
  area_or_ward: string | null;
  address_text?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  source_channel: string;
  detected_language: string;
  status: 'Received' | 'Routed' | 'In Progress' | 'Resolved';
  kanban_stage:
    | 'Newly Assigned'
    | 'In Progress'
    | 'Awaiting Information'
    | 'Resolution Submitted'
    | 'Resolved';
  route_status: 'Auto-Routed' | 'Manual Review' | 'Human-Reviewed';
  priority: 'Critical' | 'High' | 'Medium' | 'Low';
  priority_reason?: string | null;
  assigned_department: string | null;
  assigned_officer?: string | null;
  assigned_officer_id?: number | null;
  parent_complaint_id?: number | null;
  sla_config_version: number | null;
  triage_deadline?: string | null;
  sla_deadline: string | null;
  sla_summary?: SLASummary;
  support_count: number;
  is_escalated: boolean;
  is_demo?: boolean;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  latest_routing: RoutingDecision | null;
  routing_decisions: RoutingDecision[];
  status_history: StatusHistoryItem[];
  escalations: EscalationItem[];
  attachments: AttachmentItem[];
}

export interface CitizenTracking {
  complaint_id: string;
  tracking_token?: string | null;
  complaint_text: string;
  area_or_ward: string | null;
  address_text?: string | null;
  detected_language: string;
  status: 'Received' | 'Routed' | 'In Progress' | 'Resolved';
  kanban_stage: string;
  route_status: string;
  priority: string;
  assigned_department: string | null;
  assigned_officer?: string | null;
  triage_deadline?: string | null;
  sla_deadline: string | null;
  sla_summary?: SLASummary;
  is_escalated: boolean;
  support_count: number;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  status_meanings: Record<string, string>;
  status_timeline: { status: string; timestamp: string; summary: string }[];
  public_updates: {
    id: number;
    author_name: string;
    author_role: string;
    content: string;
    created_at: string;
  }[];
  attachments: AttachmentItem[];
  resolution_evidences: {
    id: number;
    submitted_by_name: string;
    action_taken: string;
    resolution_summary: string;
    before_attachment_id: number | null;
    after_attachment_id: number | null;
    submitted_at: string;
  }[];
  feedbacks: {
    id: number;
    rating: number | null;
    comment: string | null;
    confirmed_resolved: boolean;
    reopen_requested: boolean;
    reopen_reason: string | null;
    created_at: string;
  }[];
}

export interface SystemInfo {
  product_name: string;
  subtitle: string;
  project_title: string;
  team: string;
  demo_mode: boolean;
  model_loaded: boolean;
  model_name: string;
  model_version: string;
  confidence_threshold: number;
  model_simulated_unavailable: boolean;
  departments: string[];
  wards: string[];
  disclaimer: string;
}

export interface PublicStats {
  complaints_received: number;
  complaints_resolved: number;
  resolution_rate_pct: number;
  median_resolution_hours: number | null;
  active_cases: number;
}

export interface CommunityIssue {
  complaint_id: string;
  summary: string;
  area_or_ward: string;
  department: string;
  status: string;
  priority: string;
  support_count: number;
  approx_lat: number | null;
  approx_lon: number | null;
  created_at: string;
}

export interface DuplicateMatch {
  complaint_id: string;
  summary: string;
  department: string | null;
  area_or_ward: string | null;
  status: string;
  created_at: string;
  support_count: number;
  similarity_score: number;
  distance_meters: number | null;
  matching_reasons: string[];
}

export interface PreviewIntelligence {
  detected_language: string;
  pii_detected: string[];
  redacted_preview: string;
  completeness_suggestions: string[];
  priority: 'Critical' | 'High' | 'Medium' | 'Low';
  priority_reasons: string[];
  emergency_guidance: string | null;
  ml_preview: {
    available: boolean;
    suggested_department?: string;
    confidence?: number;
    threshold?: number;
    automatic_routing?: boolean;
    relevant_terms?: string[];
    class_scores?: Record<string, number>;
    guidance_message: string;
  } | null;
  multi_issue_candidates: {
    department: string;
    confidence: number;
    clause: string;
  }[];
}

export interface AdminDashboardData {
  kpis: {
    total_complaints: number;
    open_complaints: number;
    resolved_complaints: number;
    pending_manual_review: number;
    escalated_complaints: number;
    sla_compliance_rate: number | null;
    median_resolution_hours: number | null;
    avg_resolution_hours: number | null;
    auto_routing_rate: number;
    previous_period_total: number | null;
    satisfaction_avg: number | null;
    satisfaction_sample_size: number;
    reopening_rate_pct: number | null;
  };
  daily_series: { date: string; received: number; resolved: number }[];
  department_performance: {
    department: string;
    total: number;
    open: number;
    resolved: number;
    escalated: number;
  }[];
  priority_distribution: { name: string; value: number }[];
  routing_breakdown: { name: string; value: number }[];
  ageing_buckets: { bucket: string; count: number }[];
  ward_distribution: { ward: string; count: number }[];
  hourly_pattern: { hour: string; count: number }[];
  attention_panel: {
    critical_open: { complaint_id: string; department: string; status: string; summary: string }[];
    nearing_sla: { complaint_id: string; department: string; priority: string; hours_remaining: number }[];
    oldest_manual_reviews: { complaint_id: string; created_at: string; summary: string }[];
  };
  activity_feed: {
    id: number;
    event_type: string;
    actor_role: string;
    actor_name: string;
    target_id: string | null;
    created_at: string;
  }[];
}

export interface GeoData {
  center: [number, number];
  markers: {
    complaint_id: string;
    lat: number;
    lon: number;
    department: string;
    priority: string;
    status: string;
    ward: string;
    is_escalated: boolean;
    summary: string;
    is_synthetic_location: boolean;
  }[];
  ward_clusters: {
    ward: string;
    total: number;
    open: number;
    escalated: number;
    lat: number;
    lon: number;
  }[];
  synthetic_disclosure: string;
}

export interface NotificationFeed {
  unread_count: number;
  items: {
    id: number;
    complaint_id: string | null;
    title: string;
    message: string;
    event_type: string;
    is_read: boolean;
    created_at: string;
  }[];
}

export interface SLAConfigItem {
  department_id: number;
  department_name: string;
  acknowledgment_hours: number;
  resolution_hours: number;
  triage_hours: number;
  working_hours_only: boolean;
  version: number;
  updated_by: string;
  updated_at: string;
}

export interface AuditLogItem {
  id: number;
  event_type: string;
  actor_role: string;
  actor_name: string;
  target_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface ThresholdSweepPoint {
  threshold: number;
  total_evaluated: number;
  auto_routed_count: number;
  manual_review_count: number;
  coverage: number;
  review_share: number;
  auto_routed_errors: number;
  selective_risk: number | null;
  auto_accuracy: number | null;
}

export interface EvaluationReport {
  model_version: string;
  generated_at: string;
  random_seed: number;
  dataset_summary: {
    total_records: number;
    train_count: number;
    validation_count: number;
    test_count: number;
    departments: string[];
    class_distribution: Record<string, number>;
    provenance_note?: string;
  };
  selected_model: {
    name: string;
    selected_threshold: number;
    threshold_selection_policy: string;
    selected_test_operating_point: ThresholdSweepPoint;
  };
  model_comparison: {
    model_name: string;
    is_selected: boolean;
    test_accuracy: number;
    test_macro_precision: number;
    test_macro_recall: number;
    test_macro_f1: number;
    test_log_loss: number | null;
    test_support: number;
  }[];
  selected_model_per_department: {
    department: string;
    precision: number;
    recall: number;
    f1: number;
    support: number;
  }[];
  selected_model_confusion_matrix: {
    labels: string[];
    matrix: number[][];
  };
  validation_threshold_sweep: ThresholdSweepPoint[];
  test_threshold_sweep: ThresholdSweepPoint[];
}

export interface EvaluationReportV2 {
  model_version: string;
  generated_at: string;
  random_seed: number;
  dataset_summary: {
    total_records: number;
    train_count: number;
    validation_count: number;
    test_count: number;
    challenging_count: number;
    split_strategy: string;
    departments: string[];
    class_distribution: Record<string, number>;
    language_distribution: Record<string, number>;
    limitations: string;
  };
  leakage_audit: Record<string, number>;
  selected_model: {
    name: string;
    selection_justification: string;
    selected_threshold: number;
    threshold_selection_policy: string;
    selected_test_operating_point: ThresholdSweepPoint;
  };
  model_comparison: {
    model_name: string;
    is_selected: boolean;
    validation_accuracy: number;
    validation_macro_f1: number;
    validation_brier_score: number;
    test_accuracy: number;
    test_macro_precision: number;
    test_macro_recall: number;
    test_macro_f1: number;
    test_weighted_f1: number;
    test_log_loss: number | null;
    test_brier_score: number;
    test_coverage_at_tau: number;
    test_selective_risk_at_tau: number | null;
    challenging_accuracy: number;
    challenging_macro_f1: number;
    latency_ms_per_query: number;
    model_size_mb: number;
    test_support: number;
  }[];
  selected_model_per_department: {
    department: string;
    precision: number;
    recall: number;
    f1: number;
    support: number;
  }[];
  selected_model_confusion_matrix: {
    labels: string[];
    matrix: number[][];
  };
  cm_cell_examples: Record<
    string,
    { text: string; true_department: string; predicted_department: string; confidence: number; source: string }[]
  >;
  language_performance: Record<string, { split: string; support: number; accuracy: number; macro_f1: number }>;
  challenging_eval_summary: {
    overall_accuracy: number;
    overall_macro_f1: number;
    by_category: { category: string; support: number; accuracy: number }[];
  };
  error_analysis: {
    text: string;
    expected_department: string;
    predicted_department: string;
    confidence: number;
    would_defer_to_review: boolean;
    error_category: string;
    source: string;
  }[];
  validation_threshold_sweep: ThresholdSweepPoint[];
  test_threshold_sweep: ThresholdSweepPoint[];
  validation_predictions: {
    max_prob: number;
    correct: boolean;
    true_department: string;
    predicted_department: string;
  }[];
}

export interface TestMatrixReport {
  executed_at?: string;
  exit_code?: number;
  summary?: string;
  cases: {
    id: string;
    scenario: string;
    setup: string;
    expected_behavior: string;
    test_function: string;
    status: string;
  }[];
}
