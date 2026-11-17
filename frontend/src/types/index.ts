export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export interface HealthStatus {
  status: string;
  project: string;
  version: string;
  demo_mode: boolean;
  environment: string;
  services: {
    database: { status: string; details?: string };
    knowledge_graph: { status: string; details?: string };
    llm_engine: { status: string; details?: string };
    vector_store: { status: string; details?: string };
  };
}

export interface SupplierItem {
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

export interface FinancialMetric {
  period: string;
  revenue: number;
  gross_profit: number;
  operating_income: number;
  net_income: number;
  cash_and_equivalents: number;
  current_assets: number;
  current_liabilities: number;
  total_debt: number;
  operating_cash_flow: number;
}

export interface InventoryItem {
  part_id: string;
  part_name: string;
  supplier_id: string;
  safety_stock_units: number;
  current_stock_units: number;
  daily_consumption_units: number;
  buffer_days: number;
  reorder_lead_time_days: number;
  unit_cost_usd: number;
  finished_product: string;
  daily_revenue_impact_usd: number;
}

export interface AgentTask {
  id: string;
  agent_name: string;
  task_description: string;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'REJECTED';
  confidence_score?: number;
  started_at?: string;
  completed_at?: string;
  output_data?: Record<string, any>;
}

export interface EvidenceItem {
  id: string;
  source_type: string;
  source_name: string;
  page_or_row?: string;
  extracted_text: string;
  entity_associated?: string;
  verification_status: 'VERIFIED' | 'CONTESTED' | 'REJECTED';
  confidence_score: number;
}

export interface Recommendation {
  id: string;
  priority: 'HIGH' | 'MEDIUM' | 'LOW';
  action_title: string;
  action_details: string;
  estimated_cost_usd?: number;
  estimated_risk_reduction?: number;
  status: 'PENDING_APPROVAL' | 'APPROVED' | 'REJECTED';
  decision_notes?: string;
}

export interface Investigation {
  id: string;
  title: string;
  description?: string;
  target_entity: string;
  status: 'CREATED' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  risk_level?: RiskLevel;
  risk_score?: number;
  created_at: string;
  updated_at: string;
  tasks: AgentTask[];
  evidence_items: EvidenceItem[];
  recommendations: Recommendation[];
}
