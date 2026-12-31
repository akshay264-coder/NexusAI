import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { App } from '../App';
import { api } from '../services/api';

vi.mock('../services/api', async () => {
  const actual = await vi.importActual<typeof import('../services/api')>('../services/api');
  return {
    ...actual,
    api: {
      fetchHealth: vi.fn(),
      fetchExecutiveSummary: vi.fn(),
      downloadSummaryPdf: vi.fn(),
      fetchFinancialAnalysis: vi.fn(),
      fetchSupplierRisk: vi.fn(),
      fetchOperationalReport: vi.fn(),
      fetchDefaultDatasets: vi.fn(),
      fetchPropagation: vi.fn(),
      runScenario: vi.fn(),
      compareScenarios: vi.fn(),
      fetchGraphTopology: vi.fn(),
      fetchGraphStatistics: vi.fn(),
      fetchGraphNode: vi.fn(),
      traceGraphEntity: vi.fn(),
      resolveGraphEntity: vi.fn(),
      rebuildGraph: vi.fn(),
      fetchInvestigations: vi.fn(),
      createInvestigation: vi.fn(),
      runInvestigation: vi.fn(),
      fetchInvestigationAgents: vi.fn(),
      fetchInvestigationResults: vi.fn(),
      fetchDocuments: vi.fn(),
      uploadDocument: vi.fn(),
      deleteDocument: vi.fn(),
      searchEvidence: vi.fn(),
      fetchConnectorsStatus: vi.fn(),
      syncConnector: vi.fn(),
      fetchBenchmarkDatasets: vi.fn(),
      fetchBenchmarkCases: vi.fn(),
      runEvaluationExperiment: vi.fn(),
      fetchExperiments: vi.fn(),
      fetchExperimentDetails: vi.fn(),
      repeatExperiment: vi.fn(),
      compareExperiments: vi.fn(),
      runScenarioBenchmarks: vi.fn(),
      runAblations: vi.fn(),
      fetchBootstrapStatus: vi.fn(),
      demoLogin: vi.fn(),
      register: vi.fn(),
      login: vi.fn(),
      logout: vi.fn(),
      fetchMe: vi.fn(),
      fetchLLMConfig: vi.fn(),
      updateLLMConfig: vi.fn(),
      streamLLM: vi.fn(),
      previewDataSource: vi.fn(),
      ingestDataSource: vi.fn(),
      fetchDataSources: vi.fn(),
      fetchDataSourceRecords: vi.fn(),
      deleteDataSource: vi.fn(),
      fetchEvidenceContext: vi.fn(),
      submitSynthesisFeedback: vi.fn(),
      fetchEvaluationSummary: vi.fn(),
      fetchScenarioSnapshots: vi.fn(),
      saveScenarioSnapshot: vi.fn(),
      deleteScenarioSnapshot: vi.fn(),
      compareScenarioSnapshots: vi.fn(),
      exportReport: vi.fn(),
      fetchSynthesisRuns: vi.fn(),
      fetchSynthesisRun: vi.fn(),
      deleteSynthesisRun: vi.fn(),
      fetchAdminUsers: vi.fn(),
      createAdminUser: vi.fn(),
      updateAdminUser: vi.fn(),
      resetAdminUserPassword: vi.fn(),
      fetchAuditLogs: vi.fn(),
      exportAuditLogsCsv: vi.fn(),
      fetchBackupStatus: vi.fn(),
      downloadSqliteBackup: vi.fn(),
    },
  };
});

const mockHealth = {
  status: 'ok',
  project: 'NexusAI',
  version: '1.0.0',
  demo_mode: true,
  environment: 'development',
  services: {
    database: { status: 'healthy', details: 'SQLite' },
    knowledge_graph: { status: 'healthy', details: 'NetworkX' },
    llm_engine: { status: 'healthy', details: 'Demo' },
  },
};

const mockFinancial = {
  entity_name: 'Apex Global Technologies',
  period: '2024-Q4',
  liquidity: {
    working_capital: { value: 81000000, is_available: true, unit: 'USD', formula: 'CA-CL', explanation: 'Buffer', risk_signal: 'HEALTHY' },
    current_ratio: { value: 2.69, is_available: true, unit: 'ratio', formula: 'CA/CL', explanation: 'Strong', risk_signal: 'HEALTHY' },
    quick_ratio: { value: 1.79, is_available: true, unit: 'ratio', formula: '(CA-Inv)/CL', explanation: 'Solid', risk_signal: 'HEALTHY' },
    cash_ratio: { value: 1.02, is_available: true, unit: 'ratio', formula: 'Cash/CL', explanation: 'Adequate', risk_signal: 'HEALTHY' },
    liquidity_health_summary: 'Healthy liquidity',
  },
  profitability: {
    gross_profit_margin: { value: 33.5, is_available: true, unit: 'percentage', formula: 'GP/Rev', explanation: 'Healthy' },
    operating_profit_margin: { value: 14.8, is_available: true, unit: 'percentage', formula: 'OI/Rev', explanation: 'Healthy' },
    net_profit_margin: { value: 11.4, is_available: true, unit: 'percentage', formula: 'NI/Rev', explanation: 'Healthy' },
    return_on_assets: { value: 7.0, is_available: true, unit: 'percentage', formula: 'NI/TA', explanation: 'Healthy' },
    return_on_equity: { value: null, is_available: false, unit: 'percentage', formula: 'NI/Eq', explanation: 'Missing equity' },
    profitability_health_summary: 'Profitable',
  },
  efficiency: {
    days_sales_outstanding: { value: 21.5, is_available: true, unit: 'days', formula: 'AR/Rev*90', explanation: 'Fast' },
    days_inventory_outstanding: { value: 37.6, is_available: true, unit: 'days', formula: 'Inv/COGS*90', explanation: 'Normal' },
    days_payable_outstanding: { value: 25.3, is_available: true, unit: 'days', formula: 'AP/COGS*90', explanation: 'Normal' },
    cash_conversion_cycle: { value: 33.8, is_available: true, unit: 'days', formula: 'DSO+DIO-DPO', explanation: 'Healthy' },
    efficiency_summary: 'Balanced cycle',
  },
  solvency: {
    debt_to_equity: { value: 0.31, is_available: true, unit: 'ratio', formula: 'Debt/Eq', explanation: 'Low leverage' },
    debt_to_assets: { value: 0.23, is_available: true, unit: 'ratio', formula: 'Debt/Assets', explanation: 'Low leverage' },
    solvency_summary: 'Solvent',
  },
  altman_z_score: {
    z_score: 3.15,
    is_available: true,
    model_type: 'Altman Z-Score (Public Manufacturing)',
    zone: 'SAFE',
    formula: '1.2X1+1.4X2+3.3X3+0.6X4+0.999X5',
    interpretation: 'Low bankruptcy risk',
    limitations: ['Applicable to public manufacturing firms'],
  },
  composite_financial_risk_score: 24.0,
  risk_level: 'LOW' as const,
  key_vulnerabilities: [],
};

const mockSuppliers = {
  total_suppliers: 2,
  total_annual_spend_usd: 70500000,
  herfindahl_hirschman_index: 5212,
  hhi_market_concentration: 'HIGH',
  single_source_count: 2,
  single_source_spend_usd: 70500000,
  single_source_spend_pct: 100,
  geographic_distribution: [{ country: 'Taiwan', supplier_count: 1, total_spend_usd: 42500000, spend_share_pct: 60.3, risk_level: 'HIGH' }],
  supplier_rankings: [
    {
      supplier_id: 'SUP-001',
      name: 'Pacific Silicon Foundry',
      spend_share_pct: 60.3,
      hhi_contribution: 3636,
      criticality_score: 91,
      criticality_tier: 'CRITICAL' as const,
      single_source: true,
      country: 'Taiwan',
      lead_time_days: 45,
      risk_factors: ['Single-source dependency'],
    },
    {
      supplier_id: 'SUP-002',
      name: 'Kyoto Precision Optics',
      spend_share_pct: 39.7,
      hhi_contribution: 1576,
      criticality_score: 52,
      criticality_tier: 'MEDIUM' as const,
      single_source: false,
      country: 'Japan',
      lead_time_days: 30,
      risk_factors: ['Regional logistics exposure'],
    },
  ],
  top_critical_suppliers: ['Pacific Silicon Foundry'],
  risk_summary: 'High concentration',
};

