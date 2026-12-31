export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type NavTab =
  | 'summary'
  | 'overview'
  | 'investigations'
  | 'financial'
  | 'suppliers'
  | 'operations'
  | 'graph'
  | 'scenarios'
  | 'reports'
  | 'data-sources'
  | 'evaluation'
  | 'settings';

export interface HealthServiceStatus {
  status: string;
  details?: string;
}

export interface HealthStatus {
  status: string;
  project: string;
  version: string;
  demo_mode: boolean;
  environment: string;
  services: {
    database: HealthServiceStatus;
    knowledge_graph: HealthServiceStatus;
    llm_engine: HealthServiceStatus;
    vector_store?: HealthServiceStatus;
  };
}

export interface MetricResult {
  value: number | null;
  is_available: boolean;
  status?: 'calculated' | 'cannot_calculate' | string;
  unit: string;
  formula: string;
  explanation: string;
  missing_fields?: string[];
  inputs_used?: Record<string, unknown>;
  sources?: Array<{ filename: string; page_or_row: string; field: string }>;
  assumptions?: string[];
  risk_signal?: string | null;
}

export interface CompanyWorkspace {
  id: string;
  name: string;
  slug: string;
  is_demo: boolean;
  default_currency: string;
  cloud_ai_consent: boolean;
  cloud_ai_consent_by?: string | null;
  cloud_ai_consent_at?: string | null;
  my_role?: string | null;
  dataset_counts: {
    suppliers: number;
    inventory: number;
    financials: number;
    links: number;
    pending_pdf_suggestions: number;
  };
  created_by?: string | null;
  created_at: string;
}

export interface DatasetSchemaField {
  key: string;
  label: string;
  type: string;
  required: boolean;
  example: string | number | boolean;
}

export interface ValidationIssue {
  row: string;
  column: string;
  code: string;
  message: string;
}

export interface ValidationSummary {
  is_valid: boolean;
  errors: ValidationIssue[];
  warnings: ValidationIssue[];
  error_count: number;
  warning_count: number;
  missing_field_summary: Record<string, number>;
  detected_currency: string | null;
  detected_units: string[];
}

export interface PdfSuggestion {
  id: string;
  company_id: string;
  source_id: string;
  filename: string;
  page_ref: string;
  target_dataset: string;
  field_name: string;
  suggested_value: string;
  excerpt?: string | null;
  currency?: string | null;
  period?: string | null;
  status: 'pending' | 'confirmed' | 'rejected' | string;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  created_at: string;
}

export interface SummaryMetricEntry {
  key: string;
  label: string;
  value: number | null;
  previous_value: number | null;
  abs_delta: number | null;
  pct_delta: number | null;
  status: 'calculated' | 'cannot_calculate' | string;
  unit: string;
  currency: string;
  period: string | null;
  previous_period: string | null;
  formula: string;
  source_file: string | null;
  source_row: string | null;
  assumptions: string[];
  missing_fields: string[];
  plain_explanation: string;
}

export interface SummaryEstimatedLoss {
  is_estimate: boolean;
  label: string;
  status: 'calculated' | 'cannot_calculate' | string;
  supplier_id: string | null;
  supplier_name: string | null;
  disruption_days: number;
  part_id: string | null;
  part_name: string | null;
  product_name: string | null;
  buffer_days: number | null;
  net_downtime_days: number | null;
  estimated_revenue_at_risk: number | null;
  currency: string;
  period: string | null;
  formula: string;
  source_file: string | null;
  source_row: string | null;
  sources: Array<{ filename: string; page_or_row: string }>;
  assumptions: string[];
  missing_fields: string[];
}

export interface SummaryTrendPoint {
  period: string;
  revenue: number | null;
  profit_or_loss: number | null;
  cash: number | null;
  debt: number | null;
  currency: string;
}

export interface SummaryRiskPathHop {
  step: number;
  label: string;
  entity: string;
  detail: string;
  tone: 'critical' | 'warning' | 'positive' | string;
}

