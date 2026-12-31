from typing import List, Optional
from backend.app.schemas.analytics import (
    ScenarioParameters,
    SimulationMetrics,
    ScenarioSimulationResult,
    ScenarioComparisonResult,
    FinancialStatementInput,
    InventoryRecord,
)


class ScenarioSimulationEngine:
    """Deterministic scenario simulation engine modeling operational shock propagation and financial stress testing."""

    # Default baseline figures for Apex Global Technologies (2024-Q4)
    DEFAULT_BASELINE_FINANCIALS = {
        "revenue": 155_000_000.0,
        "cogs": 103_000_000.0,
        "gross_profit": 52_000_000.0,
        "operating_expenses": 29_000_000.0,
        "operating_income": 23_000_000.0,
        "net_income": 17_600_000.0,
        "cash_balance": 49_000_000.0,
        "current_assets": 129_000_000.0,
        "current_liabilities": 48_000_000.0,
    }

    # Default parts catalog
    DEFAULT_PARTS_CATALOG = {
        "SUP-001": {
            "part_id": "PART-MCU-88",
            "part_name": "Edge AI Microcontroller 5nm",
            "current_stock": 22_500,
            "daily_consumption": 750,
            "daily_revenue_impact": 1_250_000.0,
            "unit_cost": 145.0,
        },
        "SUP-002": {
            "part_id": "PART-OPT-12",
            "part_name": "Ultra-Wide Dual Aperture Lens",
            "current_stock": 18_000,
            "daily_consumption": 450,
            "daily_revenue_impact": 750_000.0,
            "unit_cost": 68.0,
        },
        "SUP-003": {
            "part_id": "PART-PCB-04",
            "part_name": "12-Layer HDI Substrate",
            "current_stock": 32_000,
            "daily_consumption": 1000,
            "daily_revenue_impact": 450_000.0,
            "unit_cost": 24.5,
        },
        "SUP-004": {
            "part_id": "PART-THM-99",
            "part_name": "Vapor Chamber Heat Sink",
            "current_stock": 9_600,
            "daily_consumption": 600,
            "daily_revenue_impact": 1_000_000.0,
            "unit_cost": 38.0,
        },
        "SUP-005": {
            "part_id": "PART-BAT-50",
            "part_name": "Graphene Reinforced Cell 5000mAh",
            "current_stock": 14_400,
            "daily_consumption": 800,
            "daily_revenue_impact": 1_250_000.0,
            "unit_cost": 42.0,
        },
    }

    @classmethod
    def simulate(
        cls,
        params: ScenarioParameters,
        financial_baseline: Optional[FinancialStatementInput] = None,
        inventory_items: Optional[List[InventoryRecord]] = None,
    ) -> ScenarioSimulationResult:
        # 1. Resolve baseline financial metrics
        if financial_baseline and financial_baseline.revenue:
            base_rev = financial_baseline.revenue
            base_cogs = financial_baseline.cogs or (base_rev * 0.66)
            base_gp = financial_baseline.gross_profit or (base_rev - base_cogs)
            base_ni = financial_baseline.net_income or (base_rev * 0.11)
            base_cash = financial_baseline.cash_and_equivalents or (base_rev * 0.30)
            base_ca = financial_baseline.current_assets or (base_rev * 0.83)
            base_cl = financial_baseline.current_liabilities or (base_rev * 0.31)
        else:
            base_rev = cls.DEFAULT_BASELINE_FINANCIALS["revenue"]
            base_cogs = cls.DEFAULT_BASELINE_FINANCIALS["cogs"]
            base_gp = cls.DEFAULT_BASELINE_FINANCIALS["gross_profit"]
            base_ni = cls.DEFAULT_BASELINE_FINANCIALS["net_income"]
            base_cash = cls.DEFAULT_BASELINE_FINANCIALS["cash_balance"]
            base_ca = cls.DEFAULT_BASELINE_FINANCIALS["current_assets"]
            base_cl = cls.DEFAULT_BASELINE_FINANCIALS["current_liabilities"]

        base_wc = base_ca - base_cl
        base_cr = round(base_ca / base_cl, 2) if base_cl > 0 else 0.0

        baseline_metric_obj = SimulationMetrics(
            production_downtime_days=0.0,
            units_lost=0.0,
            revenue_loss_usd=0.0,
            cogs_impact_usd=0.0,
            gross_profit_usd=base_gp,
            net_income_usd=base_ni,
            working_capital_usd=base_wc,
            cash_balance_usd=base_cash,
            current_ratio=base_cr,
        )

        # 2. Resolve target component and inventory buffer
        supp_id = params.affected_supplier_id or "SUP-001"
        part_info = cls.DEFAULT_PARTS_CATALOG.get(
            supp_id, cls.DEFAULT_PARTS_CATALOG["SUP-001"]
        )

        # If custom inventory was provided, search for matching supplier part
        if inventory_items:
            for item in inventory_items:
                if item.supplier_id == supp_id:
                    part_info = {
                        "part_id": item.part_id,
                        "part_name": item.part_name,
                        "current_stock": item.current_stock_units,
                        "daily_consumption": item.daily_consumption_units,
                        "daily_revenue_impact": item.daily_revenue_impact_usd,
                        "unit_cost": item.unit_cost_usd,
                    }
                    break

        part_id = part_info["part_id"]
        part_name = part_info["part_name"]
        base_daily_cons = part_info["daily_consumption"]
        base_daily_rev_loss = part_info["daily_revenue_impact"]
        unit_cost = part_info["unit_cost"]

        # Apply demand_fluctuation_pct to consumption and revenue sensitivity
        demand_multiplier = max(0.0, 1.0 + (params.demand_fluctuation_pct / 100.0))
        daily_cons = base_daily_cons * demand_multiplier
        daily_rev_loss = base_daily_rev_loss * demand_multiplier

        # Calculate Available Buffer Days under effective demand rate
        buffer_days = round(part_info["current_stock"] / daily_cons, 1) if daily_cons > 0 else 999.0

        # Calculate Net Operational Downtime
        gross_disruption = float(params.disruption_duration_days)

        # If alternative supplier is available, calculate transition time
        if params.alternative_supplier_available:
            effective_delay = buffer_days + params.alternative_supplier_lead_time_delay_days
            net_downtime = max(0.0, min(gross_disruption, effective_delay) - buffer_days)
        else:
            net_downtime = max(0.0, gross_disruption - buffer_days)

        # Operational losses
        units_lost = net_downtime * daily_cons
        revenue_loss = net_downtime * daily_rev_loss

        # Raw material cost surge effect
        price_surge_usd = (base_cogs * 0.15) * (params.material_price_increase_pct / 100.0)
        expedited_fees = params.expedited_shipping_cost_usd

        # Alternative supplier cost premium
        alt_premium_usd = 0.0
        if params.alternative_supplier_available and params.alternative_supplier_cost_premium_pct > 0:
            remaining_units_procured = (gross_disruption - net_downtime) * daily_cons
            alt_premium_usd = remaining_units_procured * unit_cost * (params.alternative_supplier_cost_premium_pct / 100.0)

        # Stressed Metrics
        stressed_rev = max(0.0, base_rev - revenue_loss)

        # Variable cost saved from unproduced units (approx 60% of daily COGS proportional to loss)
        variable_cogs_saved = (revenue_loss / base_rev) * base_cogs * 0.65 if base_rev > 0 else 0.0
        stressed_cogs = base_cogs - variable_cogs_saved + price_surge_usd + expedited_fees + alt_premium_usd
        stressed_gp = stressed_rev - stressed_cogs

        # Fixed operating overhead continues during downtime
        unabsorbed_overhead = net_downtime * 250_000.0
        stressed_ni = base_ni - (revenue_loss - variable_cogs_saved) - expedited_fees - alt_premium_usd - unabsorbed_overhead

        # Working capital and cash impacts
        cash_drain = (revenue_loss * 0.25) + expedited_fees + alt_premium_usd
        stressed_cash = max(1_000_000.0, base_cash - cash_drain)
        stressed_ca = base_ca - revenue_loss * 0.40 - cash_drain
        stressed_wc = stressed_ca - base_cl
        stressed_cr = round(stressed_ca / base_cl, 2) if base_cl > 0 else 0.0

        stressed_metric_obj = SimulationMetrics(
            production_downtime_days=net_downtime,
            units_lost=round(units_lost, 0),
            revenue_loss_usd=round(revenue_loss, 2),
            cogs_impact_usd=round(price_surge_usd + expedited_fees + alt_premium_usd, 2),
            gross_profit_usd=round(stressed_gp, 2),
            net_income_usd=round(stressed_ni, 2),
            working_capital_usd=round(stressed_wc, 2),
            cash_balance_usd=round(stressed_cash, 2),
            current_ratio=stressed_cr,
        )

        # Deltas
        delta_rev = round(stressed_rev - base_rev, 2)
        delta_rev_pct = round((delta_rev / base_rev) * 100.0, 2) if base_rev > 0 else 0.0

        delta_ni = round(stressed_ni - base_ni, 2)
        delta_ni_pct = round((delta_ni / abs(base_ni)) * 100.0, 2) if base_ni != 0 else 0.0

        delta_wc = round(stressed_wc - base_wc, 2)

        # Liquidity Impact Assessment
        if stressed_cr < 1.0:
            liq_assessment = (
                f"CRITICAL: Current ratio falls to {stressed_cr} (below 1.0), triggering corporate debt covenant breach. "
                f"Working capital drops by ${abs(delta_wc):,.0f}."
            )
        elif stressed_cr < 1.5:
            liq_assessment = (
                f"ELEVATED: Current ratio compresses from {base_cr} to {stressed_cr}. "
                f"Working capital buffer reduced by ${abs(delta_wc):,.0f}."
            )
        else:
            liq_assessment = f"MODERATE: Working capital absorbed the shock. Current ratio remains solvent at {stressed_cr}."

        # Mitigation options
        mitigation_options = [
            f"Activate secondary supplier qualification for {part_name} immediately.",
            f"Increase safety stock buffer from {buffer_days:.0f} days to {gross_disruption:.0f} days.",
            "Establish standby revolving line of credit to prevent debt covenant breach during operational shocks.",
        ]
        if not params.alternative_supplier_available:
            mitigation_options.append("Initiate vendor pre-qualification in alternative geographic jurisdiction.")

        return ScenarioSimulationResult(
            scenario_name=params.scenario_name,
            scenario_type=params.scenario_type,
            parameters=params,
            bottleneck_part_id=part_id,
            bottleneck_part_name=part_name,
            available_buffer_days=buffer_days,
            net_downtime_days=net_downtime,
            baseline=baseline_metric_obj,
            stressed=stressed_metric_obj,
            delta_revenue_usd=delta_rev,
            delta_revenue_pct=delta_rev_pct,
            delta_net_income_usd=delta_ni,
            delta_net_income_pct=delta_ni_pct,
            delta_working_capital_usd=delta_wc,
            liquidity_impact_assessment=liq_assessment,
            mitigation_options=mitigation_options,
        )

    @classmethod
    def compare_scenarios(
        cls,
        scenarios: List[ScenarioParameters],
        financial_baseline: Optional[FinancialStatementInput] = None,
        inventory_items: Optional[List[InventoryRecord]] = None,
    ) -> ScenarioComparisonResult:
        """Execute and compare multiple disruption/mitigation scenarios side-by-side."""
        results = [
            cls.simulate(
                params=sc,
                financial_baseline=financial_baseline,
                inventory_items=inventory_items,
            )
            for sc in scenarios
        ]
        most_severe = min(results, key=lambda r: r.delta_net_income_usd)
        most_resilient = max(results, key=lambda r: r.delta_net_income_usd)

        assumptions = [
            "All scenarios are evaluated deterministically against the same baseline financial statement.",
            "Scenario outputs represent conditional stress-test estimates, not probabilistic forecasts.",
        ]
        missing_data: List[str] = []
        if financial_baseline is None:
            missing_data.append("Custom financial baseline not supplied; used default 2024-Q4 synthetic baseline.")
        if inventory_items is None:
            missing_data.append("Custom inventory table not supplied; used default parts catalog.")

        summary = (
            f"Compared {len(results)} scenarios. Most severe impact: '{most_severe.scenario_name}' "
            f"(Revenue delta: ${most_severe.delta_revenue_usd:,.0f}, Net Income delta: ${most_severe.delta_net_income_usd:,.0f}). "
            f"Most resilient outcome: '{most_resilient.scenario_name}' "
            f"(Net Income delta: ${most_resilient.delta_net_income_usd:,.0f})."
        )
        return ScenarioComparisonResult(
            total_scenarios=len(results),
            scenarios=results,
            most_severe_scenario=most_severe.scenario_name,
            most_resilient_scenario=most_resilient.scenario_name,
            comparison_summary=summary,
            assumptions=assumptions,
            missing_data=missing_data,
        )


