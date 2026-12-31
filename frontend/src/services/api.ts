import {
  AblationComparisonItem,
  BenchmarkCase,
  BenchmarkDatasetMeta,
  ConnectorStatus,
  ConnectorSyncResponse,
  CrossDomainPropagationResult,
  DocumentMetadata,
  DocumentUploadResponse,
  EntityResolutionResult,
  EvidenceSearchResult,
  ExperimentRecord,
  FinancialAnalysisReport,
  GraphNodeDetail,
  GraphStatistics,
  GraphTopology,
  HealthStatus,
  InventoryRecord,
  Investigation,
  InvestigationResults,
  LLMConfigSnapshot,
  LLMConfigUpdatePayload,
  LLMStreamDone,
  LLMStreamMeta,
  StreamCitation,
  DataSourcePreview,
  DataSourceIngestResult,
  UploadedDataSource,
  DataSourceRecord,
  EvidenceContextResponse,
  SynthesisFeedbackResponse,
  EvaluationSummary,
  ScenarioSnapshot,
  SnapshotCompareResponse,
  SynthesisRunSummary,
  SynthesisRunDetail,
  AdminUserRecord,
  AuditLogEntry,
  BackupStatus,
  CompanyWorkspace,
  DatasetSchemaField,
  ExecutiveSummary,
  PdfSuggestion,
  ValidationSummary,
  OperationalAnalysisReport,
  ScenarioBenchmarkItem,
  ScenarioComparisonResult,
  ScenarioParameters,
  ScenarioSimulationResult,
  SupplierRecord,
  SupplierRiskReport,
  TraversalResult,
} from '../types';

const _rawApiBase = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
export const API_BASE = _rawApiBase
  ? (_rawApiBase.endsWith('/api/v1') ? _rawApiBase : `${_rawApiBase}/api/v1`)
  : '/api/v1';

const ACCESS_KEY = 'nexus_access_token';
const REFRESH_KEY = 'nexus_refresh_token';
const COMPANY_KEY = 'nexus_active_company_id';

export function getActiveCompanyId(): string | null {
  try {
    return localStorage.getItem(COMPANY_KEY);
  } catch {
    return null;
  }
}

export function setActiveCompanyId(companyId: string | null) {
  try {
    if (companyId) localStorage.setItem(COMPANY_KEY, companyId);
    else localStorage.removeItem(COMPANY_KEY);
  } catch {
    // ignore storage restriction
  }
}

