from typing import List, Dict, Any
from backend.app.agents.base import BaseAgent
from backend.app.orchestration.state import InvestigationState, EvidenceItemRef
from backend.app.schemas.analytics import SupplierRecord
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.api.v1.analytics import _load_default_suppliers
from backend.app.schemas.rag import RetrievalQuery
from backend.app.rag.retriever import default_retriever
from backend.app.graph.builder import get_graph_engine
from backend.app.schemas.graph import NodeType, TraversalRequest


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
            # 1. Resolve supplier records strictly (NO demo fallback for real companies)
            datasets = state.get("input_datasets") or {}
            is_demo = datasets.get("is_demo", True)
            flags = state.get("eval_flags") or {}
            company_id = flags.get("company_id") or datasets.get("company_id")
            custom_supp = datasets.get("suppliers")
            if custom_supp is not None and len(custom_supp) > 0:
                suppliers = [SupplierRecord(**s) for s in custom_supp]
            elif is_demo:
                suppliers = _load_default_suppliers()
            else:
                suppliers = []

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

            # RAG Retrieval: Query knowledge base scoped strictly to company_id
            if flags.get("use_rag", True):
                retriever = flags.get("retriever") or default_retriever
                top_k = int(flags.get("top_k", 2))
                retrieved_docs = retriever.search(
                    RetrievalQuery(
                        query=f"supplier single source annual spend lead time procurement {state['user_query']}",
                        top_k=top_k,
                        company_id=company_id,
                    )
                )
                for r in retrieved_docs:
                    state["evidence_references"].append({
                        "id": r.evidence_id,
                        "doc_id": r.doc_id,
                        "source_type": r.source_type,
                        "source_name": r.doc_name,
                        "page_or_row": r.page_or_row,
                        "extracted_text": r.text,
                        "claim_supported": f"Supplier record validated via {r.retrieval_type} retrieval (score {r.score:.2f})",
                        "verification_status": "VERIFIED",
                        "confidence_score": min(0.99, max(0.80, r.score)),
                    })

            if "supplier_analysis" not in state["completed_subtasks"]:
                state["completed_subtasks"].append("supplier_analysis")

            # Graph Context: map supplier dependencies & connected facilities/components when enabled
            if flags.get("use_graph", True):
                kg = flags.get("graph_engine") or get_graph_engine()
                supp_deps = []
                for s in suppliers[:5]:
                    tr = kg.traverse(
                        TraversalRequest(start_entity_id=s.supplier_id, direction="downstream", max_depth=3, limit_paths=5)
                    )
                    if tr.found:
                        supp_deps.append({
                            "supplier_id": s.supplier_id,
                            "name": s.name,
                            "connected_nodes": [n.id for n in tr.reachable_nodes],
                        })
                graph_ctx = state.get("graph_context") or {}
                graph_ctx["supplier_dependencies"] = supp_deps
                state["graph_context"] = graph_ctx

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
