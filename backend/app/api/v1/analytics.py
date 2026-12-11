import csv
import json
from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, Field

from backend.app.models.investigation import User
from backend.app.security.auth import UserRole, require_roles

from backend.app.schemas.analytics import (
    FinancialStatementInput,
    FinancialAnalysisReport,
    SupplierRecord,
    SupplierRiskReport,
    InventoryRecord,
    OperationalAnalysisReport,
    ScenarioParameters,
    ScenarioSimulationResult,
    CrossDomainPropagationResult,
)
from backend.app.analytics.financial import FinancialIntelligenceEngine
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.analytics.operational import OperationalIntelligenceEngine
from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.analytics.propagation import CrossDomainPropagationEngine

router = APIRouter(prefix="/analytics", tags=["Deterministic Analytics"])

SYNTHETIC_DIR = Path("datasets/synthetic")


@lru_cache(maxsize=1)
def _load_default_financials() -> FinancialStatementInput:
    csv_path = SYNTHETIC_DIR / "financial_statements.csv"
    if csv_path.exists():
        with open(csv_path, mode="r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
            # Pick latest or Q4 row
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
# API ROUTE HANDLERS
# ---------------------------------------------------------------------------

@router.post("/financial", response_model=FinancialAnalysisReport)
def analyze_financials(
    statement: Optional[FinancialStatementInput] = Body(None),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Compute deterministic financial ratios, DuPont analysis, and Altman Z-Score."""
    input_data = statement or _load_default_financials()
    return FinancialIntelligenceEngine.analyze(input_data)


@router.post("/suppliers", response_model=SupplierRiskReport)
def analyze_suppliers(
    suppliers: Optional[List[SupplierRecord]] = Body(None),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Compute Herfindahl-Hirschman Index (HHI), single-source exposure, and geographic concentration."""
    records = suppliers or _load_default_suppliers()
    return SupplierRiskEngine.analyze(records)


@router.post("/operational", response_model=OperationalAnalysisReport)
def analyze_operational(
    inventory: Optional[List[InventoryRecord]] = Body(None),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Analyze days of supply, safety stock deficits, reorder points, and assembly bottlenecks."""
    records = inventory or _load_default_inventory()
    return OperationalIntelligenceEngine.analyze(records)


@router.post("/simulation", response_model=ScenarioSimulationResult)
def run_simulation(
    params: ScenarioParameters = Body(...),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Execute deterministic scenario simulation with baseline vs stressed comparative financial impact."""
    financial_base = _load_default_financials()
    inventory_items = _load_default_inventory()
    return ScenarioSimulationEngine.simulate(
        params=params,
        financial_baseline=financial_base,
        inventory_items=inventory_items,
    )


class PropagationRequest(BaseModel):
    supplier_id: str = Field(default="SUP-001", json_schema_extra={"example": "SUP-001"})
    disruption_days: int = Field(default=45, ge=1, le=365, json_schema_extra={"example": 45})


@router.post("/propagation", response_model=CrossDomainPropagationResult)
def trace_cross_domain_risk(
    payload: PropagationRequest = Body(...),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Trace a localized disruption through the knowledge graph from supplier shock to corporate liquidity covenants."""
    engine = CrossDomainPropagationEngine()
    return engine.trace_disruption(
        supplier_id=payload.supplier_id,
        disruption_days=payload.disruption_days,
    )


@router.get("/datasets/default")
def get_default_datasets(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve in-memory loaded synthetic datasets for Apex Global Technologies."""
    return {
        "financial_sample": _load_default_financials().model_dump(),
        "suppliers": [s.model_dump() for s in _load_default_suppliers()],
        "inventory": [i.model_dump() for i in _load_default_inventory()],
    }