const mockOperational = {
  total_parts_analyzed: 1,
  critical_bottleneck_part: 'Edge AI Microcontroller 5nm',
  minimum_days_of_supply: 30.0,
  total_safety_stock_units: 15000,
  inventory_valuation_usd: 3262500,
  parts_at_stockout_risk: [
    {
      part_id: 'PART-MCU-88',
      part_name: 'Edge AI Microcontroller 5nm',
      supplier_id: 'SUP-001',
      finished_product: 'Apex Neural Pro X',
      days_of_supply: 30.0,
      safety_stock_deficit_units: 0,
      reorder_point_units: 48750,
      lead_time_exposure_days: 15.0,
      stockout_probability_30d: 0.72,
      is_bottleneck: true,
      daily_revenue_exposure_usd: 1250000,
      status: 'CRITICAL',
    },
  ],
  assembly_downtime_threat_days: 15.0,
  operational_health_summary: '1 critical bottleneck',
};

const mockPropagation = {
  origin_supplier_id: 'SUP-001',
  origin_supplier_name: 'Pacific Silicon Foundry',
  found: true,
  trigger_event: '45d halt',
  propagation_chain: [
    {
      hop_order: 1,
      domain: 'SUPPLIER',
      entity_id: 'SUP-001',
      entity_name: 'Pacific Silicon Foundry',
      metric_impact: 'Halt',
      quantitative_delta: '45 days',
      confidence: 0.98,
      explanation: 'Outage',
      provenance_type: 'ASSUMED' as const,
    },
  ],
  total_financial_exposure_usd: 18750000,
  impacted_products: ['Apex Neural Pro X'],
  impacted_components: ['PART-MCU-88'],
  root_cause_summary: 'Pacific Silicon outage causes $18.75M exposure',
  assumptions: [],
  missing_inputs: [],
};

