from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.api.v1.analytics import _load_default_financials, _load_default_inventory
from backend.app.core.database import get_db
from backend.app.models.investigation import Investigation, ScenarioSnapshot, SimulationRun, User
from backend.app.security.auth import UserRole, require_roles
from backend.app.schemas.analytics import (
    ScenarioComparisonRequest,
    ScenarioParameters,
    ScenarioSimulationResult,
)

router = APIRouter(prefix="/scenarios", tags=["Scenario Intelligence"])

METRIC_LABELS: List[tuple[str, str, str]] = [
    ("net_downtime_days", "Net Downtime", "days"),
    ("delta_revenue_usd", "Revenue Delta", "USD"),
    ("delta_revenue_pct", "Revenue Delta %", "%"),
    ("delta_net_income_usd", "Net Income Delta", "USD"),
    ("delta_net_income_pct", "Net Income Delta %", "%"),
    ("delta_working_capital_usd", "Working Capital Delta", "USD"),
    ("stressed_current_ratio", "Stressed Current Ratio", "x"),
    ("baseline_current_ratio", "Baseline Current Ratio", "x"),
]


class ScenarioSnapshotCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    parameters_json: Dict[str, Any]
    metrics_json: Dict[str, Any]
    narrative_report: Optional[str] = None


def _snapshot_to_dict(snap: ScenarioSnapshot) -> Dict[str, Any]:
    return {
        "id": snap.id,
        "name": snap.name,
        "description": snap.description,
        "parameters_json": snap.parameters_json or {},
        "metrics_json": snap.metrics_json or {},
        "narrative_report": snap.narrative_report,
        "created_by": snap.created_by,
        "created_at": snap.created_at.isoformat() if snap.created_at else "",
    }


def _build_snapshot_comparison_rows(
    metrics_a: Dict[str, Any],
    metrics_b: Dict[str, Any],
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    seen_keys = set()
    for key, label, unit in METRIC_LABELS:
        if key in metrics_a or key in metrics_b:
            seen_keys.add(key)
            va = metrics_a.get(key)
            vb = metrics_b.get(key)
            abs_d: Optional[float] = None
            pct_d: Optional[float] = None
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                abs_d = round(float(vb) - float(va), 4)
                if va != 0:
                    pct_d = round(((float(vb) - float(va)) / abs(float(va))) * 100.0, 2)
            rows.append(
                {
                    "key": key,
                    "label": label,
                    "value_a": va,
                    "value_b": vb,
                    "abs_delta": abs_d,
                    "pct_delta": pct_d,
                    "unit": unit,
                }
            )
    for key in sorted(set(metrics_a.keys()) | set(metrics_b.keys())):
        if key in seen_keys:
            continue
        va = metrics_a.get(key)
        vb = metrics_b.get(key)
        if not isinstance(va, (int, float)) and not isinstance(vb, (int, float)):
            continue
        abs_d = None
        pct_d = None
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            abs_d = round(float(vb) - float(va), 4)
            if va != 0:
                pct_d = round(((float(vb) - float(va)) / abs(float(va))) * 100.0, 2)
        rows.append(
            {
                "key": key,
                "label": key.replace("_", " ").title(),
                "value_a": va,
                "value_b": vb,
                "abs_delta": abs_d,
                "pct_delta": pct_d,
                "unit": "",
            }
        )
    return rows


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


@router.get("/snapshots")
def list_scenario_snapshots(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
) -> List[Dict[str, Any]]:
    """List saved scenario snapshots newest first."""
    rows = db.query(ScenarioSnapshot).order_by(ScenarioSnapshot.created_at.desc()).all()
    return [_snapshot_to_dict(r) for r in rows]


@router.post("/snapshots")
def create_scenario_snapshot(
    payload: ScenarioSnapshotCreate = Body(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> Dict[str, Any]:
    """Save a simulated scenario snapshot for later comparison and report export."""
    snap = ScenarioSnapshot(
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        parameters_json=payload.parameters_json,
        metrics_json=payload.metrics_json,
        narrative_report=payload.narrative_report,
        created_by=user.email,
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return _snapshot_to_dict(snap)


@router.delete("/snapshots/{snapshot_id}")
def delete_scenario_snapshot(
    snapshot_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> Dict[str, Any]:
    """Delete a saved scenario snapshot."""
    snap = db.query(ScenarioSnapshot).filter(ScenarioSnapshot.id == snapshot_id).first()
    if not snap:
        raise HTTPException(status_code=404, detail=f"Scenario snapshot '{snapshot_id}' not found.")
    db.delete(snap)
    db.commit()
    return {"message": f"Deleted snapshot '{snap.name}'.", "id": snapshot_id}


@router.post("/compare")
def compare_scenarios(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Compare either two saved snapshots ({snapshot_a_id, snapshot_b_id}) or queued scenario params ({scenarios: [...]})."""
    if isinstance(payload, dict) and ("snapshot_a_id" in payload or "snapshot_b_id" in payload):
        id_a = payload.get("snapshot_a_id")
        id_b = payload.get("snapshot_b_id")
        if not id_a or not id_b:
            raise HTTPException(status_code=422, detail="Both snapshot_a_id and snapshot_b_id are required.")
        snap_a = db.query(ScenarioSnapshot).filter(ScenarioSnapshot.id == id_a).first()
        snap_b = db.query(ScenarioSnapshot).filter(ScenarioSnapshot.id == id_b).first()
        if not snap_a or not snap_b:
            raise HTTPException(status_code=404, detail="One or both scenario snapshots were not found.")
        return {
            "snapshot_a": _snapshot_to_dict(snap_a),
            "snapshot_b": _snapshot_to_dict(snap_b),
            "rows": _build_snapshot_comparison_rows(snap_a.metrics_json or {}, snap_b.metrics_json or {}),
        }

    # Legacy multi-scenario parameter comparison (ADMIN/ANALYST only on HTTP requests)
    if hasattr(user, "role") and user.role not in (UserRole.ADMIN.value, UserRole.ANALYST.value):
        raise HTTPException(status_code=403, detail="Insufficient permissions for multi-scenario simulation comparison.")
    if isinstance(payload, ScenarioComparisonRequest):
        req = payload
    else:
        try:
            req = ScenarioComparisonRequest.model_validate(payload)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors())

    financial_base = _load_default_financials()
    inventory_items = _load_default_inventory()
    return ScenarioSimulationEngine.compare_scenarios(
        scenarios=req.scenarios,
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