function attachCompanyHeader(headers: Headers) {
  const cid = getActiveCompanyId();
  if (cid && !headers.has('X-Company-Id')) {
    headers.set('X-Company-Id', cid);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getStoredAccessToken(): string | null {
  try {
    return localStorage.getItem(ACCESS_KEY);
  } catch {
    return null;
  }
}

export function setAuthTokens(access: string | null, refresh: string | null) {
  try {
    if (access) localStorage.setItem(ACCESS_KEY, access);
    else localStorage.removeItem(ACCESS_KEY);
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
    else localStorage.removeItem(REFRESH_KEY);
  } catch {
    // ignore storage restriction
  }
}

async function tryRefreshToken(): Promise<boolean> {
  try {
    const refresh = localStorage.getItem(REFRESH_KEY);
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    setAuthTokens(data.access_token, data.refresh_token);
    return true;
  } catch {
    return false;
  }
}

async function request<T>(path: string, init?: RequestInit, retryOn401 = true): Promise<T> {
  const token = getStoredAccessToken();
  const headers = new Headers(init?.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  attachCompanyHeader(headers);

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: 'include',
  });

  if (res.status === 401 && retryOn401 && !path.startsWith('/auth/')) {
    const refreshed = await tryRefreshToken();
    if (refreshed) {
      return request<T>(path, init, false);
    }
    if (typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('nexus:auth-required'));
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        detail = typeof errBody.detail === 'string' ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // keep default detail
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  fetchHealth: (): Promise<HealthStatus> => request<HealthStatus>('/health'),

  fetchFinancialAnalysis: (statement?: Record<string, unknown>): Promise<FinancialAnalysisReport> =>
    request<FinancialAnalysisReport>('/analytics/financial', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: statement ? JSON.stringify(statement) : undefined,
    }),

  fetchSupplierRisk: (suppliers?: SupplierRecord[]): Promise<SupplierRiskReport> =>
    request<SupplierRiskReport>('/analytics/suppliers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: suppliers ? JSON.stringify(suppliers) : undefined,
    }),

  fetchOperationalReport: (inventory?: InventoryRecord[]): Promise<OperationalAnalysisReport> =>
    request<OperationalAnalysisReport>('/analytics/operational', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: inventory ? JSON.stringify(inventory) : undefined,
    }),

  fetchDefaultDatasets: (): Promise<{
    financial_sample: Record<string, unknown>;
    suppliers: SupplierRecord[];
    inventory: InventoryRecord[];
  }> => request('/analytics/datasets/default'),

  fetchPropagation: (supplierId = 'SUP-001', disruptionDays = 45): Promise<CrossDomainPropagationResult> =>
    request<CrossDomainPropagationResult>('/analytics/propagation', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ supplier_id: supplierId, disruption_days: disruptionDays }),
    }),

  runScenario: (params: ScenarioParameters, investigationId?: string): Promise<ScenarioSimulationResult> => {
    const qs = investigationId ? `?investigation_id=${encodeURIComponent(investigationId)}` : '';
    return request<ScenarioSimulationResult>(`/scenarios/run${qs}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
  },

  compareScenarios: (scenarios: ScenarioParameters[]): Promise<ScenarioComparisonResult> =>
    request<ScenarioComparisonResult>('/scenarios/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenarios }),
    }),

  fetchGraphTopology: (limitNodes = 200, limitEdges = 500): Promise<GraphTopology> =>
    request<GraphTopology>(`/graph/topology?limit_nodes=${limitNodes}&limit_edges=${limitEdges}`),

  fetchGraphStatistics: (): Promise<GraphStatistics> =>
    request<GraphStatistics>('/graph/statistics'),

  fetchGraphNode: (entityId: string): Promise<GraphNodeDetail> =>
    request<GraphNodeDetail>(`/graph/nodes/${encodeURIComponent(entityId)}`),

  traceGraphEntity: (
    entityId: string,
    direction: 'downstream' | 'upstream' | 'both' = 'downstream',
    maxDepth = 6
  ): Promise<TraversalResult> =>
    request<TraversalResult>(
      `/graph/trace/${encodeURIComponent(entityId)}?direction=${direction}&max_depth=${maxDepth}`
    ),

  resolveGraphEntity: (query: string): Promise<EntityResolutionResult> =>
    request<EntityResolutionResult>('/graph/resolve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query }),
    }),

  rebuildGraph: (): Promise<{ status: string; nodes_created: number; edges_created: number }> =>
    request('/graph/build', { method: 'POST' }),

  fetchInvestigations: (): Promise<Investigation[]> =>
    request<Investigation[]>('/investigations'),

  createInvestigation: (payload: {
    title: string;
    description?: string;
    target_entity: string;
    scenario_parameters?: Record<string, unknown>;
  }): Promise<Investigation> =>
    request<Investigation>('/investigations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  runInvestigation: (id: string, asyncMode = false): Promise<{ investigation_id: string; status: string }> =>
    request(`/investigations/${encodeURIComponent(id)}/run${asyncMode ? '?async_mode=true' : ''}`, {
      method: 'POST',
    }),

  fetchInvestigationAgents: (id: string): Promise<{ investigation_id: string; tasks: Array<Record<string, unknown>> }> =>
    request(`/investigations/${encodeURIComponent(id)}/agents`),

  fetchInvestigationResults: (id: string): Promise<InvestigationResults> =>
    request<InvestigationResults>(`/investigations/${encodeURIComponent(id)}/results`),

  fetchDocuments: (): Promise<DocumentMetadata[]> =>
    request<DocumentMetadata[]>('/documents'),

  uploadDocument: (file: File, entityAssociation = 'Apex Global Technologies'): Promise<DocumentUploadResponse> => {
    const form = new FormData();
    form.append('file', file);
    form.append('entity_association', entityAssociation);
    return request<DocumentUploadResponse>('/documents/upload', {
      method: 'POST',
      body: form,
    });
  },

  deleteDocument: (docId: string): Promise<{ message: string }> =>
    request(`/documents/${encodeURIComponent(docId)}`, { method: 'DELETE' }),

  searchEvidence: (query: string, topK = 5): Promise<EvidenceSearchResult[]> =>
    request<EvidenceSearchResult[]>('/retrieval/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, top_k: topK, use_hybrid: true }),
    }),

  fetchConnectorsStatus: (): Promise<ConnectorStatus[]> =>
    request<ConnectorStatus[]>('/connectors/status'),

  syncConnector: (source: string, targetEntity = 'Apex Global Technologies'): Promise<ConnectorSyncResponse> =>
    request<ConnectorSyncResponse>(`/connectors/${encodeURIComponent(source)}/sync`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target_entity: targetEntity, query_params: {} }),
    }),

  // Evaluation & Benchmarks (Phase 7)
  fetchBenchmarkDatasets: (): Promise<BenchmarkDatasetMeta[]> =>
    request<BenchmarkDatasetMeta[]>('/evaluation/datasets'),

  fetchBenchmarkCases: (domain?: string): Promise<BenchmarkCase[]> =>
    request<BenchmarkCase[]>(`/evaluation/cases${domain ? `?domain=${encodeURIComponent(domain)}` : ''}`),

  runEvaluationExperiment: (payload: {
    configs: string[];
    domains?: string[];
    experiment_name?: string;
    top_k?: number;
  }): Promise<ExperimentRecord> =>
    request<ExperimentRecord>('/evaluation/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  fetchExperiments: (): Promise<ExperimentRecord[]> =>
    request<ExperimentRecord[]>('/evaluation/experiments'),

  fetchExperimentDetails: (experimentId: string): Promise<ExperimentRecord> =>
    request<ExperimentRecord>(`/evaluation/experiments/${encodeURIComponent(experimentId)}`),

  repeatExperiment: (experimentId: string): Promise<ExperimentRecord> =>
    request<ExperimentRecord>(`/evaluation/experiments/${encodeURIComponent(experimentId)}/repeat`, {
      method: 'POST',
    }),

  compareExperiments: (expA: string, expB: string): Promise<Record<string, unknown>> =>
    request(`/evaluation/compare-experiments?exp_a=${encodeURIComponent(expA)}&exp_b=${encodeURIComponent(expB)}`),

  runScenarioBenchmarks: (): Promise<ScenarioBenchmarkItem[]> =>
    request<ScenarioBenchmarkItem[]>('/evaluation/scenarios/run', { method: 'POST' }),

  runAblations: (): Promise<AblationComparisonItem[]> =>
    request<AblationComparisonItem[]>('/evaluation/ablations/run', { method: 'POST' }),

  // Authentication & RBAC
  fetchBootstrapStatus: (): Promise<{ needs_bootstrap: boolean; demo_login_enabled?: boolean }> =>
    request<{ needs_bootstrap: boolean; demo_login_enabled?: boolean }>('/auth/bootstrap-status', undefined, false),

  demoLogin: async () => {
    const data = await request<{ access_token: string; refresh_token: string; user: Record<string, unknown> }>(
      '/auth/demo-login',
      { method: 'POST' },
      false
    );
    setAuthTokens(data.access_token, data.refresh_token);
    return data;
  },

  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    requested_role?: string;
  }) =>
    request('/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  login: async (email: string, password: string) => {
    const data = await request<{ access_token: string; refresh_token: string; user: Record<string, unknown> }>(
      '/auth/login',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      },
      false
    );
    setAuthTokens(data.access_token, data.refresh_token);
    return data;
  },

  logout: async () => {
    try {
      await request('/auth/logout', { method: 'POST' }, false);
    } finally {
      setAuthTokens(null, null);
    }
  },

  fetchMe: () => request<{ id: string; email: string; full_name: string; role: string; permissions: string[] }>('/auth/me'),

  // LLM Runtime Switching & Token-by-Token SSE Streaming
  fetchLLMConfig: (probe = true): Promise<LLMConfigSnapshot> =>
    request<LLMConfigSnapshot>(`/llm/config?probe=${probe ? 'true' : 'false'}`),

  updateLLMConfig: (payload: LLMConfigUpdatePayload): Promise<LLMConfigSnapshot> =>
    request<LLMConfigSnapshot>('/llm/config', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  streamLLM: async (
    payload: {
      prompt: string;
      mode?: 'demo' | 'ollama' | 'cloud';
      cloud_provider?: 'gemini' | 'openai' | 'groq' | 'anthropic';
      model?: string;
      allow_fallback?: boolean;
      include_enterprise_context?: boolean;
      cloud_consent?: boolean;
      context?: Record<string, unknown>;
    },
    handlers: {
      onMeta?: (meta: LLMStreamMeta) => void;
      onCitations?: (citations: StreamCitation[]) => void;
      onToken: (token: string) => void;
      onDone?: (done: LLMStreamDone) => void;
      onError?: (message: string) => void;
    },
    signal?: AbortSignal
  ): Promise<void> => {
    const token = getStoredAccessToken();
    const headers = new Headers({ 'Content-Type': 'application/json' });
    if (token) headers.set('Authorization', `Bearer ${token}`);
    attachCompanyHeader(headers);

    let res = await fetch(`${API_BASE}/llm/stream`, {
      method: 'POST',
      headers,
      credentials: 'include',
      body: JSON.stringify(payload),
      signal,
    });

    if (res.status === 401) {
      const refreshed = await tryRefreshToken();
      if (refreshed) {
        const retryToken = getStoredAccessToken();
        if (retryToken) headers.set('Authorization', `Bearer ${retryToken}`);
        res = await fetch(`${API_BASE}/llm/stream`, {
          method: 'POST',
          headers,
          credentials: 'include',
          body: JSON.stringify(payload),
          signal,
        });
      }
    }

    if (!res.ok) {
      let detail = `Stream request failed (${res.status})`;
      try {
        const body = await res.json();
        if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      } catch {
        // keep default detail
      }
      throw new ApiError(res.status, detail);
    }

    if (!res.body) {
      throw new Error('ReadableStream not supported by browser response.');
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() ?? '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith('data:')) continue;
          const raw = trimmed.slice(5).trim();
          if (!raw) continue;
          try {
            const parsed = JSON.parse(raw);
            if (parsed.meta) handlers.onMeta?.(parsed.meta as LLMStreamMeta);
            else if (Array.isArray(parsed.citations)) handlers.onCitations?.(parsed.citations as StreamCitation[]);
            else if (typeof parsed.token === 'string') handlers.onToken(parsed.token);
            else if (parsed.error) handlers.onError?.(String(parsed.error));
            else if (parsed.done) handlers.onDone?.(parsed as LLMStreamDone);
          } catch {
            // skip malformed SSE chunk
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  },

  // Module 1: Real File Upload -> Live Ingestion
  previewDataSource: (file: File): Promise<DataSourcePreview> => {
    const form = new FormData();
    form.append('file', file);
    return request<DataSourcePreview>('/data-sources/preview', {
      method: 'POST',
      body: form,
    });
  },

  ingestDataSource: (file: File, columnMapping?: Record<string, string>): Promise<DataSourceIngestResult> => {
    const form = new FormData();
    form.append('file', file);
    if (columnMapping && Object.keys(columnMapping).length > 0) {
      form.append('column_mapping', JSON.stringify(columnMapping));
    }
    return request<DataSourceIngestResult>('/data-sources/ingest', {
      method: 'POST',
      body: form,
    });
  },

  fetchDataSources: (): Promise<UploadedDataSource[]> =>
    request<UploadedDataSource[]>('/data-sources'),

  fetchDataSourceRecords: (
    sourceId: string,
    pageOrRow?: string
  ): Promise<{ source: UploadedDataSource; total: number; records: DataSourceRecord[] }> =>
    request(
      `/data-sources/${encodeURIComponent(sourceId)}/records${
        pageOrRow ? `?page_or_row=${encodeURIComponent(pageOrRow)}` : ''
      }`
    ),

  deleteDataSource: (sourceId: string): Promise<{ message: string }> =>
    request(`/data-sources/${encodeURIComponent(sourceId)}`, { method: 'DELETE' }),

  // Module 2: Clickable Evidence Citations -> Feedback
  fetchEvidenceContext: (evidenceId: string): Promise<EvidenceContextResponse> =>
    request<EvidenceContextResponse>(`/evidence/${encodeURIComponent(evidenceId)}/context`),

  submitSynthesisFeedback: (payload: {
    run_id: string;
    evidence_id?: string | null;
    rating: 'up' | 'down';
    reason_tag?: string | null;
    comment?: string | null;
  }): Promise<SynthesisFeedbackResponse> =>
    request<SynthesisFeedbackResponse>('/evaluation/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  fetchEvaluationSummary: (): Promise<EvaluationSummary> =>
    request<EvaluationSummary>('/evaluation/summary'),

  // Module 3: Scenario Snapshots, Comparison & Report Export
  fetchScenarioSnapshots: (): Promise<ScenarioSnapshot[]> =>
    request<ScenarioSnapshot[]>('/scenarios/snapshots'),

  saveScenarioSnapshot: (payload: {
    name: string;
    description?: string | null;
    parameters_json: Record<string, unknown>;
    metrics_json: Record<string, unknown>;
    narrative_report?: string | null;
  }): Promise<ScenarioSnapshot> =>
    request<ScenarioSnapshot>('/scenarios/snapshots', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  deleteScenarioSnapshot: (snapshotId: string): Promise<{ message: string; id: string }> =>
    request(`/scenarios/snapshots/${encodeURIComponent(snapshotId)}`, { method: 'DELETE' }),

  compareScenarioSnapshots: (snapshotAId: string, snapshotBId: string): Promise<SnapshotCompareResponse> =>
    request<SnapshotCompareResponse>('/scenarios/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ snapshot_a_id: snapshotAId, snapshot_b_id: snapshotBId }),
    }),

  exportReport: async (payload: {
    format: 'pdf' | 'md' | 'csv';
    title: string;
    snapshot_a_id?: string | null;
    snapshot_b_id?: string | null;
    narrative_text?: string | null;
    run_id?: string | null;
  }): Promise<{ blob: Blob; filename: string }> => {
    const token = getStoredAccessToken();
    const headers = new Headers({ 'Content-Type': 'application/json' });
    if (token) headers.set('Authorization', `Bearer ${token}`);
    attachCompanyHeader(headers);
    const res = await fetch(`${API_BASE}/reports/export`, {
      method: 'POST',
      headers,
      credentials: 'include',
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let detail = `Export failed (${res.status})`;
      try {
        const body = await res.json();
        if (body?.detail) detail = String(body.detail);
      } catch {
        // ignore
      }
      throw new ApiError(res.status, detail);
    }
    const cd = res.headers.get('Content-Disposition') || '';
    const match = /filename="?([^";]+)"?/.exec(cd);
    const filename = match ? match[1] : `nexusai_report.${payload.format}`;
    return { blob: await res.blob(), filename };
  },

  // Module 4: Saved Synthesis Runs History
  fetchSynthesisRuns: (q?: string, limit = 30): Promise<SynthesisRunSummary[]> => {
    const params = new URLSearchParams();
    if (q && q.trim()) params.set('q', q.trim());
    params.set('limit', String(limit));
    return request<SynthesisRunSummary[]>(`/llm/runs?${params.toString()}`);
  },

  fetchSynthesisRun: (runId: string): Promise<SynthesisRunDetail> =>
    request<SynthesisRunDetail>(`/llm/runs/${encodeURIComponent(runId)}`),

  deleteSynthesisRun: (runId: string): Promise<{ message: string; id: string }> =>
    request(`/llm/runs/${encodeURIComponent(runId)}`, { method: 'DELETE' }),

  // Admin Governance, Audit Log & SQLite Backup
  // Company Workspaces & Isolation
  fetchCompanies: (): Promise<CompanyWorkspace[]> =>
    request<CompanyWorkspace[]>('/companies'),

  fetchExecutiveSummary: (params?: {
    period?: string | null;
    supplier_id?: string | null;
    disruption_days?: number;
  }): Promise<ExecutiveSummary> => {
    const sp = new URLSearchParams();
    if (params?.period) sp.set('period', params.period);
    if (params?.supplier_id) sp.set('supplier_id', params.supplier_id);
    if (params?.disruption_days) sp.set('disruption_days', String(params.disruption_days));
    const qs = sp.toString();
    return request<ExecutiveSummary>(`/analytics/summary${qs ? `?${qs}` : ''}`);
  },

  downloadSummaryPdf: async (params?: {
    period?: string | null;
    supplier_id?: string | null;
    disruption_days?: number;
  }): Promise<{ blob: Blob; filename: string }> => {
    const sp = new URLSearchParams();
    if (params?.period) sp.set('period', params.period);
    if (params?.supplier_id) sp.set('supplier_id', params.supplier_id);
    if (params?.disruption_days) sp.set('disruption_days', String(params.disruption_days));
    const token = getStoredAccessToken();
    const headers = new Headers();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    attachCompanyHeader(headers);
    const res = await fetch(`${API_BASE}/reports/summary-pdf?${sp.toString()}`, {
      method: 'GET',
      headers,
      credentials: 'include',
    });
    if (!res.ok) throw new ApiError(res.status, `Summary PDF export failed (${res.status})`);
    const cd = res.headers.get('Content-Disposition') || '';
    const match = /filename="?([^";]+)"?/.exec(cd);
    return { blob: await res.blob(), filename: match ? match[1] : 'nexusai_summary.pdf' };
  },

  createCompany: (payload: { name: string; default_currency?: string }): Promise<CompanyWorkspace> =>
    request<CompanyWorkspace>('/companies', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  setCompanyCloudConsent: (companyId: string, consent: boolean): Promise<CompanyWorkspace> =>
    request<CompanyWorkspace>(`/companies/${encodeURIComponent(companyId)}/cloud-consent`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ consent }),
    }),

  // Typed Dataset Schemas, Templates & PDF Suggestions
  fetchDatasetSchemas: (): Promise<{
    dataset_types: string[];
    schemas: Record<string, DatasetSchemaField[]>;
  }> => request('/data-sources/schemas'),

  downloadDatasetTemplate: async (
    datasetType: string,
    format: 'csv' | 'xlsx' = 'csv'
  ): Promise<{ blob: Blob; filename: string }> => {
    const token = getStoredAccessToken();
    const headers = new Headers();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    attachCompanyHeader(headers);
    const res = await fetch(
      `${API_BASE}/data-sources/templates/${encodeURIComponent(datasetType)}?format=${format}`,
      { method: 'GET', headers, credentials: 'include' }
    );
    if (!res.ok) throw new ApiError(res.status, `Template download failed (${res.status})`);
    return {
      blob: await res.blob(),
      filename: `nexusai_${datasetType}_template.${format}`,
    };
  },

  previewTypedDataSource: (
    file: File,
    datasetType?: string,
    columnMapping?: Record<string, string>
  ): Promise<DataSourcePreview & { validation?: ValidationSummary | null; dataset_type?: string | null; pdf_suggestions_preview?: Array<Record<string, unknown>> }> => {
    const form = new FormData();
    form.append('file', file);
    if (datasetType) form.append('dataset_type', datasetType);
    if (columnMapping && Object.keys(columnMapping).length > 0) {
      form.append('column_mapping', JSON.stringify(columnMapping));
    }
    return request('/data-sources/preview', { method: 'POST', body: form });
  },

  ingestTypedDataSource: (
    file: File,
    mapping: Record<string, string>,
    datasetType?: string
  ): Promise<DataSourceIngestResult & { typed_rows_written?: number; pdf_suggestions_created?: number; dataset_type?: string }> => {
    const form = new FormData();
    form.append('file', file);
    form.append('column_mapping', JSON.stringify(mapping));
    if (datasetType) form.append('dataset_type', datasetType);
    return request('/data-sources/ingest', { method: 'POST', body: form });
  },

  fetchPdfSuggestions: (status?: string): Promise<PdfSuggestion[]> => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : '';
    return request<PdfSuggestion[]>(`/data-sources/suggestions${qs}`);
  },

  confirmPdfSuggestion: (
    id: string,
    payload?: { value?: string; period?: string; currency?: string }
  ): Promise<PdfSuggestion> =>
    request<PdfSuggestion>(`/data-sources/suggestions/${encodeURIComponent(id)}/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload || {}),
    }),

  rejectPdfSuggestion: (id: string): Promise<PdfSuggestion> =>
    request<PdfSuggestion>(`/data-sources/suggestions/${encodeURIComponent(id)}/reject`, {
      method: 'POST',
    }),

  fetchAdminUsers: (): Promise<AdminUserRecord[]> =>
    request<AdminUserRecord[]>('/admin/users'),

  createAdminUser: (payload: {
    email: string;
    full_name: string;
    password: string;
    role: 'ADMIN' | 'ANALYST' | 'VIEWER';
  }): Promise<AdminUserRecord> =>
    request<AdminUserRecord>('/admin/users', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  updateAdminUser: (
    userId: string,
    payload: { role?: 'ADMIN' | 'ANALYST' | 'VIEWER'; is_active?: boolean }
  ): Promise<AdminUserRecord> =>
    request<AdminUserRecord>(`/admin/users/${encodeURIComponent(userId)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  resetAdminUserPassword: (userId: string, newPassword: string): Promise<{ message: string; id: string }> =>
    request(`/admin/users/${encodeURIComponent(userId)}/reset-password`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ new_password: newPassword }),
    }),

  fetchAuditLogs: (params?: { q?: string; action?: string; limit?: number }): Promise<AuditLogEntry[]> => {
    const sp = new URLSearchParams();
    if (params?.q?.trim()) sp.set('q', params.q.trim());
    if (params?.action?.trim()) sp.set('action', params.action.trim());
    sp.set('limit', String(params?.limit ?? 100));
    return request<AuditLogEntry[]>(`/admin/audit-logs?${sp.toString()}`);
  },

  exportAuditLogsCsv: async (params?: { q?: string; action?: string }): Promise<{ blob: Blob; filename: string }> => {
    const sp = new URLSearchParams();
    if (params?.q?.trim()) sp.set('q', params.q.trim());
    if (params?.action?.trim()) sp.set('action', params.action.trim());
    const token = getStoredAccessToken();
    const headers = new Headers();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const res = await fetch(`${API_BASE}/admin/audit-logs/export?${sp.toString()}`, {
      method: 'GET',
      headers,
      credentials: 'include',
    });
    if (!res.ok) throw new ApiError(res.status, `Audit export failed (${res.status})`);
    const cd = res.headers.get('Content-Disposition') || '';
    const match = /filename="?([^";]+)"?/.exec(cd);
    return { blob: await res.blob(), filename: match ? match[1] : 'nexusai-audit-logs.csv' };
  },

  fetchBackupStatus: (): Promise<BackupStatus> =>
    request<BackupStatus>('/admin/backup/status'),

  downloadSqliteBackup: async (): Promise<{ blob: Blob; filename: string }> => {
    const token = getStoredAccessToken();
    const headers = new Headers();
    if (token) headers.set('Authorization', `Bearer ${token}`);
    const res = await fetch(`${API_BASE}/admin/backup/sqlite`, {
      method: 'GET',
      headers,
      credentials: 'include',
    });
    if (!res.ok) {
      let detail = `Backup download failed (${res.status})`;
      try {
        const body = await res.json();
        if (body?.detail) detail = String(body.detail);
      } catch {
        // ignore
      }
      throw new ApiError(res.status, detail);
    }
    const cd = res.headers.get('Content-Disposition') || '';
    const match = /filename="?([^";]+)"?/.exec(cd);
    return { blob: await res.blob(), filename: match ? match[1] : 'nexusai-backup.db' };
  },
};
