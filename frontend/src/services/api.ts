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
  OperationalAnalysisReport,
  ScenarioBenchmarkItem,
  ScenarioComparisonResult,
  ScenarioParameters,
  ScenarioSimulationResult,
  SupplierRecord,
  SupplierRiskReport,
  TraversalResult,
} from '../types';

export const API_BASE = '/api/v1';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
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
};
