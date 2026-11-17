import pytest
from backend.app.schemas.analytics import (
    SupplierRecord,
    InventoryRecord,
    ScenarioParameters,
)
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.analytics.operational import OperationalIntelligenceEngine
from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.analytics.propagation import CrossDomainPropagationEngine
from backend.app.api.v1.analytics import (
    analyze_financials,
    analyze_suppliers,
    analyze_operational,
    run_simulation,
    trace_cross_domain_risk,
    get_default_datasets,
    PropagationRequest,
)


# ---------------------------------------------------------------------------
# 1. SUPPLIER RISK ENGINE TESTS
# ---------------------------------------------------------------------------

def test_supplier_risk_engine_synthetic_dataset():
    suppliers = [
        SupplierRecord(
            supplier_id="SUP-001",
            name="Pacific Silicon Foundry",
            tier=1,
            country="Taiwan",
            category="Microprocessors & ASICs",
            lead_time_days=45,
            single_source=True,
            financial_rating="A-",
            reliability_score=0.94,
            annual_spend_usd=42_500_000.0,
        ),
        SupplierRecord(
            supplier_id="SUP-002",
            name="Kyoto Precision Optics",
            tier=1,
            country="Japan",
            category="Sensor Lenses & Glass",
            lead_time_days=30,
            single_source=False,
            financial_rating="A+",
            reliability_score=0.98,
            annual_spend_usd=18_200_000.0,
        ),
        SupplierRecord(
            supplier_id="SUP-003",
            name="Dongguan Lithium Cell Co",
            tier=1,
            country="China",
            category="Battery Packs 5000mAh",
            lead_time_days=28,
            single_source=True,
            financial_rating="BB+",
            reliability_score=0.82,
            annual_spend_usd=28_000_000.0,
        ),
    ]

    report = SupplierRiskEngine.analyze(suppliers)
    assert report.total_suppliers == 3
    total_expected_spend = 42_500_000.0 + 18_200_000.0 + 28_000_000.0  # 88,700,000
    assert report.total_annual_spend_usd == pytest.approx(total_expected_spend, abs=1.0)

    # Pacific Silicon share = 42.5 / 88.7 = 47.91% -> HHI contrib = ~2295.8
    # Kyoto share = 18.2 / 88.7 = 20.52% -> HHI contrib = ~421.0
    # Dongguan share = 28.0 / 88.7 = 31.57% -> HHI contrib = ~996.5
    # Total HHI = ~3713 -> HIGH
    assert report.herfindahl_hirschman_index > 2500.0
    assert report.hhi_market_concentration == "HIGH"

    # Single source check: SUP-001 and SUP-003 are single-source
    assert report.single_source_count == 2
    assert report.single_source_spend_usd == 42_500_000.0 + 28_000_000.0
    assert report.single_source_spend_pct > 75.0

    # Criticality tier
    assert "Pacific Silicon Foundry" in report.top_critical_suppliers


def test_supplier_risk_engine_empty_and_zero():
    empty_report = SupplierRiskEngine.analyze([])
    assert empty_report.total_suppliers == 0
    assert empty_report.herfindahl_hirschman_index == 0.0
    assert empty_report.hhi_market_concentration == "UNCONCENTRATED"


# ---------------------------------------------------------------------------
# 2. OPERATIONAL INTELLIGENCE ENGINE TESTS
# ---------------------------------------------------------------------------

def test_operational_engine_bottleneck_detection():
    items = [
        InventoryRecord(
            part_id="PART-MCU-88",
            part_name="Edge AI Microcontroller 5nm",
            supplier_id="SUP-001",
            safety_stock_units=15000,
            current_stock_units=22500,
            daily_consumption_units=750,
            reorder_lead_time_days=45,
            unit_cost_usd=145.0,
            finished_product="Apex Neural Pro X",
            daily_revenue_impact_usd=1250000.0,
        ),
        InventoryRecord(
            part_id="PART-THM-99",
            part_name="Vapor Chamber Heat Sink",
            supplier_id="SUP-004",
            safety_stock_units=8000,
            current_stock_units=9600,
            daily_consumption_units=600,
            reorder_lead_time_days=35,
            unit_cost_usd=38.0,
            finished_product="Apex Neural Pro X",
            daily_revenue_impact_usd=1000000.0,
        ),
    ]

    report = OperationalIntelligenceEngine.analyze(items)
    assert report.total_parts_analyzed == 2

    # MCU DoS = 22500 / 750 = 30.0 days
    # Heat sink DoS = 9600 / 600 = 16.0 days -> Heat sink is bottleneck!
    assert report.minimum_days_of_supply == 16.0
    assert "Vapor Chamber Heat Sink" in report.critical_bottleneck_part

    # Heat sink has reorder lead time 35 days vs 16 days DoS -> lead time exposure gap = 19 days!
    assert report.assembly_downtime_threat_days == 19.0


