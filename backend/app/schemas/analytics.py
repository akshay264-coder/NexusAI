from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class MetricResult(BaseModel):
    value: Optional[float] = None
    is_available: bool = True
    status: str = "calculated"  # calculated | cannot_calculate
    unit: str = "ratio"  # ratio, percentage, days, USD
    formula: str
    explanation: str
    missing_fields: List[str] = Field(default_factory=list)
    inputs_used: Dict[str, Any] = Field(default_factory=dict)
    sources: List[Dict[str, str]] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    risk_signal: Optional[str] = None  # HEALTHY, MODERATE, ELEVATED, CRITICAL, NOT_APPLICABLE


class FinancialStatementInput(BaseModel):
    entity_name: str = "Target Entity"
    period: str = "LTM / Recent Quarter"
    days_in_period: int = Field(default=90, description="90 for quarter, 365 for annual")
    revenue: Optional[float] = None
    cogs: Optional[float] = None
    gross_profit: Optional[float] = None
    operating_expenses: Optional[float] = None
    operating_income: Optional[float] = None
    net_income: Optional[float] = None
    cash_and_equivalents: Optional[float] = None
    marketable_securities: Optional[float] = 0.0
    accounts_receivable: Optional[float] = None
    inventory: Optional[float] = None
    current_assets: Optional[float] = None
    total_assets: Optional[float] = None
    accounts_payable: Optional[float] = None
    short_term_debt: Optional[float] = 0.0
    current_liabilities: Optional[float] = None
    long_term_debt: Optional[float] = 0.0
    total_debt: Optional[float] = None
    total_liabilities: Optional[float] = None
    total_equity: Optional[float] = None
    retained_earnings: Optional[float] = None
    operating_cash_flow: Optional[float] = None
    market_value_equity: Optional[float] = None


class LiquidityAnalysis(BaseModel):
    working_capital: MetricResult
    current_ratio: MetricResult
    quick_ratio: MetricResult
    cash_ratio: MetricResult
    liquidity_health_summary: str


class ProfitabilityAnalysis(BaseModel):
    gross_profit_margin: MetricResult
    operating_profit_margin: MetricResult
    net_profit_margin: MetricResult
    return_on_assets: MetricResult
    return_on_equity: MetricResult
    profitability_health_summary: str


class EfficiencyAnalysis(BaseModel):
    days_sales_outstanding: MetricResult
    days_inventory_outstanding: MetricResult
    days_payable_outstanding: MetricResult
    cash_conversion_cycle: MetricResult
    efficiency_summary: str


class SolvencyAnalysis(BaseModel):
    debt_to_equity: MetricResult
    debt_to_assets: MetricResult
    solvency_summary: str


class AltmanZScoreOutput(BaseModel):
    z_score: Optional[float] = None
    is_available: bool = True
    model_type: str = "Altman Z-Score (Public Manufacturing)"
    zone: str = "UNKNOWN"  # SAFE, GREY, DISTRESS
    x1_working_capital_to_assets: Optional[float] = None
    x2_retained_earnings_to_assets: Optional[float] = None
    x3_ebit_to_assets: Optional[float] = None
    x4_equity_to_liabilities: Optional[float] = None
    x5_sales_to_assets: Optional[float] = None
    formula: str
    interpretation: str
    limitations: List[str]


class FinancialAnalysisReport(BaseModel):
    entity_name: str
    period: str
    liquidity: LiquidityAnalysis
    profitability: ProfitabilityAnalysis
    efficiency: EfficiencyAnalysis
    solvency: SolvencyAnalysis
    altman_z_score: AltmanZScoreOutput
    composite_financial_risk_score: Optional[float] = None  # 0 to 100
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL, CANNOT_CALCULATE
    key_vulnerabilities: List[str]
    company_id: Optional[str] = None
    is_demo: Optional[bool] = None
    currency: Optional[str] = None
    data_status: str = "ok"  # ok | partial | missing_data
    missing_inputs: List[str] = Field(default_factory=list)
    sources: List[Dict[str, str]] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MODULE 2: SUPPLIER RISK SCHEMAS
# ---------------------------------------------------------------------------

class SupplierRecord(BaseModel):
    supplier_id: str
    name: str
    tier: int = 1
    country: str
    category: str
    lead_time_days: int
    single_source: bool
    financial_rating: str
    reliability_score: float  # 0.0 to 1.0
    annual_spend_usd: float
    criticality: Optional[str] = "MEDIUM"


class SupplierRiskItem(BaseModel):
    supplier_id: str
    name: str
    spend_share_pct: float
    hhi_contribution: float
    criticality_score: float  # 0 to 100
    criticality_tier: str     # CRITICAL, HIGH, MEDIUM, LOW
    single_source: bool
    country: str
    lead_time_days: int
    risk_factors: List[str]


class GeographicConcentration(BaseModel):
    country: str
    supplier_count: int
    total_spend_usd: float
    spend_share_pct: float
    risk_level: str


class SupplierRiskReport(BaseModel):
    total_suppliers: int
    total_annual_spend_usd: float
    herfindahl_hirschman_index: float
    hhi_market_concentration: str  # UNCONCENTRATED, MODERATE, HIGH
    single_source_count: int
    single_source_spend_usd: float
    single_source_spend_pct: float
    geographic_distribution: List[GeographicConcentration]
    supplier_rankings: List[SupplierRiskItem]
    top_critical_suppliers: List[str]
    risk_summary: str
    company_id: Optional[str] = None
    is_demo: Optional[bool] = None
    currency: Optional[str] = None
    data_status: str = "ok"  # ok | partial | missing_data
    missing_inputs: List[str] = Field(default_factory=list)
    sources: List[Dict[str, str]] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MODULE 3: OPERATIONAL INTELLIGENCE SCHEMAS
