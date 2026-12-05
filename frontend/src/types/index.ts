export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'Administrator' | 'Analyst' | 'Investigator' | 'Auditor' | string;
  is_active: boolean;
  created_at: string;
  last_login_at?: string;
}

export interface DashboardSummary {
  total_transactions: number;
  total_import_batches: number;
  total_anomalies_detected: number;
  high_risk_awaiting_review: number;
  open_investigations: number;
  resolved_investigations: number;
  rejected_records_count: number;
  anomaly_rate_percentage: number;
  total_transaction_amount_mwk?: number;
  user_full_name?: string;
  user_email?: string;
  user_role?: string;
  active_scope?: 'personal' | 'all' | string;
}

export interface TrendPoint {
  date: string;
  transaction_count: number;
  total_amount: number;
  anomaly_count: number;
}

export interface CategoryBreakdown {
  category: string;
  count: number;
  percentage: number;
}

export interface AnomalyTypeCount {
  anomaly_type: string;
  count: number;
  average_risk_score: number;
}

export interface DashboardTrends {
  trends: TrendPoint[];
  risk_level_distribution: CategoryBreakdown[];
  investigation_status_distribution: CategoryBreakdown[];
}

export interface DashboardAnomalyBreakdown {
  by_type: AnomalyTypeCount[];
  by_detection_method: CategoryBreakdown[];
}

export interface ImportBatch {
  id: string;
  original_filename: string;
  file_checksum: string;
  uploaded_by?: string;
  total_rows: number;
  accepted_rows: number;
  rejected_rows: number;
  processing_status: string;
  error_summary?: string;
  created_at: string;
  completed_at?: string;
}

export interface ImportRowError {
  id: string;
  row_number: number;
  invoice_number?: string;
  error_type: string;
  error_message: string;
  raw_data?: string;
  created_at: string;
}

export interface Transaction {
  id: string;
  import_id?: string;
  business_id: string;
  invoice_number: string;
  transaction_date: string;
  taxable_amount: number;
  vat_amount: number;
  total_amount: number;
  currency: string;
  payment_reference?: string;
  payment_amount?: number;
  validation_status: string;
  source_row_number?: number;
  business_name?: string;
  business_reference?: string;
  alert_count?: number;
}

export interface AnomalyAlert {
  id: string;
  transaction_id: string;
  detection_method: string;
  anomaly_type: string;
  risk_score: number;
  risk_level: 'Low' | 'Medium' | 'High' | 'Critical';
  explanation: string;
  evidence_json?: string;
  model_version: string;
  alert_status: 'New' | 'Investigating' | 'Resolved' | 'Dismissed';
  disposition?: 'Confirmed Fraud' | 'False Positive' | 'Legitimate Exception' | null;
  disposition_reason?: string | null;
  reviewed_by?: string | null;
  created_at: string;
  reviewed_at?: string;
  invoice_number?: string;
  business_id?: string;
  business_name?: string;
  business_reference?: string;
  transaction_date?: string;
  total_amount?: number;
  case_id?: string;
  case_reference?: string;
}

export interface InvestigationNote {
  id: string;
  investigation_id: string;
  author_id?: string;
  author_name: string;
  note: string;
  created_at: string;
}

export interface Investigation {
  id: string;
  alert_id: string;
  case_reference: string;
  assigned_to?: string;
  assignee_name?: string;
  status: 'New' | 'Under Review' | 'Escalated' | 'Resolved' | 'Dismissed';
  priority: 'Low' | 'Medium' | 'High' | 'Urgent';
  findings?: string;
  resolution?: string;
  created_by?: string;
  creator_name?: string;
  created_at: string;
  updated_at: string;
  closed_at?: string;
  anomaly_type?: string;
  risk_level?: string;
  risk_score?: number;
  invoice_number?: string;
  business_name?: string;
  business_reference?: string;
  total_amount?: number;
  notes: InvestigationNote[];
}

export interface AuditLog {
  id: string;
  actor_id?: string;
  actor_name: string;
  action: string;
  entity_type: string;
  entity_id?: string;
  timestamp: string;
  request_reference?: string;
  metadata_json?: string;
}

export interface ApiKey {
  id: string;
  name: string;
  key_prefix: string;
  scopes: string[];
  is_active: boolean;
  created_at: string;
  expires_at?: string;
  last_used_at?: string;
  requests_count: number;
}

export interface ApiKeyCreate {
  name: string;
  scopes?: string[];
  expires_in_days?: number;
}

export interface ApiKeyCreateResponse {
  key_details: ApiKey;
  secret_key: string;
  instructions: string;
}

export interface BrainEngine {
  engine_name: string;
  status: string;
  latency_ms: number;
  rules_active?: number;
  statutory_benchmark?: string;
  version?: string;
  features_used?: string[];
  target_endpoint?: string;
  standards?: string[];
  model?: string;
}

export interface BrainStatus {
  brain_status: string;
  operational_percentage: number;
  environment: string;
  active_engines: BrainEngine[];
  supported_standards: string[];
  total_audits_performed: number;
  system_accuracy_metric: string;
  timestamp: string;
}

export interface ExternalInvoiceInspectRequest {
  amount: number;
  vendor_name: string;
  invoice_number: string;
  date?: string;
  taxable_amount?: number;
  vat_amount?: number;
  payment_reference?: string;
  payment_amount?: number;
}

export interface ExternalInvoiceInspectResponse {
  status: string;
  invoice_number: string;
  vendor: string;
  amount_mwk: number;
  fraud_probability: number;
  fraud_score: number;
  risk_level: string;
  is_anomaly: boolean;
  confidence_percentage: number;
  statutory_vat_evaluation: {
    taxable_amount_mwk: number;
    claimed_vat_mwk: number;
    expected_16_5_vat_mwk: number;
    variance_mwk: number;
    is_statutorily_compliant: boolean;
  };
  detected_violations: Array<{
    rule_id: string;
    rule_name: string;
    risk_score: number;
    risk_level: string;
    explanation: string;
    suggested_action: string;
  }>;
  recommendation: string;
  processed_by: string;
}

export interface SystemSettings {
  standard_vat_rate: number;
  vat_tolerance_absolute: number;
  vat_tolerance_relative: number;
  high_value_threshold_mwk: number;
  isolation_forest_contamination: number;
  mra_eis_terminal_id: string;
  mra_eis_tax_office_code: string;
  mra_eis_simulation_mode: boolean;
  auto_detect_on_import: boolean;
  payment_tolerance_pct?: number;
  round_amount_multiple?: number;
  round_amount_min?: number;
  zscore_threshold?: number;
  credit_ratio_multiple?: number;
  large_invoice_multiplier?: number;
  disabled_rules?: string[];
  updated_by?: string;
  updated_at?: string;
}

