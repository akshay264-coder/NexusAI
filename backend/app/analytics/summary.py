"""Plain-English executive summary engine separating Actual Results from Estimated Supplier Loss.

Strict honesty rules:
1. Never treat a missing value as zero or invent defaults.
2. Never claim a drop in profit was caused by a supplier unless explicit historical causal evidence exists.
3. Every money figure carries its formula, source file, row/period, currency, and assumptions.
"""

from typing import Any, Dict, List, Optional, Tuple

from backend.app.analytics.simulation import (
    ScenarioSimulationEngine,
    simulate_strict_company_scenario,
)
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.schemas.analytics import (
    FinancialStatementInput,
    InventoryRecord,
    ScenarioParameters,
    SupplierRecord,
)


def _fmt_money_plain(val: Optional[float], currency: str) -> str:
    if val is None:
        return "Cannot calculate"
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 1_000_000_000:
        return f"{sign}{currency} {av / 1_000_000_000:.2f}B"
    if av >= 1_000_000:
        return f"{sign}{currency} {av / 1_000_000:.2f}M"
    if av >= 1_000:
        return f"{sign}{currency} {av / 1_000:.1f}K"
    return f"{sign}{currency} {av:,.0f}"


def _derive_debt(period_row: Optional[Dict[str, Any]]) -> Tuple[Optional[float], str, List[str]]:
    """Return (debt_value, formula, missing_fields) without silently turning missing parts into 0."""
    if not period_row:
        return None, "total_debt (or short_term_debt + long_term_debt)", ["financials dataset"]
    if period_row.get("total_debt") is not None:
        return float(period_row["total_debt"]), "total_debt (reported directly)", []
    st = period_row.get("short_term_debt")
    lt = period_row.get("long_term_debt")
    if st is not None and lt is not None:
        return float(st) + float(lt), "short_term_debt + long_term_debt", []
    missing = ["total_debt"]
    if st is None:
        missing.append("short_term_debt")
    if lt is None:
        missing.append("long_term_debt")
    return None, "total_debt (or short_term_debt + long_term_debt)", missing


def _derive_current_ratio(period_row: Optional[Dict[str, Any]]) -> Tuple[Optional[float], List[str]]:
    if not period_row:
        return None, ["current_assets", "current_liabilities"]
    ca = period_row.get("current_assets")
    cl = period_row.get("current_liabilities")
    missing = []
    if ca is None:
        missing.append("current_assets")
    if cl is None:
        missing.append("current_liabilities")
    if missing:
        return None, missing
    if float(cl) == 0:
        return None, ["current_liabilities (cannot be 0)"]
    return round(float(ca) / float(cl), 2), []


def _metric_entry(
    key: str,
    label: str,
    value: Optional[float],
    prev_value: Optional[float],
    formula: str,
    period_row: Optional[Dict[str, Any]],
    prev_row: Optional[Dict[str, Any]],
    currency: str,
    missing_fields: List[str],
    unit: str = "money",
    assumptions: Optional[List[str]] = None,
    plain_explanation: str = "",
) -> Dict[str, Any]:
    if value is None:
        return {
            "key": key,
            "label": label,
            "value": None,
            "previous_value": prev_value,
            "abs_delta": None,
            "pct_delta": None,
            "status": "cannot_calculate",
            "unit": unit,
            "currency": currency,
            "period": period_row["period"] if period_row else None,
            "previous_period": prev_row["period"] if prev_row else None,
            "formula": formula,
            "source_file": period_row.get("source_filename") if period_row else None,
            "source_row": period_row.get("source_row") if period_row else None,
            "assumptions": assumptions or [],
            "missing_fields": missing_fields,
            "plain_explanation": plain_explanation,
        }

    abs_delta: Optional[float] = None
    pct_delta: Optional[float] = None
    if prev_value is not None:
        abs_delta = round(value - prev_value, 2)
        if prev_value != 0:
            pct_delta = round(((value - prev_value) / abs(prev_value)) * 100.0, 1)

    return {
        "key": key,
        "label": label,
        "value": round(value, 2),
        "previous_value": round(prev_value, 2) if prev_value is not None else None,
        "abs_delta": abs_delta,
        "pct_delta": pct_delta,
        "status": "calculated",
        "unit": unit,
        "currency": currency,
        "period": period_row["period"] if period_row else None,
        "previous_period": prev_row["period"] if prev_row else None,
        "formula": formula,
        "source_file": period_row.get("source_filename") if period_row else None,
        "source_row": period_row.get("source_row") if period_row else None,
        "assumptions": assumptions or [
            "Taken directly from reported financial records; no currency conversion or seasonal adjustment applied."
        ],
        "missing_fields": [],
        "plain_explanation": plain_explanation,
    }


