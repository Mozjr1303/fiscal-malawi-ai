import {
  User, DashboardSummary, DashboardTrends, DashboardAnomalyBreakdown,
  ImportBatch, ImportRowError, Transaction, AnomalyAlert,
  Investigation, InvestigationNote, AuditLog,
  ApiKey, ApiKeyCreate, ApiKeyCreateResponse, BrainStatus,
  ExternalInvoiceInspectRequest, ExternalInvoiceInspectResponse,
  SystemSettings
} from '../types';

const API_BASE = '/api/v1';

function getAuthHeader(): Record<string, string> {
  const token = localStorage.getItem('fiscalguard_token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const headers = {
    'Content-Type': 'application/json',
    ...getAuthHeader(),
    ...options.headers,
  };

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let errMessage = 'Request failed';
    try {
      const errData = await res.json();
      errMessage = errData.detail || errData.message || JSON.stringify(errData);
    } catch {
      errMessage = await res.text();
    }
    throw new Error(errMessage || `HTTP ${res.status}`);
  }

  // Handle CSV/text responses
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('text/csv')) {
    return (await res.text()) as unknown as T;
  }

  return res.json();
}

export const api = {
  // Authentication
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (userData: { email: string; full_name: string; password: string; role?: string }) =>
    request<{ access_token: string; user: User }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(userData),
    }),
  logout: () => request<{ message: string }>('/auth/logout', { method: 'POST' }),
  getCurrentUser: () => request<User>('/auth/me'),

  // Dashboard
  getDashboardSummary: (scope: 'personal' | 'all' = 'personal') =>
    request<DashboardSummary>(`/dashboard/summary?scope=${scope}`),
  getDashboardTrends: (scope: 'personal' | 'all' = 'personal') =>
    request<DashboardTrends>(`/dashboard/trends?scope=${scope}`),
  getAnomalyBreakdown: (scope: 'personal' | 'all' = 'personal') =>
    request<DashboardAnomalyBreakdown>(`/dashboard/anomaly-breakdown?scope=${scope}`),
  getFraudAnalytics: () => request<any>('/dashboard/fraud-analytics'),

  // Imports
  uploadCsv: async (file: File, autoDetect = true) => {
    const formData = new FormData();
    formData.append('file', file);
    const token = localStorage.getItem('fiscalguard_token');
    const res = await fetch(`${API_BASE}/imports?auto_detect=${autoDetect}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(err.detail || 'Upload failed');
    }
    return res.json() as Promise<{ batch: ImportBatch; recent_errors: ImportRowError[]; analysis?: any }>;
  },
  getUciBenchmarkBlob: async () => {
    const token = localStorage.getItem('fiscalguard_token');
    const res = await fetch(`${API_BASE}/imports/benchmark/uci-retail-sample`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error('Failed to fetch UCI Retail benchmark file');
    return res.blob();
  },
  getImports: (scope: 'personal' | 'all' = 'personal') =>
    request<ImportBatch[]>(`/imports?scope=${scope}`),
  getImportErrors: (id: string) => request<ImportRowError[]>(`/imports/${id}/errors`),
  getImportAnalysis: (id: string, refresh = false) =>
    request<any>(`/imports/${id}/analysis${refresh ? '?refresh=true' : ''}`),

  // Transactions
  getLiveTransactionFeed: (limit = 12, scope: 'personal' | 'all' = 'personal') =>
    request<Array<{
      id: string;
      invoice_number: string;
      business_name: string;
      business_reference: string;
      total_amount: number;
      taxable_amount: number;
      vat_amount: number;
      currency: string;
      payment_reference?: string;
      validation_status: string;
      created_at: string;
      transaction_date: string;
      alert_count: number;
      top_anomaly_type?: string;
      top_risk_level: string;
      top_risk_score: number;
      top_explanation: string;
    }>>(`/transactions/live-feed?limit=${limit}&scope=${scope}`),
  simulateLiveTransaction: (
    mode?: 'auto' | 'clean' | 'anomaly',
    scenario?: 'normal' | 'unusual_amount' | 'rapid_burst' | 'new_recipient' | 'combined'
  ) => {
    const params = new URLSearchParams();
    if (mode) params.append('mode', mode);
    if (scenario) params.append('scenario', scenario);
    const qs = params.toString();
    return request<{
      id: string;
      invoice_number: string;
      business_name: string;
      business_reference: string;
      total_amount: number;
      taxable_amount: number;
      vat_amount: number;
      currency: string;
      channel?: string;
      transaction_type?: string;
      scenario?: string;
      combined_risk?: number;
      risk_band?: string;
      payment_reference?: string;
      validation_status: string;
      created_at: string;
      transaction_date: string;
      alert_count: number;
      top_anomaly_type?: string;
      top_risk_level: string;
      top_risk_score: number;
      top_explanation: string;
    }>(`/transactions/simulate-live${qs ? `?${qs}` : ''}`, { method: 'POST' });
  },
  seedPersonalTransactions: () =>
    request<{ status: string; transactions_created: number; alerts_flagged: number; message: string }>(
      '/transactions/seed-personal',
      { method: 'POST' }
    ),
  getTransactions: (params: Record<string, string | number> = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') query.append(k, String(v));
    });
    return request<Transaction[]>(`/transactions?${query.toString()}`);
  },
  getTransaction: (id: string) =>
    request<{ transaction: Transaction; alerts: AnomalyAlert[] }>(`/transactions/${id}`),
  createManualTransaction: (data: {
    business_reference: string;
    business_name?: string;
    invoice_number: string;
    transaction_date?: string;
    taxable_amount: number;
    vat_amount: number;
    total_amount: number;
    currency?: string;
    payment_reference?: string;
    payment_amount?: number;
    auto_detect?: boolean;
  }) =>
    request<Transaction>('/transactions', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  // Detection
  runDetection: (importId?: string, forceRerun = false) => {
    const query = new URLSearchParams();
    if (importId) query.append('import_id', importId);
    if (forceRerun) query.append('force_rerun', 'true');
    return request<{ message: string; transactions_processed: number; alerts_created: number }>(
      `/detection/run?${query.toString()}`,
      { method: 'POST' }
    );
  },
  inspectInvoice: (payload: {
    amount: number;
    vendor_name: string;
    invoice_number?: string;
    date?: string;
    taxable_amount?: number;
    vat_amount?: number;
  }) => request<any>('/detection/inspect-invoice', {
    method: 'POST',
    body: JSON.stringify(payload),
  }),
  getModelPerformance: () => request<any>('/model/performance'),
  getModelVersions: () => request<any[]>('/model/versions'),

  // Alerts
  getAlerts: (params: Record<string, string | number> = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') query.append(k, String(v));
    });
    return request<AnomalyAlert[]>(`/alerts?${query.toString()}`);
  },
  getAlert: (id: string) => request<AnomalyAlert>(`/alerts/${id}`),
  updateAlertStatus: (
    id: string,
    alert_status: string,
    extra?: {
      disposition?: string;
      disposition_reason?: string;
      suppress_for_vendor?: boolean;
      suppress_days?: number | null;
    }
  ) =>
    request<AnomalyAlert>(`/alerts/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ alert_status, ...extra }),
    }),
  getAlertSuppressions: (activeOnly = true) =>
    request<{ suppressions: any[] }>(`/alerts/suppressions?active_only=${activeOnly}`),
  revokeAlertSuppression: (id: string) =>
    request<{ status: string; id: string }>(`/alerts/suppressions/${id}`, {
      method: 'DELETE',
    }),

  // Investigations
  getInvestigations: (status?: string, priority?: string) => {
    const query = new URLSearchParams();
    if (status) query.append('status', status);
    if (priority) query.append('priority', priority);
    return request<Investigation[]>(`/investigations?${query.toString()}`);
  },
  getInvestigation: (id: string) => request<Investigation>(`/investigations/${id}`),
  createInvestigation: (data: { alert_id: string; priority?: string; initial_note?: string }) =>
    request<Investigation>('/investigations', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateInvestigation: (id: string, updates: Partial<Investigation>) =>
    request<Investigation>(`/investigations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(updates),
    }),
  addInvestigationNote: (id: string, note: string) =>
    request<InvestigationNote>(`/investigations/${id}/notes`, {
      method: 'POST',
      body: JSON.stringify({ note }),
    }),

  // Reports
  getReportsSummary: (startDate?: string, endDate?: string) => {
    const query = new URLSearchParams();
    if (startDate) query.append('start_date', startDate);
    if (endDate) query.append('end_date', endDate);
    return request<any>(`/reports/summary?${query.toString()}`);
  },
  exportAlertsCsvUrl: () => `${API_BASE}/reports/alerts?export_format=csv`,

  // Users & Audit
  getUsers: () => request<User[]>('/users'),
  createUser: (data: any) => request<User>('/users', { method: 'POST', body: JSON.stringify(data) }),
  updateUser: (id: string, data: any) =>
    request<User>(`/users/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  getAuditLogs: (action?: string) => {
    const query = new URLSearchParams();
    if (action) query.append('action', action);
    return request<AuditLog[]>(`/audit-logs?${query.toString()}`);
  },

  // MRA EIS Integration (Electronic Invoicing System API v1)
  getMraEisStatus: () =>
    request<{ status: string; server_time: string; message: string; version: string }>('/mra-eis/status'),
  validateVat5Certificate: (tin: string, certificateNumber: string) =>
    request<{
      is_valid: boolean;
      certificate_details?: {
        tin: string;
        taxpayer_name: string;
        certificate_number: string;
        vat_registered: boolean;
        effective_date: string;
        status: string;
        standard_rate: string;
        tax_office: string;
      };
      verification_source: string;
      message: string;
    }>('/mra-eis/validate-vat5', {
      method: 'POST',
      body: JSON.stringify({ taxpayer_tin: tin, certificate_number: certificateNumber }),
    }),
  verifyInvoiceWithEis: (invoiceNumber: string) =>
    request<{
      invoice_number: string;
      taxpayer_tin: string;
      taxpayer_name: string;
      invoice_date: string;
      taxable_amount: number;
      vat_amount: number;
      total_amount: number;
      status: string;
      validation_url: string;
      mra_qr_signature: string;
      is_fiscalised: boolean;
    }>('/mra-eis/verify-invoice', {
      method: 'POST',
      body: JSON.stringify({ invoice_number: invoiceNumber }),
    }),
  checkProductUnspsc: (productCode: string) =>
    request<{
      product_code: string;
      description: string;
      unspsc_code: string;
      is_mapped_at_mra: boolean;
      tax_category: string;
    }>(`/mra-eis/product-unspsc/${productCode}`),
  reconcileBatchWithEis: (limit = 25) =>
    request<{
      total_checked: number;
      matched_records: number;
      unmatched_records: number;
      variance_records: number;
      total_tax_at_risk_mwk: number;
      items: Array<{
        internal_transaction_id: string;
        invoice_number: string;
        tin: string;
        vendor_name: string;
        internal_total_mwk: number;
        internal_vat_mwk: number;
        mra_eis_found: boolean;
        mra_eis_total_mwk?: number;
        mra_eis_vat_mwk?: number;
        match_status: string;
        variance_mwk: number;
        recommendation: string;
      }>;
    }>('/mra-eis/reconcile-batch', {
      method: 'POST',
      body: JSON.stringify({ limit }),
    }),

  // Local Machine Learning & Ollama AI Intelligence
  getOllamaStatus: () =>
    request<{
      status: string;
      base_url: string;
      default_model: string;
      active_model?: string;
      models: string[];
      is_ready: boolean;
      message: string;
    }>('/ai/ollama-status'),
  pullOllamaModel: (modelName: string) =>
    request<{ status: string; message: string }>('/ai/pull-model', {
      method: 'POST',
      body: JSON.stringify({ model_name: modelName }),
    }),
  analyzeTransactionWithOllama: (transactionId?: string, model?: string, customNotes?: string) =>
    request<{
      transaction_id?: string;
      risk_score: number;
      risk_level: string;
      is_anomaly: boolean;
      primary_concern: string;
      evasion_indicators: string[];
      tax_exposure_mwk: number;
      statutory_reference: string;
      recommended_action: string;
      model_used: string;
      inference_time_ms: number;
      llm_raw_analysis?: string;
    }>('/ai/analyze-transaction', {
      method: 'POST',
      body: JSON.stringify({ transaction_id: transactionId, model, custom_notes: customNotes }),
    }),
  copilotChat: (message: string, contextTransactionId?: string, model?: string, conversationHistory?: any[]) =>
    request<{
      reply: string;
      model_used: string;
      suggested_followups: string[];
    }>('/ai/copilot-chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        context_transaction_id: contextTransactionId,
        model,
        conversation_history: conversationHistory,
      }),
    }),

  // Developer Platform & Intelligence Brain
  getApiKeys: () =>
    request<ApiKey[]>('/api-keys'),
  createApiKey: (data: ApiKeyCreate) =>
    request<ApiKeyCreateResponse>('/api-keys', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  deleteApiKey: (id: string) =>
    request<{ message: string }>(`/api-keys/${id}`, {
      method: 'DELETE',
    }),
  toggleApiKey: (id: string) =>
    request<{ message: string; is_active: boolean }>(`/api-keys/${id}/toggle`, {
      method: 'PATCH',
    }),
  getBrainStatus: () =>
    request<BrainStatus>('/developer/brain-status'),
  inspectExternalInvoice: (data: ExternalInvoiceInspectRequest, apiKey?: string) =>
    request<ExternalInvoiceInspectResponse>('/developer/inspect-invoice', {
      method: 'POST',
      body: JSON.stringify(data),
      headers: apiKey ? { 'X-API-Key': apiKey } : undefined,
    }),
  batchValidateInvoices: (data: ExternalInvoiceInspectRequest[], apiKey?: string) =>
    request<{
      status: string;
      total_processed: number;
      anomalies_flagged: number;
      clean_invoices: number;
      total_batch_value_mwk: number;
      results: ExternalInvoiceInspectResponse[];
    }>('/developer/batch-validate', {
      method: 'POST',
      body: JSON.stringify(data),
      headers: apiKey ? { 'X-API-Key': apiKey } : undefined,
    }),

  // System Settings & Consultation Persistence
  getSystemSettings: () => request<SystemSettings>('/settings'),
  updateSystemSettings: (data: Partial<SystemSettings>) =>
    request<SystemSettings>('/settings', {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  resetSystemSettings: () =>
    request<SystemSettings>('/settings/reset', {
      method: 'POST',
    }),
  submitConsultation: (data: {
    full_name: string;
    organization: string;
    email: string;
    phone?: string;
    focus_area?: string;
    message?: string;
  }) =>
    request<{ id: string; status: string; message: string; created_at: string }>('/dashboard/consultations', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  // Live Ingestion Sources
  getConnectedSources: () =>
    request<{
      sources: Array<{
        source_system: string;
        total_transactions: number;
        last_24h_transactions: number;
        flagged_transactions: number;
        last_received_at: string | null;
      }>;
    }>('/ingest/sources'),

  // Rule Precision & Personal Isolation Forest Retraining
  getRulePrecision: () =>
    request<{
      rules: Array<{
        anomaly_type: string;
        detection_method: string;
        total_alerts: number;
        reviewed: number;
        confirmed_fraud: number;
        false_positives: number;
        legitimate_exceptions: number;
        open_alerts: number;
        precision_pct: number | null;
      }>;
      personal_model_active: boolean;
      personal_model_version: string;
    }>('/model/rule-precision'),
  retrainPersonalModel: () =>
    request<{
      status: string;
      model_version: string;
      training_samples: number;
      excluded_confirmed_fraud: number;
    }>('/model/retrain-personal', { method: 'POST' }),

  // Bank Statement Reconciliation
  uploadBankStatement: async (file: File, bankName: string, accountNumber?: string) => {
    const token = localStorage.getItem('fiscalguard_token');
    const formData = new FormData();
    formData.append('file', file);
    formData.append('bank_name', bankName);
    if (accountNumber) formData.append('account_number', accountNumber);
    formData.append('auto_reconcile', 'true');
    const res = await fetch(`${API_BASE}/reconciliation/statements`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || 'Statement upload failed');
    }
    return res.json();
  },
  listBankStatements: () =>
    request<{ statements: any[] }>('/reconciliation/statements'),
  getBankStatementDetail: (id: string, statusFilter?: string) =>
    request<any>(`/reconciliation/statements/${id}${statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : ''}`),
  rerunStatementReconciliation: (id: string) =>
    request<any>(`/reconciliation/statements/${id}/run`, { method: 'POST' }),
  manualMatchBankLine: (bank_line_id: string, transaction_id: string) =>
    request<any>('/reconciliation/match', {
      method: 'POST',
      body: JSON.stringify({ bank_line_id, transaction_id }),
    }),
  manualUnmatchBankLine: (bank_line_id: string) =>
    request<any>(`/reconciliation/unmatch/${bank_line_id}`, { method: 'POST' }),

  // FINGUARD AI Platform Modules (Sec 4.1 - 4.15)
  getFinguardOverview: (scope?: 'personal' | 'all') =>
    request<any>(`/finguard/overview${scope ? `?scope=${scope}` : ''}`),
  getFinguardAnomalyDetection: (scope?: 'personal' | 'all') =>
    request<any>(`/finguard/anomaly-detection${scope ? `?scope=${scope}` : ''}`),
  getFinguardBehaviourAnalytics: (scope?: 'personal' | 'all') =>
    request<any>(`/finguard/behaviour-analytics${scope ? `?scope=${scope}` : ''}`),
  getFinguardRiskAnalytics: (scope?: 'personal' | 'all') =>
    request<any>(`/finguard/risk-analytics${scope ? `?scope=${scope}` : ''}`),
  getFinguardPredictions: (scope?: 'personal' | 'all', limit = 50) =>
    request<any>(`/finguard/predictions?limit=${limit}${scope ? `&scope=${scope}` : ''}`),
  scoreFinguardTransaction: (data: {
    customer_reference: string;
    amount: number;
    channel: string;
    transaction_type: string;
    recipient_id?: string;
    timestamp?: string;
  }) =>
    request<any>('/finguard/score-transaction', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  getFinguardCustomers: (scope?: 'personal' | 'all') =>
    request<any>(`/finguard/customers${scope ? `?scope=${scope}` : ''}`),
  getFinguardAccounts: (scope?: 'personal' | 'all') =>
    request<any>(`/finguard/accounts${scope ? `?scope=${scope}` : ''}`),
  getFinguardModels: () => request<any>('/finguard/models'),
  trainFinguardBenchmark: () =>
    request<any>('/finguard/models/train-benchmark', { method: 'POST' }),
  approveFinguardModel: (id: string, approval_status: string, is_active: boolean) =>
    request<any>(`/finguard/models/${id}/approve`, {
      method: 'PATCH',
      body: JSON.stringify({ approval_status, is_active }),
    }),
  getFinguardRules: () => request<any>('/finguard/rules'),
  updateFinguardRule: (
    rule_id: string,
    payload: { enabled?: boolean; threshold_value?: number; severity?: string; reason: string }
  ) =>
    request<any>(`/finguard/rules/${rule_id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  getFinguardNotifications: (scope?: 'personal' | 'all') =>
    request<any>(`/finguard/notifications${scope ? `?scope=${scope}` : ''}`),
  acknowledgeFinguardNotification: (id: string) =>
    request<any>(`/finguard/notifications/${id}/acknowledge`, { method: 'POST' }),
};