export interface ExecutiveSummary {
  company_id: string;
  company_name: string;
  is_demo: boolean;
  currency: string;
  selected_period: string | null;
  previous_period: string | null;
  available_periods: string[];
  available_suppliers: Array<{
    supplier_id: string;
    name: string;
    country: string;
    criticality_score: number;
    criticality_tier: string;
    single_source: boolean;
    lead_time_days: number;
    spend_share_pct: number;
  }>;
  cause_verified: boolean;
  causal_note: string;
  answers: {
    what_happened: string;
    how_much_money: string;
    why: string;
    what_should_we_do: string[];
  };
  actual_results: {
    revenue: SummaryMetricEntry;
    profit_or_loss: SummaryMetricEntry;
    cash: SummaryMetricEntry;
    debt: SummaryMetricEntry;
    current_ratio: SummaryMetricEntry;
  };
  estimated_loss: SummaryEstimatedLoss;
  trend: SummaryTrendPoint[];
  risk_path: SummaryRiskPathHop[];
  missing_data: string[];
}

export interface AltmanZScoreOutput {
  z_score: number | null;
  is_available: boolean;
  model_type: string;
  zone: string;
  x1_working_capital_to_assets?: number | null;
  x2_retained_earnings_to_assets?: number | null;
  x3_ebit_to_assets?: number | null;
  x4_equity_to_liabilities?: number | null;
  x5_sales_to_assets?: number | null;
  formula: string;
  interpretation: string;
  limitations: string[];
}

export interface FinancialAnalysisReport {
  entity_name: string;
  period: string;
  liquidity: {
    working_capital: MetricResult;
    current_ratio: MetricResult;
    quick_ratio: MetricResult;
    cash_ratio: MetricResult;
    liquidity_health_summary: string;
  };
  profitability: {
    gross_profit_margin: MetricResult;
    operating_profit_margin: MetricResult;
    net_profit_margin: MetricResult;
    return_on_assets: MetricResult;
    return_on_equity: MetricResult;
    profitability_health_summary: string;
  };
  efficiency: {
    days_sales_outstanding: MetricResult;
    days_inventory_outstanding: MetricResult;
    days_payable_outstanding: MetricResult;
    cash_conversion_cycle: MetricResult;
    efficiency_summary: string;
  };
  solvency: {
    debt_to_equity: MetricResult;
    debt_to_assets: MetricResult;
    solvency_summary: string;
  };
  altman_z_score: AltmanZScoreOutput;
  composite_financial_risk_score: number | null;
  risk_level: RiskLevel | 'CANNOT_CALCULATE';
  key_vulnerabilities: string[];
  company_id?: string | null;
  is_demo?: boolean | null;
  currency?: string | null;
  data_status?: 'ok' | 'partial' | 'missing_data' | string;
  missing_inputs?: string[];
  sources?: Array<{ filename: string; page_or_row: string; field: string }>;
  assumptions?: string[];
}

export interface SupplierRecord {
  supplier_id: string;
  name: string;
  tier: number;
  country: string;
  category: string;
  lead_time_days: number;
  single_source: boolean;
  financial_rating: string;
  reliability_score: number;
  annual_spend_usd: number;
  criticality: RiskLevel;
}

export interface SupplierRiskItem {
  supplier_id: string;
  name: string;
  spend_share_pct: number;
  hhi_contribution: number;
  criticality_score: number;
  criticality_tier: RiskLevel;
  single_source: boolean;
  country: string;
  lead_time_days: number;
  risk_factors: string[];
}

export interface GeographicConcentration {
  country: string;
  supplier_count: number;
  total_spend_usd: number;
  spend_share_pct: number;
  risk_level: string;
}

export interface SupplierRiskReport {
  total_suppliers: number;
  total_annual_spend_usd: number;
  herfindahl_hirschman_index: number;
  hhi_market_concentration: string;
  single_source_count: number;
  single_source_spend_usd: number;
  single_source_spend_pct: number;
  geographic_distribution: GeographicConcentration[];
  supplier_rankings: SupplierRiskItem[];
  top_critical_suppliers: string[];
  risk_summary: string;
}