def _dict_to_fin_input(row: Dict[str, Any]) -> FinancialStatementInput:
    return FinancialStatementInput(
        entity_name=row.get("entity_name") or "Company",
        period=row["period"],
        days_in_period=row.get("days_in_period") or 90,
        revenue=row.get("revenue"),
        cogs=row.get("cogs"),
        gross_profit=row.get("gross_profit"),
        operating_expenses=row.get("operating_expenses"),
        operating_income=row.get("operating_income"),
        net_income=row.get("net_income"),
        cash_and_equivalents=row.get("cash_and_equivalents"),
        marketable_securities=row.get("marketable_securities"),
        accounts_receivable=row.get("accounts_receivable"),
        inventory=row.get("inventory"),
        current_assets=row.get("current_assets"),
        total_assets=row.get("total_assets"),
        accounts_payable=row.get("accounts_payable"),
        short_term_debt=row.get("short_term_debt"),
        current_liabilities=row.get("current_liabilities"),
        long_term_debt=row.get("long_term_debt"),
        total_debt=row.get("total_debt"),
        total_liabilities=row.get("total_liabilities"),
        total_equity=row.get("total_equity"),
        retained_earnings=row.get("retained_earnings"),
        operating_cash_flow=row.get("operating_cash_flow"),
        market_value_equity=row.get("market_value_equity"),
    )


def _rank_suppliers(suppliers: List[SupplierRecord]) -> List[Dict[str, Any]]:
    if not suppliers:
        return []
    rep = SupplierRiskEngine.analyze(suppliers)
    return [
        {
            "supplier_id": r.supplier_id,
            "name": r.name,
            "country": r.country,
            "criticality_score": r.criticality_score,
            "criticality_tier": r.criticality_tier,
            "single_source": r.single_source,
            "lead_time_days": r.lead_time_days,
            "spend_share_pct": r.spend_share_pct,
        }
        for r in rep.supplier_rankings
    ]