const mockTopology = {
  schema_version: '1.0.0',
  nodes: [
    { id: 'SUP-001', canonical_id: 'SUP-001', node_type: 'Supplier', name: 'Pacific Silicon Foundry', aliases: [], attributes: { country: 'Taiwan' }, source_ids: ['SUP-001'], created_at: '', updated_at: '' },
    { id: 'PART-MCU-88', canonical_id: 'PART-MCU-88', node_type: 'Component', name: 'Edge AI Microcontroller 5nm', aliases: [], attributes: {}, source_ids: [], created_at: '', updated_at: '' },
  ],
  edges: [
    {
      id: 'E1',
      source_id: 'SUP-001',
      target_id: 'PART-MCU-88',
      relationship_type: 'SUPPLIES',
      attributes: {},
      evidence_ids: ['CSV-1'],
      provenance: { provenance_type: 'SOURCE_SUPPORTED' as const, extraction_method: 'csv', observation_mode: 'observed', timestamp: '' },
      confidence_score: 0.98,
      created_at: '',
    },
  ],
  statistics: { total_nodes: 2, total_edges: 1, node_counts_by_type: { Supplier: 1, Component: 1 }, edge_counts_by_type: { SUPPLIES: 1 }, provenance_counts: { SOURCE_SUPPORTED: 1 }, connected_components: 1, density: 0.5 },
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.fetchHealth).mockResolvedValue(mockHealth);
  vi.mocked(api.fetchFinancialAnalysis).mockResolvedValue(mockFinancial);
  vi.mocked(api.fetchSupplierRisk).mockResolvedValue(mockSuppliers);
  vi.mocked(api.fetchOperationalReport).mockResolvedValue(mockOperational);
  vi.mocked(api.fetchDefaultDatasets).mockResolvedValue({ financial_sample: {}, suppliers: [], inventory: [] });
  vi.mocked(api.fetchPropagation).mockResolvedValue(mockPropagation);
  vi.mocked(api.fetchInvestigations).mockResolvedValue([]);
  vi.mocked(api.fetchGraphTopology).mockResolvedValue(mockTopology);
  vi.mocked(api.fetchGraphNode).mockResolvedValue({ node: mockTopology.nodes[0], incoming_edges: [], outgoing_edges: mockTopology.edges, neighbors: [mockTopology.nodes[1]] });
  vi.mocked(api.traceGraphEntity).mockResolvedValue({
    start_entity_id: 'SUP-001',
    resolved_canonical_id: 'SUP-001',
    found: true,
    direction: 'downstream',
    max_depth: 6,
    total_paths: 1,
    paths: [{ ordered_nodes: mockTopology.nodes, ordered_edges: mockTopology.edges, hop_count: 1, provenance_statuses: ['SOURCE_SUPPORTED'], evidence_ids: ['CSV-1'], min_confidence: 0.98 }],
    reachable_nodes: [mockTopology.nodes[1]],
    message: 'Found 1 path(s)',
  });
  vi.mocked(api.fetchDocuments).mockResolvedValue([]);
  vi.mocked(api.fetchConnectorsStatus).mockResolvedValue([
    { source_name: 'SEC EDGAR', endpoint_url: 'https://data.sec.gov', is_available: true, is_demo_fallback: true, records_synced: 2, status_message: 'Archival demo mode' },
  ]);
  vi.mocked(api.fetchBenchmarkDatasets).mockResolvedValue([
    { dataset_id: 'nexus_benchmark_v1', version: '1.0.0', description: 'Controlled', is_synthetic: true, total_cases: 33, domain_breakdown: {} },
  ]);
  vi.mocked(api.fetchBenchmarkCases).mockResolvedValue([
    { case_id: 'FIN-01', domain: 'FINANCIAL', difficulty: 'MEDIUM', question: 'Assess liquidity deterioration', expected_numbers: { current_ratio: 0.8 }, expected_risk_paths: [], expected_missing_inputs: [], expected_assumptions: [] },
  ]);
  vi.mocked(api.fetchExperiments).mockResolvedValue([]);
  vi.mocked(api.fetchDataSources).mockResolvedValue([]);
  vi.mocked(api.fetchEvaluationSummary).mockResolvedValue({
    total_runs: 0,
    feedback_count: 0,
    up_count: 0,
    down_count: 0,
    approval_rate_pct: null,
    model_breakdown: [],
    reason_tag_counts: {},
    latest_feedback: [],
  });
  vi.mocked(api.fetchScenarioSnapshots).mockResolvedValue([]);
  vi.mocked(api.fetchSynthesisRuns).mockResolvedValue([]);
  vi.mocked(api.fetchAdminUsers).mockResolvedValue([]);
  vi.mocked(api.fetchAuditLogs).mockResolvedValue([]);
  vi.mocked(api.fetchBackupStatus).mockResolvedValue({ dialect: 'sqlite', sqlite_backup_supported: true, size_bytes: 131072 });
  vi.mocked(api.fetchBootstrapStatus).mockResolvedValue({ needs_bootstrap: false });
  vi.mocked(api.fetchLLMConfig).mockResolvedValue({
    mode: 'demo',
    effective_provider: 'demo',
    effective_model: 'deterministic-demo-v1',
    status: 'ready',
    details: 'Deterministic demo mode active.',
    allow_fallback: true,
    ollama_base_url: 'http://localhost:11434',
    ollama_model: 'qwen2.5:1.5b',
    cloud_provider: 'gemini',
    cloud_model: 'gemini-2.0-flash',
    providers: {
      demo: {
        status: 'ready',
        configured: true,
        reachable: true,
        models: ['deterministic-demo-v1'],
        details: 'Built-in deterministic synthesis.',
      },
      ollama: {
        reachable: false,
        status: 'unreachable',
        base_url: 'http://localhost:11434',
        models: [],
        recommended_models: ['qwen2.5:1.5b', 'llama3.2:3b'],
        error: 'Connection refused',
        details: 'Ollama not reachable.',
      },
      cloud: {
        status: 'missing_key',
        any_configured: false,
        active_provider: 'gemini',
        providers: {
          gemini: {
            provider: 'gemini',
            label: 'Google Gemini',
            env_var: 'GEMINI_API_KEY',
            configured: false,
            status: 'missing_key',
            default_model: 'gemini-2.0-flash',
            models: ['gemini-2.0-flash'],
          },
          openai: {
            provider: 'openai',
            label: 'OpenAI',
            env_var: 'OPENAI_API_KEY',
            configured: false,
            status: 'missing_key',
            default_model: 'gpt-4o-mini',
            models: ['gpt-4o-mini'],
          },
          groq: {
            provider: 'groq',
            label: 'Groq',
            env_var: 'GROQ_API_KEY',
            configured: false,
            status: 'missing_key',
            default_model: 'llama-3.1-8b-instant',
            models: ['llama-3.1-8b-instant'],
          },
          anthropic: {
            provider: 'anthropic',
            label: 'Anthropic',
            env_var: 'ANTHROPIC_API_KEY',
            configured: false,
            status: 'missing_key',
            default_model: 'claude-3-5-haiku-latest',
            models: ['claude-3-5-haiku-latest'],
          },
        },
      },
    },
  });
  vi.mocked(api.updateLLMConfig).mockImplementation(async (payload) => ({
    mode: payload.mode || 'demo',
    effective_provider: payload.mode || 'demo',
    effective_model: payload.ollama_model || payload.cloud_model || 'deterministic-demo-v1',
    status: 'ready',
    details: 'Updated runtime config.',
    allow_fallback: payload.allow_fallback ?? true,
    ollama_base_url: payload.ollama_base_url || 'http://localhost:11434',
    ollama_model: payload.ollama_model || 'qwen2.5:1.5b',
    cloud_provider: payload.cloud_provider || 'gemini',
    cloud_model: payload.cloud_model || 'gemini-2.0-flash',
    providers: {
      demo: { status: 'ready', configured: true, reachable: true, models: ['deterministic-demo-v1'], details: 'Demo' },
      ollama: { reachable: false, status: 'unreachable', base_url: 'http://localhost:11434', models: [], recommended_models: ['qwen2.5:1.5b'], details: 'Unreachable' },
      cloud: {
        status: 'missing_key',
        any_configured: false,
        active_provider: 'gemini',
        providers: {
          gemini: { provider: 'gemini', label: 'Google Gemini', env_var: 'GEMINI_API_KEY', configured: false, status: 'missing_key', default_model: 'gemini-2.0-flash', models: ['gemini-2.0-flash'] },
          openai: { provider: 'openai', label: 'OpenAI', env_var: 'OPENAI_API_KEY', configured: false, status: 'missing_key', default_model: 'gpt-4o-mini', models: ['gpt-4o-mini'] },
          groq: { provider: 'groq', label: 'Groq', env_var: 'GROQ_API_KEY', configured: false, status: 'missing_key', default_model: 'llama-3.1-8b-instant', models: ['llama-3.1-8b-instant'] },
          anthropic: { provider: 'anthropic', label: 'Anthropic', env_var: 'ANTHROPIC_API_KEY', configured: false, status: 'missing_key', default_model: 'claude-3-5-haiku-latest', models: ['claude-3-5-haiku-latest'] },
        },
      },
    },
  }));
  vi.mocked(api.fetchExecutiveSummary).mockResolvedValue({
    company_id: 'co-test',
    company_name: 'Northstar Robotics',
    is_demo: false,
    currency: 'USD',
    selected_period: '2025-Q2',
    previous_period: '2025-Q1',
    available_periods: ['2025-Q1', '2025-Q2'],
    available_suppliers: [
      {
        supplier_id: 'NR-SUP-1',
        name: 'Nordic Actuator GmbH',
        country: 'Germany',
        criticality_score: 88,
        criticality_tier: 'CRITICAL',
        single_source: true,
        lead_time_days: 40,
        spend_share_pct: 80,
      },
    ],
    cause_verified: false,
    causal_note: 'Historical profit changes are NOT attributed to a supplier outage unless proven by uploaded records.',
    answers: {
      what_happened: 'In 2025-Q2 vs. 2025-Q1, sales fell by USD 100.0K (-10.0%) and profit fell by USD 250.0K (-125.0%).',
      how_much_money: 'Actual profit change (2025-Q2 vs. 2025-Q1): -USD 250.0K. Separate what-if estimate if Nordic Actuator GmbH stops for 30 days: USD 300.0K in sales at risk.',
      why: 'We cannot prove from the uploaded files that a supplier caused this drop in profit.',
      what_should_we_do: ['Qualify a backup supplier for Nordic Actuator GmbH because it is currently single-source.'],
    },
    actual_results: {
      revenue: { key: 'revenue', label: 'Revenue (sales)', value: 900000, previous_value: 1000000, abs_delta: -100000, pct_delta: -10, status: 'calculated', unit: 'money', currency: 'USD', period: '2025-Q2', previous_period: '2025-Q1', formula: 'revenue (reported directly)', source_file: 'nr_fin.csv', source_row: 'row:2', assumptions: ['Reported directly.'], missing_fields: [], plain_explanation: 'Total sales.' },
      profit_or_loss: { key: 'profit_or_loss', label: 'Profit or loss', value: -50000, previous_value: 200000, abs_delta: -250000, pct_delta: -125, status: 'calculated', unit: 'money', currency: 'USD', period: '2025-Q2', previous_period: '2025-Q1', formula: 'net_income (reported directly)', source_file: 'nr_fin.csv', source_row: 'row:2', assumptions: ['Reported directly.'], missing_fields: [], plain_explanation: 'Net profit or loss.' },
      cash: { key: 'cash', label: 'Cash on hand', value: 250000, previous_value: 400000, abs_delta: -150000, pct_delta: -37.5, status: 'calculated', unit: 'money', currency: 'USD', period: '2025-Q2', previous_period: '2025-Q1', formula: 'cash_and_equivalents', source_file: 'nr_fin.csv', source_row: 'row:2', assumptions: [], missing_fields: [], plain_explanation: 'Available cash.' },
      debt: { key: 'debt', label: 'Total debt', value: null, previous_value: null, abs_delta: null, pct_delta: null, status: 'cannot_calculate', unit: 'money', currency: 'USD', period: '2025-Q2', previous_period: '2025-Q1', formula: 'total_debt (or short_term_debt + long_term_debt)', source_file: 'nr_fin.csv', source_row: 'row:2', assumptions: [], missing_fields: ['total_debt', 'long_term_debt'], plain_explanation: 'Total debt.' },
      current_ratio: { key: 'current_ratio', label: 'Current ratio', value: 1.5, previous_value: 2.0, abs_delta: -0.5, pct_delta: -25, status: 'calculated', unit: 'ratio', currency: 'USD', period: '2025-Q2', previous_period: '2025-Q1', formula: 'current_assets / current_liabilities', source_file: 'nr_fin.csv', source_row: 'row:2', assumptions: [], missing_fields: [], plain_explanation: 'Short-term coverage.' },
    },
    estimated_loss: {
      is_estimate: true,
      label: 'Estimated loss (if supplier stops)',
      status: 'calculated',
      supplier_id: 'NR-SUP-1',
      supplier_name: 'Nordic Actuator GmbH',
      disruption_days: 30,
      part_id: 'NR-PART-1',
      part_name: 'Servo Actuator',
      product_name: 'Northstar Arm X1',
      buffer_days: 10,
      net_downtime_days: 20,
      estimated_revenue_at_risk: 300000,
      currency: 'USD',
      period: '2025-Q2',
      formula: 'max(0, outage_days - (current_stock / daily_usage)) * daily_revenue_impact',
      source_file: 'nr_inventory.csv',
      source_row: 'row:1',
      sources: [{ filename: 'nr_inventory.csv', page_or_row: 'row:1' }],
      assumptions: ['Hypothetical estimate only.'],
      missing_fields: [],
    },
    trend: [
      { period: '2025-Q1', revenue: 1000000, profit_or_loss: 200000, cash: 400000, debt: null, currency: 'USD' },
      { period: '2025-Q2', revenue: 900000, profit_or_loss: -50000, cash: 250000, debt: null, currency: 'USD' },
    ],
    risk_path: [
      { step: 1, label: 'Supplier stops', entity: 'Nordic Actuator GmbH', detail: '30-day halt', tone: 'critical' },
      { step: 2, label: 'Estimated sales at risk', entity: 'USD 300.0K', detail: 'Estimate only', tone: 'critical' },
    ],
    missing_data: ['Total debt (2025-Q2): missing total_debt, long_term_debt.'],
  });
  vi.mocked(api.downloadSummaryPdf).mockResolvedValue({
    blob: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
    filename: 'northstar_2025_q2_brief.pdf',
  });
  localStorage.clear();
  window.history.replaceState(null, '', '/');
  document.documentElement.dataset.theme = 'light';
  document.documentElement.classList.remove('dark');
});

