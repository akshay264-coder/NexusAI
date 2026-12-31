import csv
from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.analytics.financial import FinancialIntelligenceEngine
from backend.app.analytics.operational import OperationalIntelligenceEngine
from backend.app.analytics.propagation import CrossDomainPropagationEngine
from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.analytics.summary import build_executive_summary
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.core.company_data import (
    load_all_company_financial_periods,
    load_company_financial_data,
    load_company_inventory_data,
    load_company_suppliers_data,
)
from backend.app.core.database import get_db
from backend.app.core.workspace import get_active_company
from backend.app.models.investigation import Company
from backend.app.schemas.analytics import (
    CrossDomainPropagationResult,
    FinancialAnalysisReport,
    FinancialStatementInput,
    InventoryRecord,
    OperationalAnalysisReport,
    ScenarioParameters,
    ScenarioSimulationResult,
    SupplierRecord,
    SupplierRiskReport,
)

router = APIRouter(prefix="/analytics", tags=["Deterministic Analytics"])

SYNTHETIC_DIR = Path("datasets/synthetic")


@lru_cache(maxsize=1)
def _load_default_financials() -> FinancialStatementInput:
    csv_path = SYNTHETIC_DIR / "financial_statements.csv"
    if csv_path.exists():
        with open(csv_path, mode="r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
            target_row = rows[-2] if len(rows) >= 2 else rows[0]
            return FinancialStatementInput(
                entity_name=target_row.get("entity", "Apex Global Technologies"),
                period=target_row.get("period", "2024-Q4"),
                days_in_period=90,
                revenue=float(target_row["revenue"]),
                cogs=float(target_row["cogs"]),
                gross_profit=float(target_row["gross_profit"]),
                operating_expenses=float(target_row["operating_expenses"]),
                operating_income=float(target_row["operating_income"]),
                net_income=float(target_row["net_income"]),
                cash_and_equivalents=float(target_row["cash_and_equivalents"]),
                accounts_receivable=float(target_row["accounts_receivable"]),
                inventory=float(target_row["inventory"]),
                current_assets=float(target_row["current_assets"]),
                total_assets=float(target_row["total_assets"]),
                accounts_payable=float(target_row["accounts_payable"]),
                short_term_debt=float(target_row["short_term_debt"]),
                current_liabilities=float(target_row["current_liabilities"]),
                long_term_debt=float(target_row["long_term_debt"]),
                total_debt=float(target_row["total_debt"]),
                operating_cash_flow=float(target_row["operating_cash_flow"]),
            )
    return FinancialStatementInput()


@lru_cache(maxsize=1)
def _load_default_suppliers() -> List[SupplierRecord]:
    csv_path = SYNTHETIC_DIR / "suppliers.csv"
    if csv_path.exists():
        with open(csv_path, mode="r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
            return [
                SupplierRecord(
                    supplier_id=r["supplier_id"],
                    name=r["name"],
                    tier=int(r["tier"]),
                    country=r["country"],
                    category=r["category"],
                    lead_time_days=int(r["lead_time_days"]),
                    single_source=r["single_source"].lower() == "true",
                    financial_rating=r["financial_rating"],
                    reliability_score=float(r["reliability_score"]),
                    annual_spend_usd=float(r["annual_spend_usd"]),
                    criticality=r.get("criticality", "MEDIUM"),
                )
                for r in rows
            ]
    return []


@lru_cache(maxsize=1)
def _load_default_inventory() -> List[InventoryRecord]:
    csv_path = SYNTHETIC_DIR / "inventory_operations.csv"
    if csv_path.exists():
        with open(csv_path, mode="r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
            return [
                InventoryRecord(
                    part_id=r["part_id"],
                    part_name=r["part_name"],
                    supplier_id=r["supplier_id"],
                    safety_stock_units=float(r["safety_stock_units"]),
                    current_stock_units=float(r["current_stock_units"]),
                    daily_consumption_units=float(r["daily_consumption_units"]),
                    reorder_lead_time_days=int(r["reorder_lead_time_days"]),
                    unit_cost_usd=float(r["unit_cost_usd"]),
                    finished_product=r["finished_product"],
                    daily_revenue_impact_usd=float(r["daily_revenue_impact_usd"]),
                )
                for r in rows
            ]
    return []


# ---------------------------------------------------------------------------
# API ROUTE HANDLERS (STRICT COMPANY ISOLATION)
# ---------------------------------------------------------------------------

@router.post("/financial", response_model=FinancialAnalysisReport)
def analyze_financials(
    statement: Optional[FinancialStatementInput] = Body(None),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Compute deterministic financial ratios with strict missing-value handling and source provenance."""
    is_real_obj = isinstance(company, Company)
    is_demo = company.is_demo if is_real_obj else True
    comp_id = company.id if is_real_obj else "demo-apex"
    comp_curr = company.default_currency if is_real_obj else "USD"
    if statement is not None:
        rep = FinancialIntelligenceEngine.analyze(statement, strict_missing=not is_demo, currency=comp_curr)
        rep.company_id = comp_id
        rep.is_demo = is_demo
        return rep

    if is_demo:
        rep = FinancialIntelligenceEngine.analyze(
            _load_default_financials(),
            strict_missing=False,
            source_meta=[{"filename": "financial_statements.csv", "page_or_row": "2024-Q4", "field": "demo_seed"}],
            currency="USD",
        )
        rep.company_id = comp_id
        rep.is_demo = True
        return rep

    fin_input, sources, currency, missing_notes = load_company_financial_data(db, company)
    if fin_input is None:
        rep = FinancialIntelligenceEngine.analyze(
            FinancialStatementInput(entity_name=company.name, period="Not uploaded"),
            strict_missing=True,
            currency=currency,
        )
        rep.company_id = company.id
        rep.is_demo = False
        rep.data_status = "missing_data"
        rep.missing_inputs = missing_notes
        return rep

    rep = FinancialIntelligenceEngine.analyze(
        fin_input,
        strict_missing=True,
        source_meta=sources,
        currency=currency,
    )
    rep.company_id = company.id
    rep.is_demo = False
    if missing_notes:
        rep.missing_inputs = list(dict.fromkeys(rep.missing_inputs + missing_notes))
    return rep


@router.post("/suppliers", response_model=SupplierRiskReport)
def analyze_suppliers(
    suppliers: Optional[List[SupplierRecord]] = Body(None),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Compute HHI, single-source exposure, and geographic concentration strictly within the active company."""
    is_real_obj = isinstance(company, Company)
    is_demo = company.is_demo if is_real_obj else True
    comp_id = company.id if is_real_obj else "demo-apex"
    if suppliers is not None:
        rep = SupplierRiskEngine.analyze(suppliers)
        rep.company_id = comp_id
        rep.is_demo = is_demo
        return rep

    if is_demo:
        rep = SupplierRiskEngine.analyze(_load_default_suppliers())
        rep.company_id = comp_id
        rep.is_demo = True
        rep.currency = "USD"
        rep.sources = [{"filename": "suppliers.csv", "page_or_row": "all", "field": "demo_seed"}]
        return rep

    records, sources, currency, missing_notes = load_company_suppliers_data(db, company)
    rep = SupplierRiskEngine.analyze(records)
    rep.company_id = company.id
    rep.is_demo = False
    rep.currency = currency
    rep.sources = sources
    rep.missing_inputs = missing_notes
    rep.data_status = "missing_data" if not records else ("partial" if missing_notes else "ok")
    if not records and missing_notes:
        rep.risk_summary = f"Cannot calculate supplier risk: {'; '.join(missing_notes)}"
    return rep


@router.post("/operational", response_model=OperationalAnalysisReport)
def analyze_operational(
    inventory: Optional[List[InventoryRecord]] = Body(None),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Analyze days of supply, safety stock deficits, reorder points, and bottlenecks strictly for the active company."""
    is_real_obj = isinstance(company, Company)
    is_demo = company.is_demo if is_real_obj else True
    comp_id = company.id if is_real_obj else "demo-apex"
    if inventory is not None:
        rep = OperationalIntelligenceEngine.analyze(inventory)
        rep.company_id = comp_id
        rep.is_demo = is_demo
        return rep

    if is_demo:
        rep = OperationalIntelligenceEngine.analyze(_load_default_inventory())
        rep.company_id = comp_id
        rep.is_demo = True
        rep.currency = "USD"
        rep.sources = [{"filename": "inventory_operations.csv", "page_or_row": "all", "field": "demo_seed"}]
        return rep

    records, sources, currency, missing_notes = load_company_inventory_data(db, company)
    rep = OperationalIntelligenceEngine.analyze(records)
    rep.company_id = company.id
    rep.is_demo = False
    rep.currency = currency
    rep.sources = sources
    rep.missing_inputs = missing_notes
    rep.data_status = "missing_data" if not records else ("partial" if missing_notes else "ok")
    rep.assumptions = ["30-day stockout probability assumes daily demand follows a normal distribution with CV = 0.20."]
    if not records and missing_notes:
        rep.operational_health_summary = f"Cannot calculate operational risk: {'; '.join(missing_notes)}"
    return rep


@router.post("/simulation", response_model=ScenarioSimulationResult)
def run_simulation(
    params: ScenarioParameters = Body(...),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Execute deterministic scenario simulation strictly using the active company's data."""
    is_real_obj = isinstance(company, Company)
    is_demo = company.is_demo if is_real_obj else True
    comp_id = company.id if is_real_obj else "demo-apex"
    if is_demo:
        res = ScenarioSimulationEngine.simulate(
            params=params,
            financial_baseline=_load_default_financials(),
            inventory_items=_load_default_inventory(),
        )
        res.company_id = comp_id
        res.is_demo = True
        res.currency = "USD"
        return res

    fin_input, fin_sources, currency, fin_missing = load_company_financial_data(db, company)
    inv_items, inv_sources, _, inv_missing = load_company_inventory_data(db, company)
    from backend.app.analytics.simulation import simulate_strict_company_scenario

    return simulate_strict_company_scenario(
        params=params,
        company_id=company.id,
        financial_baseline=fin_input,
        inventory_items=inv_items,
        sources=fin_sources + inv_sources,
        currency=currency or company.default_currency,
        extra_missing=fin_missing + inv_missing,
    )


class PropagationRequest(BaseModel):
    supplier_id: Optional[str] = Field(default=None)
    disruption_days: int = Field(default=45, ge=1, le=365, json_schema_extra={"example": 45})


@router.post("/propagation", response_model=CrossDomainPropagationResult)
def trace_cross_domain_risk(
    payload: PropagationRequest = Body(...),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Trace a localized disruption through the active company's knowledge graph."""
    from backend.app.graph.builder import get_company_graph_engine

    is_real_obj = isinstance(company, Company)
    is_demo = company.is_demo if is_real_obj else True
    if is_demo:
        sid = payload.supplier_id or "SUP-001"
        engine = CrossDomainPropagationEngine(graph_engine=get_company_graph_engine(db, company))
        return engine.trace_disruption(supplier_id=sid, disruption_days=payload.disruption_days)

    sid = payload.supplier_id
    if not sid:
        supps, _, _, _ = load_company_suppliers_data(db, company)
        if not supps:
            return CrossDomainPropagationResult(
                origin_supplier_id="",
                origin_supplier_name="Not available",
                found=False,
                trigger_event=f"Facility disruption of {payload.disruption_days} days",
                propagation_chain=[],
                total_financial_exposure_usd=0.0,
                impacted_products=[],
                impacted_components=[],
                root_cause_summary="Cannot trace propagation: no suppliers uploaded for this company workspace.",
                missing_inputs=["suppliers dataset"],
            )
        sid = supps[0].supplier_id

    engine = CrossDomainPropagationEngine(graph_engine=get_company_graph_engine(db, company))
    return engine.trace_disruption(supplier_id=sid, disruption_days=payload.disruption_days)


@lru_cache(maxsize=1)
def _load_all_default_financial_periods() -> List[dict]:
    csv_path = SYNTHETIC_DIR / "financial_statements.csv"
    if not csv_path.exists():
        return []
    out: List[dict] = []
    with open(csv_path, mode="r", encoding="utf-8") as f:
        for idx, r in enumerate(csv.DictReader(f), start=1):
            out.append(
                {
                    "entity_name": r.get("entity", "Apex Global Technologies"),
                    "period": r["period"],
                    "days_in_period": 90,
                    "currency": "USD",
                    "source_filename": "financial_statements.csv",
                    "source_row": f"row:{idx}",
                    "revenue": float(r["revenue"]),
                    "cogs": float(r["cogs"]),
                    "gross_profit": float(r["gross_profit"]),
                    "operating_expenses": float(r["operating_expenses"]),
                    "operating_income": float(r["operating_income"]),
                    "net_income": float(r["net_income"]),
                    "cash_and_equivalents": float(r["cash_and_equivalents"]),
                    "accounts_receivable": float(r["accounts_receivable"]),
                    "inventory": float(r["inventory"]),
                    "current_assets": float(r["current_assets"]),
                    "total_assets": float(r["total_assets"]),
                    "accounts_payable": float(r["accounts_payable"]),
                    "short_term_debt": float(r["short_term_debt"]),
                    "current_liabilities": float(r["current_liabilities"]),
                    "long_term_debt": float(r["long_term_debt"]),
                    "total_debt": float(r["total_debt"]),
                    "operating_cash_flow": float(r["operating_cash_flow"]),
                }
            )
    return out


@router.get("/summary")
def get_executive_summary(
    period: Optional[str] = Query(default=None),
    supplier_id: Optional[str] = Query(default=None),
    disruption_days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Plain-English executive summary separating Actual Results from Estimated Supplier Loss."""
    is_real_obj = isinstance(company, Company)
    is_demo = company.is_demo if is_real_obj else True
    comp_id = company.id if is_real_obj else "demo-apex"
    comp_name = company.name if is_real_obj else "Apex Global Technologies"
    comp_curr = company.default_currency if is_real_obj else "USD"

    if is_demo:
        return build_executive_summary(
            company_id=comp_id,
            company_name="Apex Global Technologies" if comp_id == "demo-apex" else comp_name,
            is_demo=True,
            default_currency="USD",
            financial_periods=_load_all_default_financial_periods(),
            suppliers=_load_default_suppliers(),
            inventory=_load_default_inventory(),
            selected_period=period,
            selected_supplier_id=supplier_id,
            disruption_days=disruption_days,
        )

    fin_periods = load_all_company_financial_periods(db, company)
    supps, supp_sources, _, _ = load_company_suppliers_data(db, company)
    inv, inv_sources, _, _ = load_company_inventory_data(db, company)
    return build_executive_summary(
        company_id=company.id,
        company_name=company.name,
        is_demo=False,
        default_currency=comp_curr,
        financial_periods=fin_periods,
        suppliers=supps,
        inventory=inv,
        selected_period=period,
        selected_supplier_id=supplier_id,
        disruption_days=disruption_days,
        supplier_sources=supp_sources,
        inventory_sources=inv_sources,
    )


@router.get("/datasets/default")
def get_default_datasets(
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Retrieve datasets strictly for the active company workspace (Apex CSVs ONLY when is_demo=True)."""
    is_real_obj = isinstance(company, Company)
    is_demo = company.is_demo if is_real_obj else True
    comp_id = company.id if is_real_obj else "demo-apex"
    if is_demo:
        return {
            "company_id": comp_id,
            "is_demo": True,
            "financial_sample": _load_default_financials().model_dump(),
            "suppliers": [s.model_dump() for s in _load_default_suppliers()],
            "inventory": [i.model_dump() for i in _load_default_inventory()],
        }

    fin_input, _, currency, _ = load_company_financial_data(db, company)
    supps, _, _, _ = load_company_suppliers_data(db, company)
    inv, _, _, _ = load_company_inventory_data(db, company)
    return {
        "company_id": company.id,
        "is_demo": False,
        "currency": currency,
        "financial_sample": fin_input.model_dump() if fin_input else None,
        "suppliers": [s.model_dump() for s in supps],
        "inventory": [i.model_dump() for i in inv],
    }