def simulate_strict_company_scenario(
    params: ScenarioParameters,
    company_id: str,
    financial_baseline: Optional[FinancialStatementInput],
    inventory_items: List[InventoryRecord],
    sources: Optional[List[dict]] = None,
    currency: str = "USD",
    extra_missing: Optional[List[str]] = None,
) -> ScenarioSimulationResult:
    """Strict scenario simulation for real company workspaces.

    NEVER falls back to Apex defaults, SUP-001, or fabricated ratio multipliers.
    If any required baseline financial or part field is missing, returns
    status='cannot_calculate' listing the exact missing fields.
    """
    missing: List[str] = list(extra_missing or [])

    if financial_baseline is None:
        missing.append("financials dataset (revenue, cogs, net_income, cash_and_equivalents, current_assets, current_liabilities)")
    else:
        for f_name in ("revenue", "cogs", "net_income", "cash_and_equivalents", "current_assets", "current_liabilities"):
            if getattr(financial_baseline, f_name, None) is None:
                missing.append(f"financials.{f_name}")

    supp_id = (params.affected_supplier_id or "").strip()
    if not supp_id:
        missing.append("affected_supplier_id")

    matched_item: Optional[InventoryRecord] = None
    if supp_id and inventory_items:
        for item in inventory_items:
            if item.supplier_id == supp_id:
                matched_item = item
                break
    if supp_id and matched_item is None:
        missing.append(f"inventory/link record for supplier '{supp_id}' (with stock, daily consumption, unit cost, daily revenue impact)")

    if missing:
        zero_metrics = SimulationMetrics(
            production_downtime_days=0.0,
            units_lost=0.0,
            revenue_loss_usd=0.0,
            cogs_impact_usd=0.0,
            gross_profit_usd=0.0,
            net_income_usd=0.0,
            working_capital_usd=0.0,
            cash_balance_usd=0.0,
            current_ratio=0.0,
        )
        dedup_missing = list(dict.fromkeys(missing))
        return ScenarioSimulationResult(
            scenario_name=params.scenario_name,
            scenario_type=params.scenario_type,
            parameters=params,
            bottleneck_part_id=matched_item.part_id if matched_item else "",
            bottleneck_part_name=matched_item.part_name if matched_item else "Unavailable",
            available_buffer_days=0.0,
            net_downtime_days=0.0,
            baseline=zero_metrics,
            stressed=zero_metrics,
            delta_revenue_usd=0.0,
            delta_revenue_pct=0.0,
            delta_net_income_usd=0.0,
            delta_net_income_pct=0.0,
            delta_working_capital_usd=0.0,
            liquidity_impact_assessment=f"Cannot calculate scenario: missing {', '.join(dedup_missing)}.",
            mitigation_options=[],
            status="cannot_calculate",
            missing_fields=dedup_missing,
            inputs_used={"affected_supplier_id": supp_id or None, "disruption_duration_days": params.disruption_duration_days},
            sources=list(sources or []),
            assumptions=[],
            currency=currency,
            company_id=company_id,
            is_demo=False,
        )

    assert financial_baseline is not None and matched_item is not None
    base_rev = float(financial_baseline.revenue)
    base_cogs = float(financial_baseline.cogs)
    base_gp = float(financial_baseline.gross_profit) if financial_baseline.gross_profit is not None else (base_rev - base_cogs)
    base_ni = float(financial_baseline.net_income)
    base_cash = float(financial_baseline.cash_and_equivalents)
    base_ca = float(financial_baseline.current_assets)
    base_cl = float(financial_baseline.current_liabilities)
    base_wc = base_ca - base_cl
    base_cr = round(base_ca / base_cl, 2) if base_cl > 0 else 0.0

    demand_mult = max(0.0, 1.0 + (params.demand_fluctuation_pct / 100.0))
    daily_cons = matched_item.daily_consumption_units * demand_mult
    daily_rev_loss = matched_item.daily_revenue_impact_usd * demand_mult
    buffer_days = round(matched_item.current_stock_units / daily_cons, 1) if daily_cons > 0 else 0.0
    gross_disruption = float(params.disruption_duration_days)

    if params.alternative_supplier_available:
        effective_delay = buffer_days + params.alternative_supplier_lead_time_delay_days
        net_downtime = max(0.0, min(gross_disruption, effective_delay) - buffer_days)
    else:
        net_downtime = max(0.0, gross_disruption - buffer_days)

    units_lost = net_downtime * daily_cons
    revenue_loss = net_downtime * daily_rev_loss
    price_surge = (base_cogs * 0.15) * (params.material_price_increase_pct / 100.0)
    expedited_fees = params.expedited_shipping_cost_usd
    alt_premium = 0.0
    if params.alternative_supplier_available and params.alternative_supplier_cost_premium_pct > 0:
        remaining_units = (gross_disruption - net_downtime) * daily_cons
        alt_premium = remaining_units * matched_item.unit_cost_usd * (params.alternative_supplier_cost_premium_pct / 100.0)

    variable_cogs_saved = (revenue_loss / base_rev) * base_cogs * 0.65 if base_rev > 0 else 0.0
    stressed_rev = max(0.0, base_rev - revenue_loss)
    stressed_cogs = base_cogs - variable_cogs_saved + price_surge + expedited_fees + alt_premium
    stressed_gp = stressed_rev - stressed_cogs
    stressed_ni = base_ni - (revenue_loss - variable_cogs_saved) - expedited_fees - alt_premium
    cash_drain = (revenue_loss * 0.25) + expedited_fees + alt_premium
    stressed_cash = max(0.0, base_cash - cash_drain)
    stressed_ca = base_ca - revenue_loss * 0.40 - cash_drain
    stressed_wc = stressed_ca - base_cl
    stressed_cr = round(stressed_ca / base_cl, 2) if base_cl > 0 else 0.0

    delta_rev = round(stressed_rev - base_rev, 2)
    delta_rev_pct = round((delta_rev / base_rev) * 100.0, 2) if base_rev > 0 else 0.0
    delta_ni = round(stressed_ni - base_ni, 2)
    delta_ni_pct = round((delta_ni / abs(base_ni)) * 100.0, 2) if base_ni != 0 else 0.0
    delta_wc = round(stressed_wc - base_wc, 2)

    if stressed_cr < 1.0:
        liq_note = f"CRITICAL: Current ratio falls from {base_cr} to {stressed_cr} (below 1.0)."
    elif stressed_cr < 1.5:
        liq_note = f"ELEVATED: Current ratio compresses from {base_cr} to {stressed_cr}."
    else:
        liq_note = f"MODERATE: Current ratio remains {stressed_cr} after shock."

    return ScenarioSimulationResult(
        scenario_name=params.scenario_name,
        scenario_type=params.scenario_type,
        parameters=params,
        bottleneck_part_id=matched_item.part_id,
        bottleneck_part_name=matched_item.part_name,
        available_buffer_days=buffer_days,
        net_downtime_days=net_downtime,
        baseline=SimulationMetrics(
            production_downtime_days=0.0,
            units_lost=0.0,
            revenue_loss_usd=0.0,
            cogs_impact_usd=0.0,
            gross_profit_usd=round(base_gp, 2),
            net_income_usd=round(base_ni, 2),
            working_capital_usd=round(base_wc, 2),
            cash_balance_usd=round(base_cash, 2),
            current_ratio=base_cr,
        ),
        stressed=SimulationMetrics(
            production_downtime_days=net_downtime,
            units_lost=round(units_lost, 0),
            revenue_loss_usd=round(revenue_loss, 2),
            cogs_impact_usd=round(price_surge + expedited_fees + alt_premium, 2),
            gross_profit_usd=round(stressed_gp, 2),
            net_income_usd=round(stressed_ni, 2),
            working_capital_usd=round(stressed_wc, 2),
            cash_balance_usd=round(stressed_cash, 2),
            current_ratio=stressed_cr,
        ),
        delta_revenue_usd=delta_rev,
        delta_revenue_pct=delta_rev_pct,
        delta_net_income_usd=delta_ni,
        delta_net_income_pct=delta_ni_pct,
        delta_working_capital_usd=delta_wc,
        liquidity_impact_assessment=liq_note,
        mitigation_options=[
            f"Qualify a secondary supplier for {matched_item.part_name} ({matched_item.part_id}).",
            f"Raise inventory buffer from {buffer_days:.1f} days toward {gross_disruption:.0f} days.",
        ],
        status="calculated",
        missing_fields=[],
        inputs_used={
            "revenue": base_rev,
            "cogs": base_cogs,
            "net_income": base_ni,
            "current_assets": base_ca,
            "current_liabilities": base_cl,
            "part_id": matched_item.part_id,
            "current_stock_units": matched_item.current_stock_units,
            "daily_consumption_units": matched_item.daily_consumption_units,
            "daily_revenue_impact": matched_item.daily_revenue_impact_usd,
            "disruption_duration_days": params.disruption_duration_days,
        },
        sources=list(sources or []),
        assumptions=[
            "Variable COGS savings modeled at 65% of unrealized revenue share of COGS.",
            "Working capital cash drain modeled at 25% of unrealized revenue plus expedited fees and alt-supplier premiums.",
            "Price surge applies to 15% of baseline COGS.",
            "No arbitrary fixed overhead or cash floor injected beyond uploaded company financials.",
        ],
        currency=currency,
        company_id=company_id,
        is_demo=False,
    )
