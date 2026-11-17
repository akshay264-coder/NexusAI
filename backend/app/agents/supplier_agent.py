from typing import List, Dict, Any
from backend.app.agents.base import BaseAgent
from backend.app.orchestration.state import InvestigationState, EvidenceItemRef
from backend.app.schemas.analytics import SupplierRecord
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.api.v1.analytics import _load_default_suppliers


class SupplierAgent(BaseAgent):
    """Specialist agent responsible for supplier concentration, HHI, single-source dependency, and geographic risk."""

    def __init__(self):
        super().__init__(
            name="supplier_agent",
            role="Supplier Dependency & Concentration Specialist",
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        task_id = self.record_start(
            state,
            action="Analyze Supplier Dependencies & Concentration (HHI)",
            input_summary=f"Auditing supplier network for {state['target_company']}",
        )

        try:
            # 1. Resolve supplier records
            custom_supp = state.get("input_datasets", {}).get("suppliers")
            if custom_supp:
                suppliers = [SupplierRecord(**s) for s in custom_supp]
            else:
                suppliers = _load_default_suppliers()

            # 2. Call deterministic Supplier Intelligence Engine (Phase 2 reuse!)
            report = SupplierRiskEngine.analyze(suppliers)
            report_dict = report.model_dump()
            state["supplier_findings"] = report_dict

            # 3. Register evidence references
            ev: EvidenceItemRef = {
                "id": f"EVID-SUPP-{task_id[:8]}",
                "source_type": "SUPPLIER_CONTRACT",
                "source_name": "Procurement ERP & Vendor Master",
                "page_or_row": "Vendor Concentration Audit",
                "extracted_text": f"HHI = {report.herfindahl_hirschman_index:.1f}; {report.single_source_count} single-source vendors hold ${report.single_source_spend_usd:,.0f} spend.",
                "claim_supported": f"Identified critical concentration with {', '.join(report.top_critical_suppliers)}.",
                "verification_status": "VERIFIED",
                "confidence_score": 0.97,
            }
            state["evidence_references"].append(ev)

            if "supplier_analysis" not in state["completed_subtasks"]:
                state["completed_subtasks"].append("supplier_analysis")

            summary = (
                f"Audited {report.total_suppliers} suppliers ($ {report.total_annual_spend_usd:,.0f} spend). "
                f"HHI is {report.herfindahl_hirschman_index:.1f} ({report.hhi_market_concentration}). "
                f"Single-source spend represents {report.single_source_spend_pct}% of total procurement. "
                f"Top critical: {', '.join(report.top_critical_suppliers)}."
            )

            self.record_complete(state, task_id, output_summary=summary, confidence=0.97)

        except Exception as e:
            self.record_failure(state, task_id, error_msg=str(e))
            state["supplier_findings"] = {"error": str(e), "status": "FAILED"}

        return state