export interface InventoryRecord {
  part_id: string;
  part_name: string;
  supplier_id: string;
  safety_stock_units: number;
  current_stock_units: number;
  daily_consumption_units: number;
  reorder_lead_time_days: number;
  unit_cost_usd: number;
  finished_product: string;
  daily_revenue_impact_usd: number;
}

export interface PartOperationalRisk {
  part_id: string;
  part_name: string;
  supplier_id: string;
  finished_product: string;
  days_of_supply: number;
  safety_stock_deficit_units: number;
  reorder_point_units: number;
  lead_time_exposure_days: number;
  stockout_probability_30d: number;
  is_bottleneck: boolean;
  daily_revenue_exposure_usd: number;
  status: string;
}

export interface OperationalAnalysisReport {
  total_parts_analyzed: number;
  critical_bottleneck_part: string | null;
  minimum_days_of_supply: number;
  total_safety_stock_units: number;
  inventory_valuation_usd: number;
  parts_at_stockout_risk: PartOperationalRisk[];
  assembly_downtime_threat_days: number;
  operational_health_summary: string;
}

export interface ScenarioParameters {
  scenario_name: string;
  scenario_type: string;
  affected_supplier_id?: string | null;
  disruption_duration_days: number;
  material_price_increase_pct: number;
  expedited_shipping_cost_usd: number;
  demand_fluctuation_pct: number;
  alternative_supplier_available: boolean;
  alternative_supplier_cost_premium_pct: number;
  alternative_supplier_lead_time_delay_days: number;
}

export interface SimulationMetrics {
  production_downtime_days: number;
  units_lost: number;
  revenue_loss_usd: number;
  cogs_impact_usd: number;
  gross_profit_usd: number;
  net_income_usd: number;
  working_capital_usd: number;
  cash_balance_usd: number;
  current_ratio: number;
}

export interface ScenarioSimulationResult {
  scenario_name: string;
  scenario_type: string;
  parameters: ScenarioParameters;
  bottleneck_part_id: string;
  bottleneck_part_name: string;
  available_buffer_days: number;
  net_downtime_days: number;
  baseline: SimulationMetrics;
  stressed: SimulationMetrics;
  delta_revenue_usd: number;
  delta_revenue_pct: number;
  delta_net_income_usd: number;
  delta_net_income_pct: number;
  delta_working_capital_usd: number;
  liquidity_impact_assessment: string;
  mitigation_options: string[];
}

export interface ScenarioComparisonResult {
  total_scenarios: number;
  scenarios: ScenarioSimulationResult[];
  most_severe_scenario: string;
  most_resilient_scenario: string;
  comparison_summary: string;
  assumptions: string[];
  missing_data: string[];
}

export interface PropagationHop {
  hop_order: number;
  domain: string;
  entity_id: string;
  entity_name: string;
  metric_impact: string;
  quantitative_delta: string;
  confidence: number;
  explanation: string;
  provenance_type?: ProvenanceType;
  evidence_ids?: string[];
}

export interface CrossDomainPropagationResult {
  origin_supplier_id: string;
  origin_supplier_name: string;
  found: boolean;
  trigger_event: string;
  propagation_chain: PropagationHop[];
  total_financial_exposure_usd: number;
  impacted_products: string[];
  impacted_components: string[];
  root_cause_summary: string;
  assumptions: string[];
  missing_inputs: string[];
}

export type ProvenanceType = 'SOURCE_SUPPORTED' | 'CALCULATED' | 'INFERRED' | 'ASSUMED';

export interface EdgeProvenance {
  provenance_type: ProvenanceType;
  evidence_id?: string | null;
  source_doc_id?: string | null;
  rag_chunk_id?: string | null;
  connector_source?: string | null;
  dataset_name?: string | null;
  record_id?: string | null;
  supporting_text?: string | null;
  extraction_method: string;
  observation_mode: string;
  timestamp: string;
}