# ---------------------------------------------------------------------------

class InventoryRecord(BaseModel):
    part_id: str
    part_name: str
    supplier_id: str
    safety_stock_units: float
    current_stock_units: float
    daily_consumption_units: float
    reorder_lead_time_days: int
    unit_cost_usd: float
    finished_product: str
    daily_revenue_impact_usd: float


class PartOperationalRisk(BaseModel):
    part_id: str
    part_name: str
    supplier_id: str
    finished_product: str
    days_of_supply: float
    safety_stock_deficit_units: float
    reorder_point_units: float
    lead_time_exposure_days: float
    stockout_probability_30d: float  # 0.0 to 1.0 based on normal lead-time demand
    is_bottleneck: bool
    daily_revenue_exposure_usd: float
    status: str  # ADEQUATE, WARNING, CRITICAL


class OperationalAnalysisReport(BaseModel):
    total_parts_analyzed: int
    critical_bottleneck_part: Optional[str]
    minimum_days_of_supply: float
    total_safety_stock_units: float
    inventory_valuation_usd: float
    parts_at_stockout_risk: List[PartOperationalRisk]
    assembly_downtime_threat_days: float
    operational_health_summary: str
    company_id: Optional[str] = None
    is_demo: Optional[bool] = None
    currency: Optional[str] = None
    data_status: str = "ok"  # ok | partial | missing_data
    missing_inputs: List[str] = Field(default_factory=list)
    sources: List[Dict[str, str]] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MODULE 4: SCENARIO SIMULATION SCHEMAS
# ---------------------------------------------------------------------------

class ScenarioParameters(BaseModel):
    scenario_name: str = "Supplier Disruption Scenario"
    scenario_type: str = "SUPPLIER_FAILURE"  # SUPPLIER_FAILURE, TRANSPORTATION_DISRUPTION, PRICE_SURGE, DEMAND_SURGE
    affected_supplier_id: Optional[str] = None
    disruption_duration_days: int = Field(default=45, ge=1, le=365)
    material_price_increase_pct: float = Field(default=0.0, ge=-50.0, le=500.0)
    expedited_shipping_cost_usd: float = Field(default=0.0, ge=0.0)
    demand_fluctuation_pct: float = Field(default=0.0, ge=-90.0, le=300.0)
    alternative_supplier_available: bool = False
    alternative_supplier_cost_premium_pct: float = 0.0
    alternative_supplier_lead_time_delay_days: int = 0


class SimulationMetrics(BaseModel):
    production_downtime_days: float
    units_lost: float
    revenue_loss_usd: float
    cogs_impact_usd: float
    gross_profit_usd: float
    net_income_usd: float
    working_capital_usd: float
    cash_balance_usd: float
    current_ratio: float


class ScenarioSimulationResult(BaseModel):
    scenario_name: str
    scenario_type: str
    parameters: ScenarioParameters
    bottleneck_part_id: str
    bottleneck_part_name: str
    available_buffer_days: float
    net_downtime_days: float
    baseline: SimulationMetrics
    stressed: SimulationMetrics
    delta_revenue_usd: float
    delta_revenue_pct: float
    delta_net_income_usd: float
    delta_net_income_pct: float
    delta_working_capital_usd: float
    liquidity_impact_assessment: str
    mitigation_options: List[str]
    status: str = "calculated"  # calculated | cannot_calculate
    missing_fields: List[str] = Field(default_factory=list)
    inputs_used: Dict[str, Any] = Field(default_factory=dict)
    sources: List[Dict[str, str]] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    currency: Optional[str] = None
    company_id: Optional[str] = None
    is_demo: Optional[bool] = None


class ScenarioComparisonRequest(BaseModel):
    scenarios: List[ScenarioParameters] = Field(min_length=1, max_length=10)
    investigation_id: Optional[str] = None


class ScenarioComparisonResult(BaseModel):
    total_scenarios: int
    scenarios: List[ScenarioSimulationResult]
    most_severe_scenario: str
    most_resilient_scenario: str
    comparison_summary: str
    assumptions: List[str] = Field(default_factory=list)
    missing_data: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MODULE 5: CROSS-DOMAIN PROPAGATION SCHEMAS
# ---------------------------------------------------------------------------

class PropagationHop(BaseModel):
    hop_order: int
    domain: str  # SUPPLIER, MATERIAL, INVENTORY, PRODUCTION, REVENUE, CASH_FLOW, COVENANT
    entity_id: str
    entity_name: str
    metric_impact: str
    quantitative_delta: str
    confidence: float
    explanation: str
    provenance_type: str = "CALCULATED"
    evidence_ids: List[str] = Field(default_factory=list)


class CrossDomainPropagationResult(BaseModel):
    origin_supplier_id: str
    origin_supplier_name: str
    found: bool = True
    trigger_event: str
    propagation_chain: List[PropagationHop]
    total_financial_exposure_usd: float
    impacted_products: List[str]
    impacted_components: List[str] = Field(default_factory=list)
    root_cause_summary: str
    assumptions: List[str] = Field(default_factory=list)
    missing_inputs: List[str] = Field(default_factory=list)
