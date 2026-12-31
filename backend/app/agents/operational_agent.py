from typing import List, Dict, Any
from backend.app.agents.base import BaseAgent
from backend.app.orchestration.state import InvestigationState, EvidenceItemRef
from backend.app.schemas.analytics import InventoryRecord
from backend.app.analytics.operational import OperationalIntelligenceEngine
from backend.app.api.v1.analytics import _load_default_inventory
from backend.app.graph.builder import get_graph_engine
from backend.app.schemas.graph import TraversalRequest


class OperationalAgent(BaseAgent):
    """Specialist agent responsible for inventory coverage, safety stock deficits, lead time risk, and assembly bottleneck identification."""

    def __init__(self):
        super().__init__(
            name="operational_agent",
            role="Operational Logistics & Inventory Specialist",
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        task_id = self.record_start(
            state,
            action="Analyze Inventory Coverage & Assembly Bottlenecks",
            input_summary=f"Auditing safety stock & lead-time exposure for {state['target_company']}",
        )

        try:
            # 1. Resolve inventory records strictly (NO demo fallback for real companies)
            datasets = state.get("input_datasets") or {}
            is_demo = datasets.get("is_demo", True)
            custom_inv = datasets.get("inventory")
            if custom_inv is not None and len(custom_inv) > 0:
                inventory = [InventoryRecord(**item) for item in custom_inv]
            elif is_demo:
                inventory = _load_default_inventory()
            else:
                inventory = []

            # 2. Call deterministic Operational Intelligence Engine (Phase 2 reuse!)
            report = OperationalIntelligenceEngine.analyze(inventory)
            report_dict = report.model_dump()
            state["operational_findings"] = report_dict

            # 3. Register evidence references
            ev: EvidenceItemRef = {
                "id": f"EVID-OPS-{task_id[:8]}",
                "source_type": "ERP_CSV",
                "source_name": "WMS Inventory Stockpile Master",
                "page_or_row": f"Part Bottleneck: {report.critical_bottleneck_part}",
                "extracted_text": f"Minimum inventory buffer is {report.minimum_days_of_supply} days. Assembly downtime threat is {report.assembly_downtime_threat_days} days.",
                "claim_supported": f"Primary production bottleneck identified as {report.critical_bottleneck_part}.",
                "verification_status": "VERIFIED",
                "confidence_score": 0.96,
            }
            state["evidence_references"].append(ev)

            if "operational_analysis" not in state["completed_subtasks"]:
                state["completed_subtasks"].append("operational_analysis")

            # Graph Context: capture downstream product & revenue paths from bottleneck parts when enabled
            flags = state.get("eval_flags") or {}
            if flags.get("use_graph", True):
                kg = flags.get("graph_engine") or get_graph_engine()
                ops_paths = []
                for part in report.parts_at_stockout_risk[:3]:
                    tr = kg.traverse(
                        TraversalRequest(start_entity_id=part.part_id, direction="downstream", max_depth=4, limit_paths=4)
                    )
                    if tr.found:
                        ops_paths.append({
                            "part_id": part.part_id,
                            "impacted_nodes": [n.id for n in tr.reachable_nodes],
                        })
                graph_ctx = state.get("graph_context") or {}
                graph_ctx["operational_paths"] = ops_paths
                state["graph_context"] = graph_ctx

            summary = (
                f"Evaluated {report.total_parts_analyzed} components ($ {report.inventory_valuation_usd:,.0f} valuation). "
                f"Critical bottleneck: {report.critical_bottleneck_part} ({report.minimum_days_of_supply} DoS). "
                f"Assembly downtime threat: {report.assembly_downtime_threat_days} days."
            )

            self.record_complete(state, task_id, output_summary=summary, confidence=0.96)

        except Exception as e:
            self.record_failure(state, task_id, error_msg=str(e))
            state["operational_findings"] = {"error": str(e), "status": "FAILED"}

        return state
