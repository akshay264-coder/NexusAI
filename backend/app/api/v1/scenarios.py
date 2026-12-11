from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.api.v1.analytics import _load_default_financials, _load_default_inventory
from backend.app.core.database import get_db
from backend.app.models.investigation import Investigation, SimulationRun, User
from backend.app.security.auth import UserRole, require_roles
from backend.app.schemas.analytics import (
    ScenarioComparisonRequest,
    ScenarioComparisonResult,
    ScenarioParameters,
    ScenarioSimulationResult,
)

router = APIRouter(prefix="/scenarios", tags=["Scenario Intelligence"])


@router.post("/run", response_model=ScenarioSimulationResult)
def run_scenario(
    params: ScenarioParameters = Body(...),
    investigation_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Execute a deterministic scenario simulation and optionally persist it to an investigation."""
    financial_base = _load_default_financials()
    inventory_items = _load_default_inventory()
    result = ScenarioSimulationEngine.simulate(
        params=params,
        financial_baseline=financial_base,
        inventory_items=inventory_items,
    )

    if investigation_id:
        inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
        if not inv:
            raise HTTPException(status_code=404, detail=f"Investigation '{investigation_id}' not found.")
        sim_record = SimulationRun(
            investigation_id=investigation_id,
            scenario_type=params.scenario_type,
            parameters=params.model_dump(),
            baseline_metrics=result.baseline.model_dump(),
            shocked_metrics=result.stressed.model_dump(),
            delta_metrics={
                "delta_revenue_usd": result.delta_revenue_usd,
                "delta_revenue_pct": result.delta_revenue_pct,
                "delta_net_income_usd": result.delta_net_income_usd,
                "delta_net_income_pct": result.delta_net_income_pct,
                "delta_working_capital_usd": result.delta_working_capital_usd,
            },
        )
        db.add(sim_record)
        db.commit()

    return result


@router.post("/compare", response_model=ScenarioComparisonResult)
def compare_scenarios(
    payload: ScenarioComparisonRequest = Body(...),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Execute and compare multiple disruption or mitigation scenarios side-by-side."""
    financial_base = _load_default_financials()
    inventory_items = _load_default_inventory()
    return ScenarioSimulationEngine.compare_scenarios(
        scenarios=payload.scenarios,
        financial_baseline=financial_base,
        inventory_items=inventory_items,
    )


@router.get("/history/{investigation_id}")
def get_scenario_history(
    investigation_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
) -> List[Dict[str, Any]]:
    """Retrieve persisted scenario simulation runs for a given investigation."""
    runs = (
        db.query(SimulationRun)
        .filter(SimulationRun.investigation_id == investigation_id)
        .order_by(SimulationRun.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "investigation_id": r.investigation_id,
            "scenario_type": r.scenario_type,
            "parameters": r.parameters,
            "baseline_metrics": r.baseline_metrics,
            "shocked_metrics": r.shocked_metrics,
            "delta_metrics": r.delta_metrics,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]