export interface GraphNode {
  id: string;
  canonical_id: string;
  node_type: string;
  name: string;
  aliases: string[];
  attributes: Record<string, unknown>;
  source_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface GraphEdge {
  id: string;
  source_id: string;
  target_id: string;
  relationship_type: string;
  attributes: Record<string, unknown>;
  evidence_ids: string[];
  provenance: EdgeProvenance;
  confidence_score: number;
  created_at: string;
}

export interface GraphStatistics {
  total_nodes: number;
  total_edges: number;
  node_counts_by_type: Record<string, number>;
  edge_counts_by_type: Record<string, number>;
  provenance_counts: Record<string, number>;
  connected_components: number;
  density: number;
}

export interface GraphTopology {
  schema_version: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  statistics: GraphStatistics;
  persisted_at?: string | null;
}

export interface GraphNodeDetail {
  node: GraphNode;
  incoming_edges: GraphEdge[];
  outgoing_edges: GraphEdge[];
  neighbors: GraphNode[];
}

export interface TraversalPath {
  ordered_nodes: GraphNode[];
  ordered_edges: GraphEdge[];
  hop_count: number;
  provenance_statuses: ProvenanceType[];
  evidence_ids: string[];
  min_confidence: number;
}

export interface TraversalResult {
  start_entity_id: string;
  resolved_canonical_id?: string | null;
  found: boolean;
  direction: string;
  max_depth: number;
  total_paths: number;
  paths: TraversalPath[];
  reachable_nodes: GraphNode[];
  message: string;
}

export interface EntityResolutionResult {
  query: string;
  resolved: boolean;
  resolution_status: string;
  canonical_id?: string | null;
  canonical_name?: string | null;
  node_type?: string | null;
  match_score: number;
  match_method: string;
  reason: string;
  candidates: Array<{
    canonical_id: string;
    name: string;
    node_type: string;
    score: number;
    match_method: string;
  }>;
}

export interface EvidenceItem {
  id: string;
  source_type: string;
  source_name: string;
  page_or_row?: string | null;
  extracted_text: string;
  claim_supported?: string;
  entity_associated?: string | null;
  verification_status?: string;
  confidence_score: number;
}

export interface SseAgentEvent {
  agent?: string;
  action?: string;
  status?: string;
  output?: string | null;
  confidence?: number;
  timestamp?: string;
  event?: string;
}

export interface Investigation {
  id: string;
  title: string;
  description?: string | null;
  target_entity: string;
  status: 'CREATED' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  risk_level?: RiskLevel | null;
  risk_score?: number | null;
  created_at: string;
  updated_at: string;
}

export interface InvestigationResults {
  investigation_id: string;
  status: string;
  target_entity?: string;
  risk_level?: RiskLevel | null;
  risk_score?: number | null;
  financial_findings?: FinancialAnalysisReport | null;
  supplier_findings?: SupplierRiskReport | null;
  operational_findings?: OperationalAnalysisReport | null;
  scenario_findings?: ScenarioSimulationResult | null;
  propagation_findings?: CrossDomainPropagationResult | null;
  evidence_references: EvidenceItem[];
  contradictions?: Array<{
    field: string;
    agent_a: string;
    claim_a: string;
    agent_b: string;
    claim_b: string;
    severity: string;
    resolution_note?: string;
  }>;
  verification_results?: {
    status: string;
    checks_passed?: string;
    evidence_count?: number;
    warnings?: number;
    reason?: string;
  } | null;
  final_report?: {
    report_id: string;
    investigation_id: string;
    target_company: string;
    generated_at: string;
    executive_summary: string;
    verification_status: string;
    critic_notes: string;
    financial_summary: Record<string, unknown>;
    supply_chain_summary: Record<string, unknown>;
    operational_summary: Record<string, unknown>;
    scenario_summary: Record<string, unknown>;
    propagation_chain: PropagationHop[];
    knowledge_graph_summary?: Record<string, unknown>;
    epistemic_breakdown?: {
      calculated_metrics: string[];
      assumptions: string[];
      missing_inputs: string[];
      inferences: string[];
    };
    recommendations: Array<{
      id: string;
      priority: string;
      action_title: string;
      action_details: string;
      estimated_cost_usd?: number;
      estimated_risk_reduction?: number;
      status: string;
      recommended_by?: string;
    }>;
    evidence_citations: Array<{
      source: string;
      page_or_row?: string;
      claim: string;
      confidence: number;
    }>;
  } | null;
  recommendations?: Array<{
    id: string;
    priority: string;
    action_title: string;
    action_details: string;
    status: string;
  }>;
}

export interface DocumentMetadata {
  doc_id: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  content_hash: string;
  total_chunks: number;
  total_pages_or_rows?: number | null;
  status: string;
  entity_association?: string | null;
  document_class: string;
  created_at: string;
  error_message?: string | null;
}

export interface DocumentUploadResponse {
  doc_id: string;
  filename: string;
  file_type: string;
  content_hash: string;
  total_chunks: number;
  status: string;
  sample_chunk?: string | null;
}

export interface EvidenceSearchResult {
  evidence_id: string;
  doc_id: string;
  doc_name: string;
  page_or_row: string;
  text: string;
  score: number;
  source_type: string;
  entity_associated?: string | null;
  retrieval_type: string;
  confidence_tier: string;
}

export interface ConnectorStatus {
  source_name: string;
  endpoint_url: string;
  is_available: boolean;
  is_demo_fallback: boolean;
  last_synced_at?: string | null;
  records_synced: number;
  status_message: string;
}

export interface ConnectorSyncResponse {
  source: string;
  endpoint: string;
  records_ingested: number;
  synced_at: string;
  is_demo_fallback: boolean;
  records: Array<Record<string, unknown>>;
}

export interface BenchmarkDatasetMeta {
  dataset_id: string;
  version: string;
  description: string;
  is_synthetic: boolean;
  total_cases: number;
  domain_breakdown: Record<string, number>;
}

export interface BenchmarkCase {
  case_id: string;
  domain: string;
  difficulty: string;
  question: string;
  expected_numbers: Record<string, number>;
  expected_risk_paths: string[];
  expected_missing_inputs: string[];
  expected_assumptions: string[];
}

export interface AggregateMetrics {
  config_id: string;
  total_cases: number;
  completed_cases: number;
  not_applicable_cases: number;
  failed_cases: number;
  completion_rate: number;
  error_rate: number;
  numerical_accuracy?: number | null;
  mean_absolute_error?: number | null;
  classification_accuracy?: number | null;
  retrieval_precision_at_k?: number | null;
  retrieval_recall_at_k?: number | null;
  retrieval_mrr?: number | null;
  retrieval_ndcg?: number | null;
  graph_path_precision?: number | null;
  graph_path_recall?: number | null;
  graph_path_completeness?: number | null;
  citation_coverage?: number | null;
  claim_support_rate?: number | null;
  unsupported_claim_rate?: number | null;
  assumption_disclosure_rate?: number | null;
  missing_data_disclosure_rate?: number | null;
  contradiction_detection_rate?: number | null;
  overall_score?: number | null;
  avg_latency_ms: number;
  total_tokens?: number | null;
  total_cost_usd?: number | null;
}

export interface CaseScoreBreakdown {
  case_id: string;
  domain: string;
  config_id: string;
  status: string;
  numerical_accuracy?: number | null;
  mean_absolute_error?: number | null;
  graph_path_recall?: number | null;
  citation_coverage?: number | null;
  contradiction_detection_rate?: number | null;
  overall_case_score?: number | null;
  latency_ms: number;
  output: {
    status: string;
    error_message?: string | null;
    predicted_numbers: Record<string, number>;
    qualitative_findings: string[];
    predicted_risk_paths: string[];
    retrieved_doc_ids: string[];
    citations: Array<Record<string, unknown>>;
    disclosed_missing_inputs: string[];
    disclosed_assumptions: string[];
    detected_contradictions: string[];
  };
}

export interface ExperimentRecord {
  experiment_id: string;
  experiment_name: string;
  status: string;
  created_at: string;
  completed_at?: string | null;
  benchmark_version: string;
  dataset_id: string;
  dataset_version: string;
  configs_evaluated: string[];
  model_name: string;
  provider: string;
  aggregate_metrics: Record<string, AggregateMetrics>;
  case_results: CaseScoreBreakdown[];
  runtime_ms: number;
  execution_errors: string[];
}

export interface AblationComparisonItem {
  ablation_id: string;
  name: string;
  baseline_variant: string;
  treatment_variant: string;
  baseline_metrics: AggregateMetrics;
  treatment_metrics: AggregateMetrics;
  delta_overall_score?: number | null;
  delta_citation_coverage?: number | null;
  delta_graph_path_recall?: number | null;
  delta_contradiction_detection?: number | null;
  delta_latency_ms: number;
  measured_conclusion: string;
}

export interface ScenarioBenchmarkItem {
  scenario_key: string;
  scenario_name: string;
  disruption_type: string;
  parameters: Record<string, unknown>;
  expected_outcomes: Record<string, number>;
  config_results: Record<string, CaseScoreBreakdown>;
  assumptions: string[];
  missing_inputs: string[];
}

export type LLMMode = 'demo' | 'ollama' | 'cloud';
export type CloudProviderId = 'gemini' | 'openai' | 'groq' | 'anthropic';

export interface CloudProviderEntry {
  provider: CloudProviderId;
  label: string;
  env_var: string;
  configured: boolean;
  status: 'configured' | 'missing_key';
  default_model: string;
  models: string[];
}

export interface LLMConfigSnapshot {
  mode: LLMMode;
  effective_provider: string;
  effective_model: string;
  status: string;
  details: string;
  allow_fallback: boolean;
  ollama_base_url: string;
  ollama_model: string;
  cloud_provider: CloudProviderId;
  cloud_model: string;
  providers: {
    demo: {
      status: string;
      configured: boolean;
      reachable: boolean;
      models: string[];
      details: string;
    };
    ollama: {
      reachable: boolean | null;
      status: string;
      base_url: string;
      models: string[];
      recommended_models: string[];
      error?: string | null;
      details: string;
    };
    cloud: {
      status: string;
      any_configured: boolean;
      active_provider: CloudProviderId;
      providers: Record<CloudProviderId, CloudProviderEntry>;
    };
  };
}

export interface LLMConfigUpdatePayload {
  mode?: LLMMode;
  ollama_base_url?: string;
  ollama_model?: string;
  cloud_provider?: CloudProviderId;
  cloud_model?: string;
  allow_fallback?: boolean;
}

export interface StreamCitation {
  index: number;
  evidence_id: string;
  source_name: string;
  source_id?: string | null;
  page_or_row: string;
  excerpt: string;
  relevance: number;
}

export interface LLMStreamMeta {
  mode: LLMMode;
  provider: string;
  model: string;
  is_demo_mode: boolean;
  fallback_used?: boolean;
  fallback_reason?: string;
  run_id?: string;
  citations?: StreamCitation[];
}

export interface LLMStreamDone {
  done: true;
  provider?: string;
  model?: string;
  is_demo_mode?: boolean;
  fallback_used?: boolean;
  latency_ms?: number;
  tokens_used?: number | null;
  error?: boolean;
  run_id?: string;
  status?: string;
}

export interface DataSourcePreview {
  filename: string;
  file_type: 'csv' | 'json' | 'pdf';
  size_bytes: number;
  sha256_hash: string;
  duplicate_detected: boolean;
  existing_source_id?: string | null;
  existing_filename?: string | null;
  columns: string[];
  total_count: number;
  skipped_rows: number;
  suggested_mapping: Record<string, string>;
  sample_records: Array<{
    page_or_row: string;
    payload: Record<string, unknown>;
    snippet: string;
  }>;
}

export interface DataSourceIngestResult {
  source_id: string;
  filename: string;
  file_type: string;
  sha256_hash: string;
  duplicate_detected: boolean;
  records_ingested: number;
  vectors_indexed: number;
  graph_nodes_added: number;
  graph_edges_added: number;
  skipped_rows: number;
  entity_mapping: Record<string, string>;
  status: string;
}

export interface UploadedDataSource {
  id: string;
  filename: string;
  file_type: string;
  sha256_hash: string;
  size_bytes: number;
  row_or_page_count: number;
  status: string;
  entity_mapping: Record<string, string>;
  uploaded_by?: string | null;
  created_at: string;
}

export interface DataSourceRecord {
  id: string;
  source_id: string;
  page_or_row: string;
  record_index: number;
  payload: Record<string, unknown>;
  text_chunk: string;
  vector_chunk_id?: string | null;
}

export interface EvidenceContextResponse {
  evidence_id: string;
  source_id?: string | null;
  source_name: string;
  source_type: string;
  page_or_row: string;
  excerpt: string;
  full_text: string;
  entity_associated?: string | null;
  score?: number | null;
  surrounding_records: Array<{
    page_or_row: string;
    text: string;
    is_target: boolean;
    payload?: Record<string, unknown> | null;
  }>;
}

export interface SynthesisFeedbackResponse {
  id: string;
  run_id: string;
  evidence_id?: string | null;
  rating: 'up' | 'down';
  reason_tag?: string | null;
  comment?: string | null;
  created_by?: string | null;
  updated: boolean;
  created_at: string;
}

export interface EvaluationSummary {
  total_runs: number;
  feedback_count: number;
  up_count: number;
  down_count: number;
  approval_rate_pct?: number | null;
  model_breakdown: Array<{
    llm_mode: string;
    provider: string;
    model: string;
    run_count: number;
    up_count: number;
    down_count: number;
    approval_rate_pct?: number | null;
  }>;
  reason_tag_counts: Record<string, number>;
  latest_feedback: Array<{
    id: string;
    run_id: string;
    run_title: string;
    llm_mode?: string | null;
    model?: string | null;
    evidence_id?: string | null;
    rating: 'up' | 'down';
    reason_tag?: string | null;
    comment?: string | null;
    created_by?: string | null;
    created_at: string;
  }>;
}

export interface ScenarioSnapshot {
  id: string;
  name: string;
  description?: string | null;
  parameters_json: Record<string, unknown>;
  metrics_json: Record<string, unknown>;
  narrative_report?: string | null;
  created_by?: string | null;
  created_at: string;
}

export interface SnapshotCompareRow {
  key: string;
  label: string;
  value_a: number | null;
  value_b: number | null;
  abs_delta: number | null;
  pct_delta: number | null;
  unit: string;
}

export interface SnapshotCompareResponse {
  snapshot_a: ScenarioSnapshot;
  snapshot_b: ScenarioSnapshot;
  rows: SnapshotCompareRow[];
}

export interface SynthesisRunSummary {
  id: string;
  title: string;
  prompt: string;
  llm_mode: string;
  provider: string;
  model: string;
  latency_ms?: number | null;
  token_count?: number | null;
  status: 'completed' | 'stopped' | 'error' | string;
  citation_count: number;
  created_by?: string | null;
  created_at: string;
}

export interface SynthesisRunDetail extends SynthesisRunSummary {
  output_text: string;
  citations_json: StreamCitation[];
  my_feedback?: {
    rating: 'up' | 'down';
    reason_tag?: string | null;
    comment?: string | null;
  } | null;
}

export interface AdminUserRecord {
  id: string;
  name: string;
  full_name: string;
  email: string;
  role: 'ADMIN' | 'ANALYST' | 'VIEWER';
  is_active: boolean;
  created_at: string;
}

export interface AuditLogEntry {
  id: string;
  timestamp: string;
  actor_id?: string | null;
  actor_email?: string | null;
  actor_role?: string | null;
  action: string;
  target_type?: string | null;
  target_id?: string | null;
  details_json: Record<string, unknown>;
  status: string;
}

export interface BackupStatus {
  dialect: string;
  sqlite_backup_supported: boolean;
  size_bytes?: number | null;
}