def test_operational_engine_zero_consumption():
    item = InventoryRecord(
        part_id="PART-IDLE",
        part_name="Idle Maintenance Part",
        supplier_id="SUP-999",
        safety_stock_units=100,
        current_stock_units=500,
        daily_consumption_units=0,  # Zero consumption
        reorder_lead_time_days=10,
        unit_cost_usd=10.0,
        finished_product="General",
        daily_revenue_impact_usd=0.0,
    )
    report = OperationalIntelligenceEngine.analyze([item])
    assert report.total_parts_analyzed == 1
    assert report.parts_at_stockout_risk[0].days_of_supply == 999.0


# ---------------------------------------------------------------------------
# 3. SCENARIO SIMULATION ENGINE TESTS
# ---------------------------------------------------------------------------

def test_scenario_simulation_taiwan_semiconductor_halt():
    params = ScenarioParameters(
        scenario_name="Taiwan Semiconductor Halt",
        scenario_type="SUPPLIER_FAILURE",
        affected_supplier_id="SUP-001",
        disruption_duration_days=45,
    )

    result = ScenarioSimulationEngine.simulate(params)

    # Pacific Silicon inventory buffer is 30.0 days
    assert result.available_buffer_days == 30.0
    # Net downtime = 45 - 30 = 15.0 days
    assert result.net_downtime_days == 15.0
    # Expected daily revenue loss is $1,250,000 -> $18,750,000 total loss
    assert result.stressed.revenue_loss_usd == pytest.approx(18_750_000.0, abs=1e-2)
    assert result.delta_revenue_usd == pytest.approx(-18_750_000.0, abs=1e-2)

    # Net income and working capital must deteriorate
    assert result.stressed.net_income_usd < result.baseline.net_income_usd
    assert result.stressed.working_capital_usd < result.baseline.working_capital_usd
    assert result.delta_revenue_pct < 0
    assert len(result.mitigation_options) >= 3


def test_scenario_simulation_with_alternative_supplier():
    params = ScenarioParameters(
        scenario_name="Mitigated Taiwan Halt",
        scenario_type="SUPPLIER_FAILURE",
        affected_supplier_id="SUP-001",
        disruption_duration_days=45,
        alternative_supplier_available=True,
        alternative_supplier_cost_premium_pct=25.0,
        alternative_supplier_lead_time_delay_days=5,
    )

    result = ScenarioSimulationEngine.simulate(params)
    # Downtime with alternative supplier should be shortened to 5 days
    assert result.net_downtime_days == 5.0
    # Revenue loss is reduced to 5 * 1.25M = $6.25M
    assert result.stressed.revenue_loss_usd == pytest.approx(6_250_000.0, abs=1e-2)


# ---------------------------------------------------------------------------
# 4. CROSS-DOMAIN PROPAGATION ENGINE TESTS
# ---------------------------------------------------------------------------

def test_cross_domain_risk_propagation():
    engine = CrossDomainPropagationEngine()
    result = engine.trace_disruption(supplier_id="SUP-001", disruption_days=45)

    assert result.origin_supplier_id == "SUP-001"
    assert result.origin_supplier_name == "Pacific Silicon Foundry"
    assert len(result.propagation_chain) == 7

    # Verify domain sequence
    domain_seq = [hop.domain for hop in result.propagation_chain]
    assert domain_seq == [
        "SUPPLIER",
        "MATERIAL",
        "INVENTORY",
        "PRODUCTION",
        "REVENUE",
        "CASH_FLOW",
        "COVENANT",
    ]

    # Verify quantitative totals
    assert result.total_financial_exposure_usd == 18_750_000.0
    assert "Apex Neural Pro X" in result.impacted_products


# ---------------------------------------------------------------------------
# 5. API ROUTE CONTROLLER TESTS
# ---------------------------------------------------------------------------

def test_api_analytics_endpoints():
    # 1. Financial analysis endpoint
    fin_report = analyze_financials(None)
    assert fin_report.entity_name == "Apex Global Technologies"
    assert fin_report.liquidity.current_ratio.value > 1.0

    # 2. Supplier analysis endpoint
    supp_report = analyze_suppliers(None)
    assert supp_report.total_suppliers >= 6
    assert supp_report.herfindahl_hirschman_index > 0

    # 3. Operational analysis endpoint
    ops_report = analyze_operational(None)
    assert ops_report.total_parts_analyzed >= 5

    # 4. Simulation endpoint
    sim_result = run_simulation(
        ScenarioParameters(
            scenario_name="Test Sim",
            affected_supplier_id="SUP-001",
            disruption_duration_days=35,
        )
    )
    assert sim_result.net_downtime_days == 5.0

    # 5. Propagation endpoint
    prop_result = trace_cross_domain_risk(
        PropagationRequest(supplier_id="SUP-001", disruption_days=45)
    )
    assert len(prop_result.propagation_chain) == 7

    # 6. Default datasets endpoint
    datasets = get_default_datasets()
    assert "suppliers" in datasets
    assert len(datasets["suppliers"]) >= 6
