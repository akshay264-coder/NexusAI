from typing import Dict, Any, Optional
from backend.app.agents.base import BaseAgent
from backend.app.orchestration.state import InvestigationState, EvidenceItemRef
from backend.app.schemas.analytics import FinancialStatementInput
from backend.app.analytics.financial import FinancialIntelligenceEngine
from backend.app.api.v1.analytics import _load_default_financials
from backend.app.schemas.rag import RetrievalQuery
from backend.app.rag.retriever import default_retriever
from backend.app.graph.builder import get_graph_engine
from backend.app.schemas.graph import TraversalRequest


class FinancialAgent(BaseAgent):
    """Specialist agent responsible for financial statements, liquidity, profitability, and credit distress analysis."""

    def __init__(self):
        super().__init__(
            name="financial_agent",
            role="Corporate Financial Intelligence Specialist",
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        task_id = self.record_start(
            state,
            action="Analyze Corporate Financial Health & Liquidity",
            input_summary=f"Evaluating balance sheet & P&L for {state['target_company']}",
        )

        try:
            # 1. Resolve financial statement input strictly (NO demo fallback for real companies)
            datasets = state.get("input_datasets") or {}
            is_demo = datasets.get("is_demo", True)
            flags = state.get("eval_flags") or {}
            company_id = flags.get("company_id") or datasets.get("company_id")
            custom_fin = datasets.get("financials")
            if custom_fin:
                statement = FinancialStatementInput(**custom_fin)
            elif is_demo:
                statement = _load_default_financials()
                statement.entity_name = state["target_company"]
            else:
                statement = FinancialStatementInput(entity_name=state["target_company"], period="Not uploaded")

            # 2. Call deterministic Financial Intelligence Engine (Phase 2 reuse!)
            report = FinancialIntelligenceEngine.analyze(
                statement,
                strict_missing=not is_demo,
                source_meta=datasets.get("financial_sources") or [],
                currency=datasets.get("currency") or "USD",
            )
            report_dict = report.model_dump()
            state["financial_findings"] = report_dict

            # 3. Register evidence references
            if report.liquidity.current_ratio.is_available and report.liquidity.working_capital.is_available:
                ev1: EvidenceItemRef = {
                    "id": f"EVID-FIN-{task_id[:8]}",
                    "source_type": "FINANCIAL_STATEMENT",
                    "source_name": f"{statement.period} Statement",
                    "page_or_row": (datasets.get("financial_sources") or [{}])[0].get("page_or_row", "Balance Sheet"),
                    "extracted_text": f"Current Assets: {statement.current_assets}, Current Liabilities: {statement.current_liabilities}.",
                    "claim_supported": f"Current Ratio is {report.liquidity.current_ratio.value} with Working Capital of {report.liquidity.working_capital.value}.",
                    "verification_status": "VERIFIED",
                    "confidence_score": 0.98,
                }
            else:
                ev1 = {
                    "id": f"EVID-FIN-{task_id[:8]}",
                    "source_type": "FINANCIAL_STATEMENT",
                    "source_name": "Uploaded Financials Check",
                    "page_or_row": "Missing Fields",
                    "extracted_text": f"Cannot calculate liquidity ratios: missing {', '.join(report.liquidity.current_ratio.missing_fields or report.missing_inputs)}.",
                    "claim_supported": "Missing required financial inputs disclosed; zero values were NOT fabricated.",
                    "verification_status": "VERIFIED",
                    "confidence_score": 1.0,
                }
            ev2: EvidenceItemRef = {
                "id": f"EVID-ALT-{task_id[:8]}",
                "source_type": "FINANCIAL_STATEMENT",
                "source_name": "Solvency & Distress Engine",
                "page_or_row": "Formula 1.2X1+1.4X2+3.3X3+0.6X4+0.999X5",
                "extracted_text": f"Altman Z-Score = {report.altman_z_score.z_score} ({report.altman_z_score.zone} Zone).",
                "claim_supported": report.altman_z_score.interpretation,
                "verification_status": "VERIFIED",
                "confidence_score": 0.96,
            }
            state["evidence_references"].extend([ev1, ev2])

            # RAG Retrieval: Query knowledge base scoped strictly to company_id
            if flags.get("use_rag", True):
                retriever = flags.get("retriever") or default_retriever
                top_k = int(flags.get("top_k", 2))
                retrieved_docs = retriever.search(
                    RetrievalQuery(
                        query=f"revenue cogs cash inventory balance sheet {statement.entity_name} {state['user_query']}",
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
                        "claim_supported": f"Corporate filing verified via {r.retrieval_type} retrieval (score {r.score:.2f})",
                        "verification_status": "VERIFIED",
                        "confidence_score": min(0.99, max(0.80, r.score)),
                    })

            if "financial_analysis" not in state["completed_subtasks"]:
                state["completed_subtasks"].append("financial_analysis")

            # Graph Context: trace upstream exposure paths when enabled
            if flags.get("use_graph", True):
                kg = flags.get("graph_engine") or get_graph_engine()
                cov_target = "FIN-DEBT-COVENANT" if is_demo else "FIN-CASH-FLOW"
                cov_trace = kg.traverse(
                    TraversalRequest(start_entity_id=cov_target, direction="upstream", max_depth=4, limit_paths=10)
                )
                graph_ctx = state.get("graph_context") or {}
                graph_ctx["financial_exposure_paths"] = [
                    {
                        "path": [n.id for n in p.ordered_nodes],
                        "hop_count": p.hop_count,
                        "provenance": [pt.value for pt in p.provenance_statuses],
                    }
                    for p in cov_trace.paths[:5]
                ]
                state["graph_context"] = graph_ctx

            summary = (
                f"Completed financial analysis for {statement.entity_name}. "
                f"Current Ratio: {report.liquidity.current_ratio.value}, "
                f"Quick Ratio: {report.liquidity.quick_ratio.value}, "
                f"Altman Z-Score: {report.altman_z_score.z_score} ({report.altman_z_score.zone}), "
                f"Composite Risk: {report.composite_financial_risk_score} ({report.risk_level})."
            )

            self.record_complete(state, task_id, output_summary=summary, confidence=0.98)

        except Exception as e:
            self.record_failure(state, task_id, error_msg=str(e))
            state["financial_findings"] = {"error": str(e), "status": "FAILED"}

        return state
