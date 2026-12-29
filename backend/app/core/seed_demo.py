import logging
from typing import Dict, Any

from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.api.v1.analytics import _load_default_financials, _load_default_inventory
from backend.app.api.v1.investigations import (
    RUNNING_INVESTIGATIONS,
    _init_graph_state,
    _run_and_persist,
)
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal, engine
from backend.app.models.investigation import Investigation, ScenarioSnapshot
from backend.app.schemas.analytics import ScenarioParameters
from backend.app.schemas.investigation import InvestigationCreate

logger = logging.getLogger("nexusai.seed")


def _extract_snapshot_metrics(sim_result) -> Dict[str, Any]:
    return {
        "net_downtime_days": round(float(sim_result.net_downtime_days), 2),
        "delta_revenue_usd": round(float(sim_result.delta_revenue_usd), 2),
        "delta_revenue_pct": round(float(sim_result.delta_revenue_pct), 2),
        "delta_net_income_usd": round(float(sim_result.delta_net_income_usd), 2),
        "delta_net_income_pct": round(float(sim_result.delta_net_income_pct), 2),
        "delta_working_capital_usd": round(float(sim_result.delta_working_capital_usd), 2),
        "baseline_current_ratio": round(float(sim_result.baseline.current_ratio), 4),
        "stressed_current_ratio": round(float(sim_result.stressed.current_ratio), 4),
    }


def seed_demo_data_if_empty() -> None:
    """Idempotently populate flagship Demo Mode records on a fresh database.

    Strictly gated by settings.NEXUS_DEMO_MODE so production/live databases are never mutated.
    """
    if not settings.NEXUS_DEMO_MODE:
        return

    with SessionLocal() as db:
        # 1. Seed 1 completed flagship multi-agent investigation if none exist
        if db.query(Investigation).count() == 0:
            try:
                payload = InvestigationCreate(
                    title="Taiwan Semiconductor Disruption (SUP-001, 45d)",
                    description=(
                        "Evaluate downstream inventory depletion, production downtime, revenue exposure, "
                        "and liquidity impact if Pacific Silicon Foundry (SUP-001) halts deliveries for 45 days."
                    ),
                    target_entity="Apex Global Technologies",
                    scenario_parameters={"supplier_id": "SUP-001", "disruption_days": 45},
                )
                inv = Investigation(
                    title=payload.title,
                    description=payload.description,
                    target_entity=payload.target_entity,
                    status="CREATED",
                )
                db.add(inv)
                db.commit()
                db.refresh(inv)

                state = _init_graph_state(inv, payload)
                RUNNING_INVESTIGATIONS[inv.id] = {
                    "id": inv.id,
                    "status": "CREATED",
                    "state": state,
                }
                _run_and_persist(inv.id, state, db_bind=engine)
                logger.info("Seeded flagship demo investigation: %s", inv.id)
            except Exception as exc:
                db.rollback()
                logger.warning("Demo investigation seeding skipped: %s", exc)

        # 2. Seed 2 deterministic Scenario Snapshots for immediate comparison on fresh DB
        if db.query(ScenarioSnapshot).count() == 0:
            try:
                fin_base = _load_default_financials()
                inv_items = _load_default_inventory()

                base_params = ScenarioParameters(
                    scenario_name="Baseline 45d Halt (SUP-001)",
                    scenario_type="SUPPLIER_FAILURE",
                    affected_supplier_id="SUP-001",
                    disruption_duration_days=45,
                    alternative_supplier_available=False,
                )
                mit_params = ScenarioParameters(
                    scenario_name="Mitigated 45d Halt (Alt Supplier)",
                    scenario_type="SUPPLIER_FAILURE",
                    affected_supplier_id="SUP-001",
                    disruption_duration_days=45,
                    alternative_supplier_available=True,
                    alternative_supplier_cost_premium_pct=20.0,
                    alternative_supplier_lead_time_delay_days=12,
                )

                base_res = ScenarioSimulationEngine.simulate(base_params, fin_base, inv_items)
                mit_res = ScenarioSimulationEngine.simulate(mit_params, fin_base, inv_items)

                db.add_all(
                    [
                        ScenarioSnapshot(
                            name=base_params.scenario_name,
                            description="Unmitigated 45-day semiconductor foundry halt (synthetic baseline).",
                            parameters_json=base_params.model_dump(),
                            metrics_json=_extract_snapshot_metrics(base_res),
                            narrative_report=(
                                "Unmitigated 45-day disruption at Pacific Silicon Foundry (SUP-001) depletes "
                                "component buffers and reduces revenue and working capital."
                            ),
                            created_by="system-demo-seed",
                        ),
                        ScenarioSnapshot(
                            name=mit_params.scenario_name,
                            description="45-day halt mitigated via qualified alternative supplier (+20% premium, -12d delay).",
                            parameters_json=mit_params.model_dump(),
                            metrics_json=_extract_snapshot_metrics(mit_res),
                            narrative_report=(
                                "Activating the alternative supplier reduces net downtime by 12 days at a "
                                "20% unit cost premium, softening net revenue and liquidity pressure."
                            ),
                            created_by="system-demo-seed",
                        ),
                    ]
                )
                db.commit()
                logger.info("Seeded 2 deterministic demo scenario snapshots.")
            except Exception as exc:
                db.rollback()
                logger.warning("Demo scenario snapshot seeding skipped: %s", exc)
