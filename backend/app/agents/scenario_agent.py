from typing import Dict, Any, Optional
from backend.app.agents.base import BaseAgent
from backend.app.orchestration.state import InvestigationState, EvidenceItemRef
from backend.app.schemas.analytics import ScenarioParameters, FinancialStatementInput, InventoryRecord
from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.analytics.propagation import CrossDomainPropagationEngine
from backend.app.api.v1.analytics import _load_default_financials, _load_default_inventory
from backend.app.graph.builder import get_graph_engine


class ScenarioAgent(BaseAgent):
    """Specialist agent responsible for deterministic what-if disruption simulation and cross-domain risk propagation."""

    def __init__(self):
        super().__init__(
            name="scenario_agent",
            role="Disruption Simulation & Cross-Domain Shock Specialist",
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        task_id = self.record_start(
            state,
            action="Simulate Disruption Shock & Trace Cross-Domain Impact",
            input_summary=f"Running shock propagation for {state['target_company']}",
        )

        try:
            # 1. Resolve Scenario Parameters
            custom_params = state.get("scenario_parameters") or {}
            params = ScenarioParameters(**custom_params) if custom_params else ScenarioParameters()

            # 2. Extract baseline financial and inventory data from earlier agent findings or defaults
            fin_input = _load_default_financials()
            inv_items = _load_default_inventory()

            # 3. Call deterministic Scenario Simulation Engine (Phase 2 reuse!)
            sim_result = ScenarioSimulationEngine.simulate(
                params=params,
                financial_baseline=fin_input,
                inventory_items=inv_items,
            )
            state["scenario_findings"] = sim_result.model_dump()

            # 4. Call deterministic Cross-Domain Propagation Engine when graph is enabled
            flags = state.get("eval_flags") or {}
            if flags.get("use_graph", True):
                prop_engine = CrossDomainPropagationEngine(graph_engine=get_graph_engine())
                prop_result = prop_engine.trace_disruption(
                    supplier_id=params.affected_supplier_id or "SUP-001",
                    disruption_days=params.disruption_duration_days,
                    alternative_supplier_available=params.alternative_supplier_available,
                    alternative_lead_time_delay_days=params.alternative_supplier_lead_time_delay_days,
                )
                state["propagation_findings"] = prop_result.model_dump()

                graph_ctx = state.get("graph_context") or {}
                graph_ctx["propagation_summary"] = {
                    "origin_supplier_id": prop_result.origin_supplier_id,
                    "found": prop_result.found,
                    "hop_count": len(prop_result.propagation_chain),
                    "impacted_components": prop_result.impacted_components,
                    "impacted_products": prop_result.impacted_products,
                    "total_financial_exposure_usd": prop_result.total_financial_exposure_usd,
                }
                state["graph_context"] = graph_ctx
            else:
                state["propagation_findings"] = None

            # 5. Register evidence references
            ev1: EvidenceItemRef = {
                "id": f"EVID-SIM-{task_id[:8]}",
                "source_type": "TRADE_DATA",
                "source_name": "Deterministic Shock Simulation Engine",
                "page_or_row": f"Scenario: {params.scenario_name}",
                "extracted_text": (
                    f"Buffer: {sim_result.available_buffer_days} days. "
                    f"Net downtime: {sim_result.net_downtime_days} days. "
                    f"Revenue loss: ${sim_result.stressed.revenue_loss_usd:,.0f}. "
                    f"Current ratio falls to {sim_result.stressed.current_ratio}."
                ),
                "claim_supported": sim_result.liquidity_impact_assessment,
                "verification_status": "VERIFIED",
                "confidence_score": 0.95,
            }
            state["evidence_references"].append(ev1)

            if "scenario_simulation" not in state["completed_subtasks"]:
                state["completed_subtasks"].append("scenario_simulation")

            # If revisiting after a Critic rejection, clear verification_results so Critic re-audits
            if (state.get("verification_results") or {}).get("status") == "REJECTED":
                state["verification_results"] = None

            summary = (
                f"Simulated {params.scenario_name} ({params.disruption_duration_days} days). "
                f"Buffer: {sim_result.available_buffer_days} days, Net downtime: {sim_result.net_downtime_days} days. "
                f"Revenue loss: ${sim_result.stressed.revenue_loss_usd:,.0f} ({sim_result.delta_revenue_pct}%). "
                f"Working capital delta: ${sim_result.delta_working_capital_usd:,.0f}."
            )

            self.record_complete(state, task_id, output_summary=summary, confidence=0.95)

        except Exception as e:
            self.record_failure(state, task_id, error_msg=str(e))
            state["scenario_findings"] = {"error": str(e), "status": "FAILED"}

        return state