def build_executive_summary(
    company_id: str,
    company_name: str,
    is_demo: bool,
    default_currency: str,
    financial_periods: List[Dict[str, Any]],
    suppliers: List[SupplierRecord],
    inventory: List[InventoryRecord],
    selected_period: Optional[str] = None,
    selected_supplier_id: Optional[str] = None,
    disruption_days: int = 30,
    supplier_sources: Optional[List[Dict[str, str]]] = None,
    inventory_sources: Optional[List[Dict[str, str]]] = None,
    historical_causal_evidence: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a plain-English, source-grounded executive Summary strictly separating Actual vs. Estimated numbers."""
    disruption_days = max(1, min(365, int(disruption_days)))
    available_periods = [p["period"] for p in financial_periods]

    # Pick selected period (latest if not specified) and its immediate predecessor
    curr_row: Optional[Dict[str, Any]] = None
    prev_row: Optional[Dict[str, Any]] = None
    if financial_periods:
        if selected_period:
            idx = next((i for i, p in enumerate(financial_periods) if p["period"] == selected_period), len(financial_periods) - 1)
        else:
            idx = len(financial_periods) - 1
        curr_row = financial_periods[idx]
        prev_row = financial_periods[idx - 1] if idx > 0 else None

    currency = (curr_row.get("currency") if curr_row else None) or default_currency or "USD"
    missing_data: List[str] = []

    if not curr_row:
        missing_data.append("Financial statements (upload a financials CSV or XLSX with at least one reporting period).")
    elif not prev_row:
        missing_data.append(
            f"Previous reporting period before {curr_row['period']} (upload an earlier period to see period-over-period changes)."
        )

    # ---------------------------------------------------------------
    # SECTION A: ACTUAL RESULTS (never mixed with estimates)
    # ---------------------------------------------------------------
    rev_val = float(curr_row["revenue"]) if curr_row and curr_row.get("revenue") is not None else None
    rev_prev = float(prev_row["revenue"]) if prev_row and prev_row.get("revenue") is not None else None

    ni_val = float(curr_row["net_income"]) if curr_row and curr_row.get("net_income") is not None else None
    ni_prev = float(prev_row["net_income"]) if prev_row and prev_row.get("net_income") is not None else None

    cash_val = float(curr_row["cash_and_equivalents"]) if curr_row and curr_row.get("cash_and_equivalents") is not None else None
    cash_prev = float(prev_row["cash_and_equivalents"]) if prev_row and prev_row.get("cash_and_equivalents") is not None else None

    debt_val, debt_formula, debt_missing = _derive_debt(curr_row)
    debt_prev, _, _ = _derive_debt(prev_row)

    cr_val, cr_missing = _derive_current_ratio(curr_row)
    cr_prev, _ = _derive_current_ratio(prev_row)

    actual_metrics = {
        "revenue": _metric_entry(
            key="revenue",
            label="Revenue (sales)",
            value=rev_val,
            prev_value=rev_prev,
            formula="revenue (reported directly)",
            period_row=curr_row,
            prev_row=prev_row,
            currency=currency,
            missing_fields=["revenue"] if rev_val is None else [],
            plain_explanation="Total money earned from selling products or services during the period.",
        ),
        "profit_or_loss": _metric_entry(
            key="profit_or_loss",
            label="Profit or loss",
            value=ni_val,
            prev_value=ni_prev,
            formula="net_income (reported directly)",
            period_row=curr_row,
            prev_row=prev_row,
            currency=currency,
            missing_fields=["net_income"] if ni_val is None else [],
            plain_explanation="Money left over after paying all costs, expenses, and taxes. Negative means a loss.",
        ),
        "cash": _metric_entry(
            key="cash",
            label="Cash on hand",
            value=cash_val,
            prev_value=cash_prev,
            formula="cash_and_equivalents (reported directly)",
            period_row=curr_row,
            prev_row=prev_row,
            currency=currency,
            missing_fields=["cash_and_equivalents"] if cash_val is None else [],
            plain_explanation="Cash available right now to pay bills, staff, and suppliers.",
        ),
        "debt": _metric_entry(
            key="debt",
            label="Total debt",
            value=debt_val,
            prev_value=debt_prev,
            formula=debt_formula,
            period_row=curr_row,
            prev_row=prev_row,
            currency=currency,
            missing_fields=debt_missing,
            plain_explanation="Total short-term and long-term borrowed money owed by the company.",
        ),
        "current_ratio": _metric_entry(
            key="current_ratio",
            label="Current ratio",
            value=cr_val,
            prev_value=cr_prev,
            formula="current_assets / current_liabilities",
            period_row=curr_row,
            prev_row=prev_row,
            currency=currency,
            missing_fields=cr_missing,
            unit="ratio",
            assumptions=["Above 1.5x is generally comfortable; below 1.0x means short-term bills exceed short-term assets."],
            plain_explanation="How many times short-term assets (cash, inventory, money owed to you) can cover bills due within a year.",
        ),
    }

    for mk in ("revenue", "profit_or_loss", "cash", "debt"):
        entry = actual_metrics[mk]
        if entry["status"] == "cannot_calculate" and curr_row:
            missing_data.append(
                f"{entry['label']} ({curr_row['period']}): missing {', '.join(entry['missing_fields'])}."
            )

    # ---------------------------------------------------------------
    # SECTION B: ESTIMATED LOSS (Hypothetical what-if — always labeled)
    # ---------------------------------------------------------------
    ranked_suppliers = _rank_suppliers(suppliers)
    chosen_supplier: Optional[Dict[str, Any]] = None
    if ranked_suppliers:
        if selected_supplier_id:
            chosen_supplier = next(
                (s for s in ranked_suppliers if s["supplier_id"] == selected_supplier_id),
                None,
            )
        if chosen_supplier is None:
            chosen_supplier = ranked_suppliers[0]

    estimated_loss: Dict[str, Any]
    risk_path: List[Dict[str, Any]] = []
    matched_part: Optional[InventoryRecord] = None

    if not suppliers:
        missing_data.append("Suppliers dataset (upload a suppliers CSV or XLSX to estimate outage risk).")
    if not inventory:
        missing_data.append("Inventory / supply links dataset (upload inventory and link files to estimate outage risk).")

    if chosen_supplier and inventory:
        matched_part = next(
            (i for i in inventory if i.supplier_id == chosen_supplier["supplier_id"]),
            None,
        )

    if chosen_supplier:
        params = ScenarioParameters(
            scenario_name=f"{chosen_supplier['name']} {disruption_days}-day halt (estimate)",
            scenario_type="SUPPLIER_FAILURE",
            affected_supplier_id=chosen_supplier["supplier_id"],
            disruption_duration_days=disruption_days,
        )
        fin_obj = _dict_to_fin_input(curr_row) if curr_row else None

        if is_demo:
            sim = ScenarioSimulationEngine.simulate(params, fin_obj, inventory)
            sim_status = "calculated"
            sim_missing: List[str] = []
            sim_assumptions = [
                "Estimate assumes zero deliveries from the chosen supplier for the entire outage window.",
                "Stock buffer is consumed at the current daily usage rate before sales stop.",
                "Demo mode uses bundled synthetic records (Apex Global Technologies).",
            ]
            sim_sources = [
                {"filename": "inventory_operations.csv", "page_or_row": matched_part.part_id if matched_part else "catalog"},
                {"filename": curr_row["source_filename"] if curr_row else "financial_statements.csv", "page_or_row": curr_row["period"] if curr_row else "2024-Q4"},
            ]
        else:
            sim = simulate_strict_company_scenario(
                params=params,
                company_id=company_id,
                financial_baseline=fin_obj,
                inventory_items=inventory,
                sources=(supplier_sources or [])[:2] + (inventory_sources or [])[:2],
                currency=currency,
            )
            sim_status = sim.status
            sim_missing = list(sim.missing_fields)
            sim_assumptions = [
                "Hypothetical estimate only — NOT an actual recorded loss.",
                "Assumes zero deliveries from the chosen supplier during the outage window.",
            ] + list(sim.assumptions)
            sim_sources = list(sim.sources)

        if sim_status == "calculated":
            rev_at_risk = round(float(sim.stressed.revenue_loss_usd), 2)
            buffer_d = round(float(sim.available_buffer_days), 1)
            downtime_d = round(float(sim.net_downtime_days), 1)
            estimated_loss = {
                "is_estimate": True,
                "label": "Estimated loss (if supplier stops)",
                "status": "calculated",
                "supplier_id": chosen_supplier["supplier_id"],
                "supplier_name": chosen_supplier["name"],
                "disruption_days": disruption_days,
                "part_id": sim.bottleneck_part_id,
                "part_name": sim.bottleneck_part_name,
                "product_name": matched_part.finished_product if matched_part else None,
                "buffer_days": buffer_d,
                "net_downtime_days": downtime_d,
                "estimated_revenue_at_risk": rev_at_risk,
                "currency": currency,
                "period": curr_row["period"] if curr_row else None,
                "formula": "max(0, outage_days - (current_stock / daily_usage)) * daily_revenue_impact",
                "source_file": (sim_sources[0]["filename"] if sim_sources else None),
                "source_row": (sim_sources[0]["page_or_row"] if sim_sources else None),
                "sources": sim_sources,
                "assumptions": sim_assumptions,
                "missing_fields": [],
            }

            # Build simple linear risk path for non-technical managers
            risk_path = [
                {
                    "step": 1,
                    "label": "Supplier stops",
                    "entity": chosen_supplier["name"],
                    "detail": f"{disruption_days}-day hypothetical halt ({chosen_supplier['country']})",
                    "tone": "critical",
                },
                {
                    "step": 2,
                    "label": "Part affected",
                    "entity": sim.bottleneck_part_name,
                    "detail": f"ID: {sim.bottleneck_part_id}",
                    "tone": "warning",
                },
                {
                    "step": 3,
                    "label": "Stock runs out",
                    "entity": f"{buffer_d:g} days of stock",
                    "detail": f"Leaves {downtime_d:g} day(s) without supply",
                    "tone": "warning" if downtime_d > 0 else "positive",
                },
                {
                    "step": 4,
                    "label": "Product paused",
                    "entity": matched_part.finished_product if matched_part else "Linked finished product",
                    "detail": f"{downtime_d:g} day(s) production gap",
                    "tone": "critical" if downtime_d > 0 else "positive",
                },
                {
                    "step": 5,
                    "label": "Estimated sales at risk",
                    "entity": _fmt_money_plain(rev_at_risk, currency),
                    "detail": "Estimate — not actual recorded loss",
                    "tone": "critical" if rev_at_risk > 0 else "positive",
                },
            ]
        else:
            estimated_loss = {
                "is_estimate": True,
                "label": "Estimated loss (if supplier stops)",
                "status": "cannot_calculate",
                "supplier_id": chosen_supplier["supplier_id"],
                "supplier_name": chosen_supplier["name"],
                "disruption_days": disruption_days,
                "part_id": matched_part.part_id if matched_part else None,
                "part_name": matched_part.part_name if matched_part else None,
                "product_name": matched_part.finished_product if matched_part else None,
                "buffer_days": None,
                "net_downtime_days": None,
                "estimated_revenue_at_risk": None,
                "currency": currency,
                "period": curr_row["period"] if curr_row else None,
                "formula": "max(0, outage_days - (current_stock / daily_usage)) * daily_revenue_impact",
                "source_file": None,
                "source_row": None,
                "sources": sim_sources,
                "assumptions": ["Cannot calculate without uploaded financial baseline and matching supplier-part link."],
                "missing_fields": sim_missing,
            }
            missing_data.append(
                f"Estimated loss for {chosen_supplier['name']}: missing {', '.join(sim_missing)}."
            )
    else:
        estimated_loss = {
            "is_estimate": True,
            "label": "Estimated loss (if supplier stops)",
            "status": "cannot_calculate",
            "supplier_id": None,
            "supplier_name": None,
            "disruption_days": disruption_days,
            "part_id": None,
            "part_name": None,
            "product_name": None,
            "buffer_days": None,
            "net_downtime_days": None,
            "estimated_revenue_at_risk": None,
            "currency": currency,
            "period": curr_row["period"] if curr_row else None,
            "formula": "max(0, outage_days - (current_stock / daily_usage)) * daily_revenue_impact",
            "source_file": None,
            "source_row": None,
            "sources": [],
            "assumptions": [],
            "missing_fields": ["suppliers dataset", "inventory/link dataset"],
        }

    # ---------------------------------------------------------------
    # SECTION C: STRICT CAUSAL HONESTY + 4 PLAIN-ENGLISH ANSWERS
    # ---------------------------------------------------------------
    profit_delta = actual_metrics["profit_or_loss"]["abs_delta"]
    profit_pct = actual_metrics["profit_or_loss"]["pct_delta"]
    rev_delta = actual_metrics["revenue"]["abs_delta"]
    rev_pct = actual_metrics["revenue"]["pct_delta"]
    cause_verified = bool(historical_causal_evidence)

    # What happened?
    if not curr_row:
        what_happened = "No financial records have been uploaded for this workspace yet. Upload a financials CSV or XLSX to see actual results."
    elif prev_row and profit_delta is not None and rev_delta is not None:
        p_dir = "fell" if profit_delta < 0 else ("rose" if profit_delta > 0 else "stayed flat")
        r_dir = "fell" if rev_delta < 0 else ("rose" if rev_delta > 0 else "stayed flat")
        what_happened = (
            f"In {curr_row['period']} vs. {prev_row['period']}, sales {r_dir} by "
            f"{_fmt_money_plain(abs(rev_delta), currency)} ({rev_pct:+.1f}%) and profit {p_dir} by "
            f"{_fmt_money_plain(abs(profit_delta), currency)} ({profit_pct:+.1f}%)."
        )
    elif rev_val is not None or ni_val is not None:
        what_happened = (
            f"Recorded {curr_row['period']} results: sales {_fmt_money_plain(rev_val, currency)}, "
            f"profit/loss {_fmt_money_plain(ni_val, currency)}. Upload an earlier period to compare trends."
        )
    else:
        what_happened = f"Financial record exists for {curr_row['period']}, but revenue and profit values are missing."

    # How much money is affected?
    parts_money: List[str] = []
    if profit_delta is not None:
        parts_money.append(
            f"Actual profit change ({curr_row['period']} vs. {prev_row['period']}): {_fmt_money_plain(profit_delta, currency)}."
        )
    elif ni_val is not None:
        parts_money.append(f"Actual profit/loss ({curr_row['period']}): {_fmt_money_plain(ni_val, currency)}.")
    else:
        parts_money.append("Actual profit/loss: Cannot calculate (missing net_income).")

    if estimated_loss["status"] == "calculated":
        parts_money.append(
            f"Separate what-if estimate if {estimated_loss['supplier_name']} stops for {disruption_days} days: "
            f"{_fmt_money_plain(estimated_loss['estimated_revenue_at_risk'], currency)} in sales at risk."
        )
    else:
        parts_money.append("Estimated supplier loss: Cannot calculate yet (upload supplier, inventory, and link files).")
    how_much_money = " ".join(parts_money)

    # Why? (Strict causal honesty!)
    why_parts: List[str] = []
    if curr_row and prev_row:
        cogs_c, cogs_p = curr_row.get("cogs"), prev_row.get("cogs")
        opex_c, opex_p = curr_row.get("operating_expenses"), prev_row.get("operating_expenses")
        if cogs_c is not None and cogs_p is not None and cogs_c > cogs_p:
            why_parts.append(f"Cost of goods sold rose by {_fmt_money_plain(cogs_c - cogs_p, currency)}.")
        if opex_c is not None and opex_p is not None and opex_c > opex_p:
            why_parts.append(f"Operating expenses rose by {_fmt_money_plain(opex_c - opex_p, currency)}.")
    if cause_verified and historical_causal_evidence:
        why_parts.append(f"Verified cause from uploaded records: {historical_causal_evidence}")
    else:
        if profit_delta is not None and profit_delta < 0:
            why_parts.append(
                "We cannot prove from the uploaded files that a supplier caused this drop in profit. "
                "Any supplier loss shown below is a separate future estimate, not the cause of this period's drop."
            )
        else:
            why_parts.append(
                "No historical supplier outage is proven in the uploaded records. "
                "The supplier figure below is strictly a hypothetical what-if estimate."
            )
    why_text = " ".join(why_parts)

    # What should we do?
    actions: List[str] = []
    if estimated_loss["status"] == "calculated" and (estimated_loss["net_downtime_days"] or 0) > 0:
        actions.append(
            f"Build safety stock for {estimated_loss['part_name']} ({estimated_loss['part_id']}) above {estimated_loss['buffer_days']:g} days to cover a {disruption_days}-day halt."
        )
    if chosen_supplier and chosen_supplier.get("single_source"):
        actions.append(
            f"Qualify a backup supplier for {chosen_supplier['name']} because it is currently single-source."
        )
    if missing_data:
        actions.append("Upload the missing files listed below so all figures can be calculated without gaps.")
    if not actions:
        actions.append("Review quarterly trends and test longer outage scenarios before finalizing inventory buffers.")

    # Trend series (missing points stay None — never converted to 0)
    trend = [
        {
            "period": p["period"],
            "revenue": p.get("revenue"),
            "profit_or_loss": p.get("net_income"),
            "cash": p.get("cash_and_equivalents"),
            "debt": _derive_debt(p)[0],
            "currency": p.get("currency") or currency,
        }
        for p in financial_periods
    ]

    return {
        "company_id": company_id,
        "company_name": company_name,
        "is_demo": is_demo,
        "currency": currency,
        "selected_period": curr_row["period"] if curr_row else None,
        "previous_period": prev_row["period"] if prev_row else None,
        "available_periods": available_periods,
        "available_suppliers": ranked_suppliers,
        "cause_verified": cause_verified,
        "causal_note": (
            historical_causal_evidence
            if cause_verified
            else "Historical profit changes are NOT attributed to a supplier outage unless proven by uploaded records."
        ),
        "answers": {
            "what_happened": what_happened,
            "how_much_money": how_much_money,
            "why": why_text,
            "what_should_we_do": actions[:3],
        },
        "actual_results": actual_metrics,
        "estimated_loss": estimated_loss,
        "trend": trend,
        "risk_path": risk_path,
        "missing_data": list(dict.fromkeys(missing_data)),
    }