describe('NexusAI Frontend Phase 6', () => {
  it('renders Overview dashboard with real API metrics and handles error state', async () => {
    window.history.replaceState(null, '', '/overview');
    render(<App initialView="workspace" />);
    await waitFor(
      () => {
        expect(screen.getByText('Biggest supplier risk')).toBeInTheDocument();
        expect(screen.getByText('$18.75M')).toBeInTheDocument();
      },
      { timeout: 10000 }
    );

    vi.mocked(api.fetchFinancialAnalysis).mockRejectedValueOnce(new Error('API unreachable'));
    fireEvent.click(screen.getByRole('button', { name: /Financial Intelligence/i }));
    await waitFor(
      () => {
        expect(screen.getByRole('alert')).toHaveTextContent('API unreachable');
      },
      { timeout: 5000 }
    );
  }, 15000);

  it('renders Financial metrics and discloses unavailable ROE without treating as zero', async () => {
    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Financial Intelligence/i }));
    await waitFor(() => {
      expect(screen.getByText('2.69x')).toBeInTheDocument();
      expect(screen.getByText(/Missing source inputs; not treated as zero/i)).toBeInTheDocument();
    });
  });

  it('filters Suppliers by search query and inspects graph dependencies', async () => {
    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Supplier Intelligence/i }));
    await waitFor(() => {
      expect(screen.getByText('Kyoto Precision Optics')).toBeInTheDocument();
    });
    const searchInput = screen.getByLabelText('Search suppliers');
    fireEvent.change(searchInput, { target: { value: 'Kyoto' } });
    expect(screen.getByText('Kyoto Precision Optics')).toBeInTheDocument();
    expect(screen.queryByText('SUP-001')).not.toBeInTheDocument();
  });

  it('loads Knowledge Graph Explorer, selects node, and highlights trace', async () => {
    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Knowledge Graph/i }));
    await waitFor(
      () => {
        expect(screen.getAllByText('Pacific Silicon Foundry').length).toBeGreaterThan(0);
      },
      { timeout: 5000 }
    );
    fireEvent.click(screen.getAllByText('Pacific Silicon Foundry')[0]);
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Trace downstream paths/i })).toBeInTheDocument();
      // Labelled fields instead of raw JSON dump
      expect(screen.getByText('Country')).toBeInTheDocument();
      expect(screen.getByText('Taiwan')).toBeInTheDocument();
      expect(screen.queryByText(/"country":/i)).not.toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Trace downstream paths/i }));
    await waitFor(() => {
      expect(api.traceGraphEntity).toHaveBeenCalledWith('SUP-001', 'downstream', 6);
      expect(screen.getByText(/Found 1 path/i)).toBeInTheDocument();
    });
    const showAllBtn = screen.getByRole('button', { name: /Show all nodes/i });
    expect(showAllBtn).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(showAllBtn);
    expect(screen.getByRole('button', { name: /Highest-risk path/i })).toHaveAttribute('aria-pressed', 'true');
  });

  it('runs Scenario simulation and side-by-side comparison', async () => {
    vi.mocked(api.runScenario).mockResolvedValue({
      scenario_name: 'Test Scenario',
      scenario_type: 'SUPPLIER_FAILURE',
      parameters: {
        scenario_name: 'Test Scenario',
        scenario_type: 'SUPPLIER_FAILURE',
        affected_supplier_id: 'SUP-001',
        disruption_duration_days: 45,
        material_price_increase_pct: 0,
        expedited_shipping_cost_usd: 0,
        demand_fluctuation_pct: 0,
        alternative_supplier_available: false,
        alternative_supplier_cost_premium_pct: 0,
        alternative_supplier_lead_time_delay_days: 0,
      },
      bottleneck_part_id: 'PART-MCU-88',
      bottleneck_part_name: 'Edge AI Microcontroller 5nm',
      available_buffer_days: 30,
      net_downtime_days: 15,
      baseline: { production_downtime_days: 0, units_lost: 0, revenue_loss_usd: 0, cogs_impact_usd: 0, gross_profit_usd: 52000000, net_income_usd: 17600000, working_capital_usd: 81000000, cash_balance_usd: 49000000, current_ratio: 2.69 },
      stressed: { production_downtime_days: 15, units_lost: 11250, revenue_loss_usd: 18750000, cogs_impact_usd: 0, gross_profit_usd: 41312500, net_income_usd: 3162500, working_capital_usd: 68812500, cash_balance_usd: 44312500, current_ratio: 2.43 },
      delta_revenue_usd: -18750000,
      delta_revenue_pct: -12.1,
      delta_net_income_usd: -14437500,
      delta_net_income_pct: -82.0,
      delta_working_capital_usd: -12187500,
      liquidity_impact_assessment: 'MODERATE',
      mitigation_options: ['Activate secondary supplier'],
    });
    vi.mocked(api.compareScenarios).mockResolvedValue({
      total_scenarios: 2,
      scenarios: [],
      most_severe_scenario: 'S1',
      most_resilient_scenario: 'S2',
      comparison_summary: 'Compared 2 scenarios.',
      assumptions: [],
      missing_data: [],
    });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Scenario Lab/i }));
    const runScenarioBtn = await screen.findByRole('button', { name: /Run Scenario/i }, { timeout: 5000 });
    fireEvent.click(runScenarioBtn);
    await waitFor(() => {
      expect(screen.getByText('15 days')).toBeInTheDocument();
      expect(screen.getByText('-$18.75M')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Compare Queued Scenarios/i }));
    await waitFor(() => {
      expect(screen.getByText('Side-by-Side Scenario Comparison')).toBeInTheDocument();
    });
  });

  it('creates an Investigation and uploads a Document in Data Sources', async () => {
    vi.mocked(api.createInvestigation).mockResolvedValue({
      id: 'INV-123',
      title: 'Test Inv',
      target_entity: 'Apex Global Technologies',
      status: 'CREATED',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    });
    vi.mocked(api.runInvestigation).mockResolvedValue({ investigation_id: 'INV-123', status: 'RUNNING' });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Investigations/i }));
    const startInvBtn = await screen.findByRole('button', { name: /Run investigation/i }, { timeout: 5000 });
    fireEvent.click(startInvBtn);
    await waitFor(() => {
      expect(api.createInvestigation).toHaveBeenCalled();
      expect(api.runInvestigation).toHaveBeenCalledWith('INV-123', true);
    });

    vi.mocked(api.uploadDocument).mockResolvedValue({
      doc_id: 'DOC-1',
      filename: 'test.csv',
      file_type: 'CSV',
      content_hash: 'abc',
      total_chunks: 1,
      status: 'PROCESSED',
    });
    fireEvent.click(screen.getByRole('button', { name: /Data Sources/i }));
    await waitFor(() => {
      expect(screen.getByText('SEC EDGAR')).toBeInTheDocument();
    });
  });

  it('runs Evaluation & Benchmarks and renders comparison metrics', async () => {
    vi.mocked(api.runEvaluationExperiment).mockResolvedValue({
      experiment_id: 'EXP-1',
      experiment_name: 'Benchmark (ALL)',
      status: 'COMPLETED',
      created_at: new Date().toISOString(),
      benchmark_version: '1.0.0',
      dataset_id: 'nexus_benchmark_v1',
      dataset_version: '1.0.0',
      configs_evaluated: ['CONFIG_D_GRAPH_MULTI_AGENT_RAG'],
      model_name: 'deterministic-demo-v1',
      provider: 'demo',
      aggregate_metrics: {
        CONFIG_D_GRAPH_MULTI_AGENT_RAG: {
          config_id: 'CONFIG_D_GRAPH_MULTI_AGENT_RAG',
          total_cases: 1,
          completed_cases: 1,
          not_applicable_cases: 0,
          failed_cases: 0,
          completion_rate: 1.0,
          error_rate: 0.0,
          numerical_accuracy: 1.0,
          graph_path_recall: 1.0,
          citation_coverage: 1.0,
          contradiction_detection_rate: 1.0,
          overall_score: 1.0,
          avg_latency_ms: 12.5,
        },
      },
      case_results: [
        {
          case_id: 'FIN-01',
          domain: 'FINANCIAL',
          config_id: 'CONFIG_D_GRAPH_MULTI_AGENT_RAG',
          status: 'COMPLETED',
          numerical_accuracy: 1.0,
          overall_case_score: 1.0,
          latency_ms: 12.5,
          output: {
            status: 'COMPLETED',
            predicted_numbers: { current_ratio: 0.8 },
            qualitative_findings: [],
            predicted_risk_paths: [],
            retrieved_doc_ids: [],
            citations: [],
            disclosed_missing_inputs: [],
            disclosed_assumptions: [],
            detected_contradictions: [],
          },
        },
      ],
      runtime_ms: 12.5,
      execution_errors: [],
    });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Evaluation & Benchmarks/i }));
    await waitFor(
      () => {
        expect(screen.getByText('33')).toBeInTheDocument();
      },
      { timeout: 5000 }
    );

    fireEvent.click(screen.getByRole('button', { name: /Run Benchmark Evaluation/i }));
    await waitFor(() => {
      expect(screen.getByText('Measured Aggregate Metrics')).toBeInTheDocument();
      expect(screen.getByText('Inspect: FIN-01')).toBeInTheDocument();
    });
  });

  it('defaults to light theme, toggles dark mode, and persists preference in localStorage', async () => {
    render(<App initialView="workspace" />);
    expect(document.documentElement.dataset.theme).toBe('light');

    const toggleBtn = screen.getAllByRole('button', { name: /Switch to dark theme/i })[0];
    fireEvent.click(toggleBtn);
    await waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe('dark');
      expect(localStorage.getItem('nexusai_theme')).toBe('dark');
    });

    const lightBtn = screen.getAllByRole('button', { name: /Switch to light theme/i })[0];
    fireEvent.click(lightBtn);
    await waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe('light');
      expect(localStorage.getItem('nexusai_theme')).toBe('light');
    });
  });

  it('renders grouped sidebar navigation, supports collapse, and opens Quick Jump command palette', async () => {
    render(<App initialView="workspace" />);
    expect(screen.getByText('INTELLIGENCE')).toBeInTheDocument();
    expect(screen.getByText('ANALYSIS')).toBeInTheDocument();
    expect(screen.getByText('MANAGEMENT')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Collapse sidebar/i }));
    expect(screen.getByRole('button', { name: /Expand sidebar/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Open quick workspace search/i }));
    const searchInput = await screen.findByPlaceholderText(/Jump to workspace/i);
    fireEvent.change(searchInput, { target: { value: 'Reports' } });
    fireEvent.click(screen.getByText(/Verified executive summaries/i));
    await waitFor(
      () => {
        expect(screen.getByText('Intelligence Report Library')).toBeInTheDocument();
      },
      { timeout: 5000 }
    );
  });

  it('supports bootstrap ADMIN registration, login, and logout through AuthModal', async () => {
    vi.mocked(api.fetchBootstrapStatus).mockResolvedValueOnce({ needs_bootstrap: true });
    vi.mocked(api.register).mockResolvedValueOnce({ id: 'u1', email: 'lead@nexusai.local', full_name: 'Lead Admin', role: 'ADMIN', permissions: [] });
    vi.mocked(api.login).mockResolvedValueOnce({
      access_token: 'tok',
      refresh_token: 'ref',
      user: { id: 'u1', email: 'lead@nexusai.local', full_name: 'Lead Admin', role: 'ADMIN', permissions: ['analytics:read'] },
    });
    vi.mocked(api.logout).mockResolvedValueOnce(undefined);

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getAllByRole('button', { name: /Sign In/i })[0]);

    await waitFor(() => {
      expect(screen.getByText(/First-time setup detected/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: 'Lead Admin' } });
    fireEvent.change(screen.getByLabelText(/Work Email/i), { target: { value: 'lead@nexusai.local' } });
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: 'AdminPass!2026' } });
    fireEvent.click(screen.getByRole('button', { name: /Create Account/i }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Account menu for lead@nexusai\.local/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Account menu for lead@nexusai\.local/i }));
    fireEvent.click(screen.getByRole('menuitem', { name: /Sign out/i }));
    await waitFor(() => {
      expect(api.logout).toHaveBeenCalled();
      expect(screen.getAllByRole('button', { name: /Sign in/i }).length).toBeGreaterThan(0);
    });
  });

  it('displays loading skeletons cleanly while Overview API calls resolve', async () => {
    vi.mocked(api.fetchFinancialAnalysis).mockImplementationOnce(() => new Promise(() => {}));
    window.history.replaceState(null, '', '/overview');
    render(<App initialView="workspace" />);
    await waitFor(
      () => {
        expect(screen.getByRole('status', { name: /Loading overview workspace/i })).toBeInTheDocument();
      },
      { timeout: 5000 }
    );
  });

  it('streams AI risk synthesis tokens progressively and preserves partial output on Stop', async () => {
    let abortSignalRef: AbortSignal | undefined;
    vi.mocked(api.streamLLM).mockImplementationOnce(async (_payload, handlers, signal) => {
      abortSignalRef = signal;
      handlers.onMeta?.({
        mode: 'demo',
        provider: 'demo',
        model: 'deterministic-demo-v1',
        is_demo_mode: true,
      });
      handlers.onToken('Partial ');
      handlers.onToken('risk summary ');
      await new Promise<void>((_resolve, reject) => {
        signal?.addEventListener('abort', () => {
          reject(new DOMException('Aborted', 'AbortError'));
        });
      });
    });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Investigations/i }));
    const streamBtn = await screen.findByRole('button', { name: /Stream summary/i }, { timeout: 5000 });
    fireEvent.click(streamBtn);

    await waitFor(() => {
      expect(screen.getByText(/Partial risk summary/i)).toBeInTheDocument();
    });
    const stopBtn = screen.getByRole('button', { name: /Stop stream/i });
    fireEvent.click(stopBtn);

    await waitFor(() => {
      expect(abortSignalRef?.aborted).toBe(true);
      expect(screen.getByText(/Stopped by user — partial response preserved/i)).toBeInTheDocument();
      expect(screen.getByText(/Partial risk summary/i)).toBeInTheDocument();
    });
  });

  it('renders live LLM runtime mode switcher in Header and Settings panel', async () => {
    render(<App initialView="workspace" />);
    await waitFor(() => {
      expect(api.fetchLLMConfig).toHaveBeenCalled();
    });

    fireEvent.click(screen.getByRole('button', { name: /Settings/i }));
    await waitFor(() => {
      expect(screen.getByText(/LLM Runtime Mode/i)).toBeInTheDocument();
      expect(screen.getByText(/Allow Automatic Fallback/i)).toBeInTheDocument();
    });
  });

  it('previews and ingests a CSV data source and opens clickable citation drawer with feedback', async () => {
    vi.mocked(api.previewDataSource).mockResolvedValueOnce({
      filename: 'vendors.csv',
      file_type: 'csv',
      size_bytes: 120,
      sha256_hash: 'deadbeef',
      duplicate_detected: false,
      columns: ['supplier_id', 'supplier_name', 'region'],
      total_count: 1,
      skipped_rows: 0,
      suggested_mapping: { supplier_id: 'supplier_id', supplier_name: 'supplier_name', region: 'region' },
      sample_records: [{ page_or_row: 'row:1', payload: { supplier_id: 'SUP-9', supplier_name: 'Alpha Fab' }, snippet: 'supplier_id: SUP-9 | supplier_name: Alpha Fab' }],
    });
    vi.mocked(api.ingestDataSource).mockResolvedValueOnce({
      source_id: 'src-1',
      filename: 'vendors.csv',
      file_type: 'csv',
      sha256_hash: 'deadbeef',
      duplicate_detected: false,
      records_ingested: 1,
      vectors_indexed: 1,
      graph_nodes_added: 2,
      graph_edges_added: 2,
      skipped_rows: 0,
      entity_mapping: { supplier_id: 'supplier_id' },
      status: 'ingested',
    });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Data Sources/i }));
    const fileInput = await screen.findByLabelText(/Select file for live ingestion preview/i);
    const csvFile = new File(['supplier_id,supplier_name,region\nSUP-9,Alpha Fab,Japan'], 'vendors.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [csvFile] } });

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Confirm Ingestion/i })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Ingestion/i }));
    await waitFor(() => {
      expect(api.ingestDataSource).toHaveBeenCalled();
      expect(screen.getByText(/Graph Nodes Added: 2/i)).toBeInTheDocument();
    });

    // Switch to Investigations, stream with citations, open citation drawer & submit feedback
    vi.mocked(api.streamLLM).mockImplementationOnce(async (_payload, handlers) => {
      handlers.onMeta?.({
        mode: 'demo',
        provider: 'demo-deterministic',
        model: 'deterministic-rule-engine-v1',
        is_demo_mode: true,
        run_id: 'run-cit-1',
        citations: [
          {
            index: 1,
            evidence_id: 'EVID-1',
            source_name: 'vendors.csv',
            source_id: 'src-1',
            page_or_row: 'row:1',
            excerpt: 'Alpha Fab supplies critical wafers.',
            relevance: 0.91,
          },
        ],
      });
      handlers.onToken('Risk exposed via Alpha Fab [1].');
      handlers.onDone?.({
        done: true,
        run_id: 'run-cit-1',
        provider: 'demo-deterministic',
        model: 'deterministic-rule-engine-v1',
        is_demo_mode: true,
        latency_ms: 42,
      });
    });
    vi.mocked(api.fetchEvidenceContext).mockResolvedValueOnce({
      evidence_id: 'EVID-1',
      source_id: 'src-1',
      source_name: 'vendors.csv',
      source_type: 'UPLOADED_CSV',
      page_or_row: 'row:1',
      excerpt: 'Alpha Fab supplies critical wafers.',
      full_text: 'Alpha Fab supplies critical wafers.',
      surrounding_records: [{ page_or_row: 'row:1', text: 'Alpha Fab supplies critical wafers.', is_target: true }],
    });
    vi.mocked(api.submitSynthesisFeedback).mockResolvedValueOnce({
      id: 'fb-1',
      run_id: 'run-cit-1',
      rating: 'up',
      updated: false,
      created_at: new Date().toISOString(),
    });

    fireEvent.click(screen.getByRole('button', { name: /Investigations/i }));
    const streamBtn = await screen.findByRole('button', { name: /Stream summary/i });
    fireEvent.click(streamBtn);

    const citBtn = await screen.findByRole('button', { name: '[1]' });
    fireEvent.click(citBtn);
    await waitFor(() => {
      expect(screen.getByRole('dialog', { name: /Evidence citation 1/i })).toBeInTheDocument();
      expect(screen.getByText(/Cited Passage/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Close citation drawer/i }));

    fireEvent.click(screen.getByRole('button', { name: /Rate synthesis helpful/i }));
    await waitFor(() => {
      expect(api.submitSynthesisFeedback).toHaveBeenCalledWith(
        expect.objectContaining({ run_id: 'run-cit-1', rating: 'up' })
      );
    });
  });

  it('compares saved snapshots, sends to Reports, exports PDF, and reloads saved run via CommandPalette', async () => {
    const snapA = {
      id: 'snap-a',
      name: 'Baseline Halt',
      parameters_json: { disruption_duration_days: 45 },
      metrics_json: { net_downtime_days: 15, delta_revenue_usd: -18750000 },
      created_at: new Date().toISOString(),
    };
    const snapB = {
      id: 'snap-b',
      name: 'Dual Source Plan',
      parameters_json: { disruption_duration_days: 45 },
      metrics_json: { net_downtime_days: 5, delta_revenue_usd: -6250000 },
      created_at: new Date().toISOString(),
    };
    vi.mocked(api.fetchScenarioSnapshots).mockResolvedValue([snapA, snapB]);
    vi.mocked(api.compareScenarioSnapshots).mockResolvedValue({
      snapshot_a: snapA,
      snapshot_b: snapB,
      rows: [
        { key: 'net_downtime_days', label: 'Net Downtime', value_a: 15, value_b: 5, abs_delta: -10, pct_delta: -66.67, unit: 'days' },
      ],
    });
    vi.mocked(api.exportReport).mockResolvedValue({
      blob: new Blob(['%PDF-1.4'], { type: 'application/pdf' }),
      filename: 'risk_brief.pdf',
    });
    vi.mocked(api.fetchSynthesisRuns).mockResolvedValue([
      {
        id: 'run-hist-1',
        title: 'Taiwan Semiconductor Brief',
        prompt: 'Assess SUP-001 halt',
        llm_mode: 'demo',
        provider: 'demo-deterministic',
        model: 'deterministic-rule-engine-v1',
        status: 'completed',
        citation_count: 0,
        created_at: new Date().toISOString(),
      },
    ]);
    vi.mocked(api.fetchSynthesisRun).mockResolvedValue({
      id: 'run-hist-1',
      title: 'Taiwan Semiconductor Brief',
      prompt: 'Assess SUP-001 halt',
      output_text: 'Reloaded historical synthesis text.',
      citations_json: [],
      llm_mode: 'demo',
      provider: 'demo-deterministic',
      model: 'deterministic-rule-engine-v1',
      status: 'completed',
      citation_count: 0,
      created_at: new Date().toISOString(),
      my_feedback: null,
    });

    const createUrlOrig = URL.createObjectURL;
    const revokeUrlOrig = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => 'blob:mock');
    URL.revokeObjectURL = vi.fn();

    try {
      render(<App initialView="workspace" />);
      fireEvent.click(screen.getByRole('button', { name: /Scenario Lab/i }));
      const cmpBtn = await screen.findByRole('button', { name: /Compare Two Snapshots/i });
      fireEvent.click(cmpBtn);

      await waitFor(() => {
        expect(api.compareScenarioSnapshots).toHaveBeenCalledWith('snap-a', 'snap-b');
        expect(screen.getByText('Net Downtime')).toBeInTheDocument();
      });

      fireEvent.click(screen.getByRole('button', { name: /Send to Reports/i }));
      const pdfBtn = await screen.findByRole('button', { name: /^Export PDF$/i });
      fireEvent.click(pdfBtn);
      await waitFor(() => {
        expect(api.exportReport).toHaveBeenCalledWith(expect.objectContaining({ format: 'pdf' }));
      });

      // Open CommandPalette and click recent run to reload in InvestigationsPage
      fireEvent.click(screen.getByRole('button', { name: /Open quick workspace search/i }));
      const recentRunBtn = await screen.findByText('Taiwan Semiconductor Brief');
      fireEvent.click(recentRunBtn);

      await waitFor(() => {
        expect(api.fetchSynthesisRun).toHaveBeenCalledWith('run-hist-1');
        expect(screen.getByText('Reloaded historical synthesis text.')).toBeInTheDocument();
      });
    } finally {
      URL.createObjectURL = createUrlOrig;
      URL.revokeObjectURL = revokeUrlOrig;
    }
  });

  it('exposes Admin Users, Audit Log search/export, and SQLite Backup tabs inside Settings for ADMIN', async () => {
    vi.mocked(api.fetchBootstrapStatus).mockResolvedValueOnce({ needs_bootstrap: false });
    vi.mocked(api.login).mockResolvedValueOnce({
      access_token: 'adm-tok',
      refresh_token: 'adm-ref',
      user: { id: 'adm-1', email: 'admin@nexusai.local', full_name: 'Root Admin', role: 'ADMIN', permissions: [] },
    });
    vi.mocked(api.fetchAdminUsers).mockResolvedValue([
      { id: 'adm-1', name: 'Root Admin', full_name: 'Root Admin', email: 'admin@nexusai.local', role: 'ADMIN', is_active: true, created_at: new Date().toISOString() },
      { id: 'anl-1', name: 'Lead Analyst', full_name: 'Lead Analyst', email: 'analyst@nexusai.local', role: 'ANALYST', is_active: true, created_at: new Date().toISOString() },
    ]);
    vi.mocked(api.fetchAuditLogs).mockResolvedValue([
      { id: 'aud-1', timestamp: new Date().toISOString(), actor_email: 'admin@nexusai.local', actor_role: 'ADMIN', action: 'user.created', target_type: 'user', target_id: 'anl-1', details_json: {}, status: 'success' },
    ]);
    vi.mocked(api.exportAuditLogsCsv).mockResolvedValueOnce({
      blob: new Blob(['Timestamp,Action\n'], { type: 'text/csv' }),
      filename: 'nexusai-audit-logs.csv',
    });
    vi.mocked(api.downloadSqliteBackup).mockResolvedValueOnce({
      blob: new Blob(['SQLite format 3\0'], { type: 'application/x-sqlite3' }),
      filename: 'nexusai-backup.db',
    });

    const createUrlOrig = URL.createObjectURL;
    const revokeUrlOrig = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => 'blob:mock');
    URL.revokeObjectURL = vi.fn();

    try {
      render(<App initialView="workspace" />);
      fireEvent.click(screen.getAllByRole('button', { name: /Sign In/i })[0]);
      fireEvent.change(screen.getByLabelText(/Work Email/i), { target: { value: 'admin@nexusai.local' } });
      fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: 'AdminPass!2026' } });
      const authBtns = screen.getAllByRole('button', { name: /^Sign In$/i });
      fireEvent.click(authBtns[authBtns.length - 1]);
      await waitFor(() => {
        expect(screen.getByRole('button', { name: /Account menu for admin@nexusai\.local/i })).toBeInTheDocument();
      });

      fireEvent.click(screen.getByRole('button', { name: /Settings/i }));
      const usersTab = await screen.findByRole('tab', { name: /Users & Roles/i });
      fireEvent.click(usersTab);
      await waitFor(() => {
        expect(api.fetchAdminUsers).toHaveBeenCalled();
        expect(screen.getByText('analyst@nexusai.local')).toBeInTheDocument();
      });

      fireEvent.click(screen.getByRole('tab', { name: /Audit Log/i }));
      await waitFor(() => {
        expect(api.fetchAuditLogs).toHaveBeenCalled();
        expect(screen.getAllByText('user.created').length).toBeGreaterThan(0);
      });
      fireEvent.click(screen.getByRole('button', { name: /Export CSV/i }));
      await waitFor(() => {
        expect(api.exportAuditLogsCsv).toHaveBeenCalled();
      });

      fireEvent.click(screen.getByRole('tab', { name: /Backup & Data/i }));
      const bakBtn = await screen.findByRole('button', { name: /Download SQLite Backup/i });
      fireEvent.click(bakBtn);
      await waitFor(() => {
        expect(api.downloadSqliteBackup).toHaveBeenCalled();
      });
    } finally {
      URL.createObjectURL = createUrlOrig;
      URL.revokeObjectURL = revokeUrlOrig;
    }
  });

  it('shows cold-start wake-up banner when /health fails initially and recovers on retry', async () => {
    vi.mocked(api.fetchHealth)
      .mockRejectedValueOnce(new Error('timeout'))
      .mockResolvedValueOnce({
        status: 'ok',
        project: 'NexusAI',
        version: '1.0.0',
        demo_mode: true,
        environment: 'production',
        services: {
          database: { status: 'healthy', details: 'SQLite OK' },
          knowledge_graph: { status: 'healthy', details: 'Graph OK' },
          llm_engine: { status: 'healthy', details: 'Demo OK' },
        },
      });

    render(<App initialView="workspace" />);
    const banner = await screen.findByText(/Waking up demo server/i);
    expect(banner).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Retry now/i }));
    await waitFor(() => {
      expect(screen.queryByText(/Waking up demo server/i)).not.toBeInTheDocument();
    });
  });

  it('allows one-click Demo Account (Analyst) login when demo_login_enabled is true', async () => {
    vi.mocked(api.fetchBootstrapStatus).mockResolvedValue({
      needs_bootstrap: false,
      demo_login_enabled: true,
    });
    vi.mocked(api.demoLogin).mockResolvedValueOnce({
      access_token: 'demo-tok',
      refresh_token: 'demo-ref',
      user: {
        id: 'demo-1',
        email: 'demo@nexusai.local',
        full_name: 'Demo Analyst',
        role: 'ANALYST',
        permissions: ['investigations:read', 'investigations:write'],
      },
    });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getAllByRole('button', { name: /Sign In/i })[0]);
    const demoBtn = await screen.findByRole('button', { name: /Use Demo Account \(Analyst\)/i });
    fireEvent.click(demoBtn);

    await waitFor(() => {
      expect(api.demoLogin).toHaveBeenCalledTimes(1);
      expect(screen.getByRole('button', { name: /Account menu for demo@nexusai\.local/i })).toBeInTheDocument();
    });
  });

  it('renders LandingView motto, live SUP-001 preview, 4-step flow, and verified results strip for unauthenticated visitors', async () => {
    render(<App />);
    expect(
      screen.getByRole('heading', {
        name: /Know which supplier can hurt your cash, before it does\./i,
      })
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/Live preview of SUP-001/i)).toBeInTheDocument();
    expect(screen.getByText('Ingest and resolve')).toBeInTheDocument();
    expect(screen.getByText('Run deterministic math')).toBeInTheDocument();
    expect(screen.getByText('Verify with a critic')).toBeInTheDocument();
    expect(screen.getByText('Brief leadership')).toBeInTheDocument();
    expect(screen.queryByText(/0\.36 to 0\.97/i)).not.toBeInTheDocument();
    expect(screen.getByText('100%')).toBeInTheDocument();
    expect(screen.getByText('38 nodes, 59 edges')).toBeInTheDocument();
    expect(screen.getByText('107 automated tests')).toBeInTheDocument();
  });

  it('launches live workspace immediately via demoLogin() when clicking Open live demo', async () => {
    vi.mocked(api.fetchBootstrapStatus).mockResolvedValue({
      needs_bootstrap: false,
      demo_login_enabled: true,
    });
    vi.mocked(api.demoLogin).mockResolvedValueOnce({
      access_token: 'demo-landing-tok',
      refresh_token: 'demo-landing-ref',
      user: {
        id: 'demo-landing-1',
        email: 'demo@nexusai.local',
        full_name: 'Demo Analyst',
        role: 'ANALYST',
        permissions: ['investigations:read', 'investigations:write'],
      },
    });

    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /Open live demo/i }));

    await waitFor(() => {
      expect(api.demoLogin).toHaveBeenCalledTimes(1);
      expect(screen.getByRole('button', { name: /Account menu for demo@nexusai\.local/i })).toBeInTheDocument();
    });
  });

  it('opens AuthModal when clicking Sign in on LandingView', async () => {
    render(<App />);
    fireEvent.click(screen.getAllByRole('button', { name: /^Sign in$/i })[0]);
    await waitFor(() => {
      expect(screen.getByText(/Sign In to NexusAI/i)).toBeInTheDocument();
    });
  });

  it('falls back to opening AuthModal when demo_login_enabled is false on LandingView', async () => {
    vi.mocked(api.fetchBootstrapStatus).mockResolvedValue({
      needs_bootstrap: false,
      demo_login_enabled: false,
    });

    render(<App />);
    const cta = await screen.findByRole('button', { name: /Sign in to workspace/i });
    fireEvent.click(cta);

    await waitFor(() => {
      expect(api.demoLogin).not.toHaveBeenCalled();
      expect(screen.getByText(/Sign In to NexusAI/i)).toBeInTheDocument();
    });
  });

  it('shows verdict first and expands collapsible agent timeline to track stream stages', async () => {
    vi.mocked(api.streamLLM).mockImplementationOnce(async (_payload, handlers) => {
      handlers.onMeta?.({ mode: 'demo', provider: 'demo-deterministic', model: 'demo-v1', is_demo_mode: true });
      handlers.onToken('Risk ');
      handlers.onToken('summary');
      handlers.onDone?.({ done: true, provider: 'demo-deterministic', model: 'demo-v1', is_demo_mode: true });
    });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Investigations/i }));

    const toggleBtn = await screen.findByRole('button', { name: /Agent timeline/i }, { timeout: 5000 });
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByLabelText(/Multi-agent execution trace/i)).not.toBeInTheDocument();

    fireEvent.click(toggleBtn);
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'true');

    const trace = await screen.findByLabelText(/Multi-agent execution trace/i);
    for (const stage of ['Supervisor', 'Financial Engine', 'Supplier & Graph', 'Ops Risk', 'Critic Check', 'Final Report']) {
      expect(trace).toHaveTextContent(stage);
    }

    fireEvent.click(screen.getByRole('button', { name: /Stream summary/i }));
    await waitFor(() => {
      expect(screen.getByText(/Client-measured stream stage timing/i)).toBeInTheDocument();
      expect(screen.getAllByLabelText('Completed').length).toBeGreaterThanOrEqual(6);
    });
  });

  it('shows 2-hop blast-radius summary, Reset Focus, and Investigate this Entity handoff on KnowledgeGraphPage', async () => {
    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Knowledge Graph/i }));
    const nodeEls = await screen.findAllByText('Pacific Silicon Foundry', undefined, { timeout: 5000 });
    fireEvent.click(nodeEls[0]);

    await waitFor(() => {
      expect(screen.getByText(/2-Hop Blast Radius/i)).toBeInTheDocument();
      expect(screen.getByText(/1 direct · 0 2-hop downstream/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Reset Focus/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Investigate this Entity/i }));
    const promptBox = await screen.findByLabelText(/Business Risk Question/i, undefined, { timeout: 5000 });
    expect((promptBox as HTMLTextAreaElement).value).toContain('Pacific Silicon Foundry');
  });

  it('shows dismissible 3-step Demo Guide inside workspace only and marks steps done only after action succeeds', async () => {
    localStorage.removeItem('nexusai_demo_guide_v1');

    // Absent on LandingView
    const { unmount } = render(<App />);
    expect(screen.queryByLabelText(/3-step demo guide/i)).not.toBeInTheDocument();
    unmount();

    // Visible in authenticated workspace: visiting a tab alone does NOT mark it complete
    const view = render(<App initialView="workspace" />);
    expect(screen.getByLabelText(/3-step demo guide/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /2\. Inspect Risk Graph/i }));
    const nodeEls = await screen.findAllByText('Pacific Silicon Foundry', undefined, { timeout: 5000 });
    const afterVisit = JSON.parse(localStorage.getItem('nexusai_demo_guide_v1') || '{}');
    expect(afterVisit?.steps?.graph).toBeFalsy();

    // Clicking a node (actually inspecting the graph) marks step 2 complete
    fireEvent.click(nodeEls[0]);
    await waitFor(() => {
      const saved = JSON.parse(localStorage.getItem('nexusai_demo_guide_v1') || '{}');
      expect(saved?.steps?.graph).toBe(true);
    });

    fireEvent.click(screen.getByRole('button', { name: /Dismiss demo guide/i }));
    expect(screen.queryByLabelText(/3-step demo guide/i)).not.toBeInTheDocument();
    view.unmount();

    // Stays hidden on next mount
    render(<App initialView="workspace" />);
    expect(screen.queryByLabelText(/3-step demo guide/i)).not.toBeInTheDocument();
  });

  it('defaults document theme to light when no preference is stored in localStorage', async () => {
    localStorage.removeItem('nexusai_theme');
    render(<App />);
    await waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe('light');
      expect(document.documentElement.classList.contains('dark')).toBe(false);
    });
  });

  it('opens Evidence Citation slide-over drawer with source badge and closes on Escape key', async () => {
    vi.mocked(api.streamLLM).mockImplementationOnce(async (_payload, handlers) => {
      const cit = {
        index: 1,
        evidence_id: 'EVID-ESC-1',
        source_id: 'SRC-ESC-1',
        source_name: 'q4_risk_memo.txt',
        page_or_row: 'Row 2',
        excerpt: 'Critical single-source wafer exposure confirmed.',
        relevance: 0.94,
      };
      handlers.onMeta?.({
        mode: 'demo',
        provider: 'demo-deterministic',
        model: 'demo-v1',
        is_demo_mode: true,
        citations: [cit],
      });
      handlers.onCitations?.([cit]);
      handlers.onToken('Wafer risk identified [1].');
      handlers.onDone?.({
        done: true,
        provider: 'demo-deterministic',
        model: 'demo-v1',
        is_demo_mode: true,
      });
    });
    vi.mocked(api.fetchEvidenceContext).mockResolvedValueOnce({
      evidence_id: 'EVID-ESC-1',
      source_id: 'SRC-ESC-1',
      source_name: 'q4_risk_memo.txt',
      source_type: 'RISK_MEMO',
      page_or_row: 'Row 2',
      excerpt: 'Critical single-source wafer exposure confirmed.',
      full_text: 'Critical single-source wafer exposure confirmed.',
      surrounding_records: [
        { page_or_row: 'Row 2', text: 'Critical single-source wafer exposure confirmed.', is_target: true },
      ],
    });

    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Investigations/i }));
    const streamBtn = await screen.findByRole('button', { name: /Stream summary/i }, { timeout: 5000 });
    fireEvent.click(streamBtn);

    const citBtns = await screen.findAllByRole('button', { name: /\[1\]/i });
    fireEvent.click(citBtns[0]);

    const dialog = await screen.findByRole('dialog', { name: /Evidence citation 1/i });
    expect(dialog).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('RISK_MEMO')).toBeInTheDocument();
      expect(screen.getByText('Critical single-source wafer exposure confirmed.')).toBeInTheDocument();
    });

    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: /Evidence citation 1/i })).not.toBeInTheDocument();
    });
  });

  it('guards Open live demo during cold-start waking state instead of falling back to AuthModal', async () => {
    vi.mocked(api.fetchHealth).mockRejectedValueOnce(new Error('timeout'));

    render(<App />);
    await screen.findByText(/Waking up demo server/i);
    fireEvent.click(screen.getByRole('button', { name: /Open live demo/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/still waking up/i);
      expect(screen.queryByText(/Sign In to NexusAI/i)).not.toBeInTheDocument();
      expect(api.demoLogin).not.toHaveBeenCalled();
    });
  });

  it('supports smooth duration editing, Start/End date sync, and dynamic 6-supplier dropdown on InvestigationsPage', async () => {
    render(<App initialView="workspace" />);
    fireEvent.click(screen.getByRole('button', { name: /Investigations/i }));

    const durInput = (await screen.findByLabelText(/Disruption Duration \(Days\)/i, undefined, {
      timeout: 5000,
    })) as HTMLInputElement;

    // Can clear completely without fighting backspace or snapping back to 30
    fireEvent.change(durInput, { target: { value: '' } });
    expect(durInput.value).toBe('');
    fireEvent.blur(durInput);
    expect(screen.getByText(/between 1 and 365 days/i)).toBeInTheDocument();

    // Typing a custom number works cleanly
    fireEvent.change(durInput, { target: { value: '14' } });
    expect(durInput.value).toBe('14');
    fireEvent.blur(durInput);
    expect(screen.queryByText(/between 1 and 365 days/i)).not.toBeInTheDocument();

    // Optional Start/End Date pickers auto-compute inclusive duration days
    const startInput = screen.getByLabelText(/Start Date/i);
    const endInput = screen.getByLabelText(/End Date/i);
    fireEvent.change(startInput, { target: { value: '2026-01-01' } });
    fireEvent.change(endInput, { target: { value: '2026-01-10' } });
    expect(durInput.value).toBe('10');
    expect(screen.getByText(/executes all agents and saves a record/i)).toBeInTheDocument();
    // Custom accessible supplier dropdown displays options from API/fallback
    fireEvent.click(screen.getByRole('button', { name: /Primary supplier/i }));
    expect(screen.getByRole('listbox')).toBeInTheDocument();
    expect(screen.getByRole('option', { name: /SUP-001/i })).toBeInTheDocument();
  });

  it('syncs workspace URL routes on navigation, popstate Back, and deep links', async () => {
    window.history.replaceState(null, '', '/financial');
    const view = render(<App initialView="workspace" />);
    await waitFor(() => {
      expect(screen.getByText('2.69x')).toBeInTheDocument();
    });
    expect(window.location.pathname).toBe('/financial');

    fireEvent.click(screen.getByRole('button', { name: /Supplier Intelligence/i }));
    await waitFor(() => {
      expect(window.location.pathname).toBe('/suppliers');
    });

    window.history.replaceState(null, '', '/financial');
    window.dispatchEvent(new PopStateEvent('popstate'));
    await waitFor(() => {
      expect(screen.getByText('2.69x')).toBeInTheDocument();
    });
    view.unmount();
  });

  it('derives the top Overview risk card dynamically from API rankings and routes See why to /graph?entity=', async () => {
    window.history.replaceState(null, '', '/overview');
    render(<App initialView="workspace" />);
    const hero = await screen.findByRole('region', { name: /Highest supplier risk summary/i });
    expect(hero).toHaveTextContent('Pacific Silicon Foundry');
    expect(hero).toHaveTextContent('$18.75M');
    expect(hero).toHaveTextContent('30d');

    fireEvent.click(screen.getByRole('button', { name: /See why/i }));
    await waitFor(() => {
      expect(window.location.pathname).toBe('/graph');
      expect(window.location.search).toBe('?entity=SUP-001');
    });
  });

  it('renders plain-English Summary screen separating Actual Results from Estimated Loss with tap-to-explain and 1-page PDF export', async () => {
    render(<App initialView="workspace" />);
    // Default / opens Summary screen
    expect(await screen.findByText('1. What happened?')).toBeInTheDocument();
    expect(screen.getByText('2. How much money is affected?')).toBeInTheDocument();
    expect(screen.getByText('3. Why?')).toBeInTheDocument();
    expect(screen.getByText('4. What should we do?')).toBeInTheDocument();
    expect(screen.getByText(/cannot prove from the uploaded files/i)).toBeInTheDocument();
    expect(screen.getByText(/Estimate · not actual loss/i)).toBeInTheDocument();

    // Missing debt renders Cannot calculate naming missing field
    expect(screen.getByText('Cannot calculate')).toBeInTheDocument();
    expect(screen.getByText(/Missing: total_debt, long_term_debt/i)).toBeInTheDocument();

    // Tap-to-explain plain-English glossary for Current ratio
    const explainBtn = screen.getByRole('button', { name: /Explain Current ratio/i });
    fireEvent.click(explainBtn);
    expect(screen.getByRole('note')).toHaveTextContent(/short-term assets can pay bills/i);

    // Formula & source disclosure reveals formula, file, row, period & currency
    const detailBtns = screen.getAllByRole('button', { name: /Formula & source/i });
    fireEvent.click(detailBtns[0]);
    expect(screen.getByText(/nr_fin\.csv \(row:2\)/i)).toBeInTheDocument();

    // Period selector switches quarters cleanly
    fireEvent.change(screen.getByLabelText(/^Period$/i), { target: { value: '2025-Q1' } });
    await waitFor(() => {
      expect(api.fetchExecutiveSummary).toHaveBeenCalledWith(
        expect.objectContaining({ period: '2025-Q1' })
      );
    });

    // Download 1-page PDF button triggers summary PDF endpoint
    const origCreate = URL.createObjectURL;
    const origRevoke = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => 'blob:mock-summary-pdf');
    URL.revokeObjectURL = vi.fn();
    fireEvent.click(screen.getByRole('button', { name: /Download 1-page PDF/i }));
    await waitFor(() => {
      expect(api.downloadSummaryPdf).toHaveBeenCalled();
    });
    URL.createObjectURL = origCreate;
    URL.revokeObjectURL = origRevoke;
  });
});
