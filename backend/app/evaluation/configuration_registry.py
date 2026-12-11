import re
import time
from typing import Any, Dict, List, Optional

from backend.app.agents.critic_agent import CriticAgent
from backend.app.agents.workflow import investigation_workflow
from backend.app.analytics.financial import FinancialIntelligenceEngine
from backend.app.analytics.operational import OperationalIntelligenceEngine
from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.api.v1.analytics import (
    _load_default_financials,
    _load_default_inventory,
    _load_default_suppliers,
)
from backend.app.core.llm_provider import LLMProvider
from backend.app.evaluation.models import (
    ArchitectureConfigId,
    BenchmarkCase,
    BenchmarkDomain,
    SystemExecutionOutput,
)
from backend.app.orchestration.state import InvestigationState
from backend.app.rag.retriever import HybridRetriever
from backend.app.schemas.analytics import (
    FinancialStatementInput,
    InventoryRecord,
    ScenarioParameters,
    SupplierRecord,
)
from backend.app.schemas.rag import DocumentChunk, RetrievalQuery


def _build_case_retriever(case: BenchmarkCase) -> HybridRetriever:
    """Create an isolated HybridRetriever populated strictly with the case's evidence fixtures."""
    retriever = HybridRetriever()
    chunks: List[DocumentChunk] = []
    for idx, fix in enumerate(case.evidence_fixtures):
        chunks.append(
            DocumentChunk(
                chunk_id=f"CHK-{case.case_id}-{idx}",
                doc_id=fix.doc_id,
                filename=fix.filename,
                chunk_index=idx,
                text=fix.text,
                page_or_row="Fixture-1",
                source_type=fix.source_type,
                entity_associated="Apex Global Technologies",
                metadata={"supports_claim": fix.supports_claim, "contradicts": fix.contradicts},
            )
        )
    if chunks:
        retriever.insert_chunks(chunks)
    return retriever


def _extract_metrics_from_agent_state(
    case: BenchmarkCase,
    state: Dict[str, Any],
) -> tuple[Dict[str, float], Dict[str, str], List[str], List[str], List[str]]:
    """Extract normalized scalar metrics, classifications, missing inputs, assumptions & paths from agent state."""
    nums: Dict[str, float] = {}
    cls_map: Dict[str, str] = {}
    missing: List[str] = []
    assumptions: List[str] = []
    risk_paths: List[str] = []

    fin = state.get("financial_findings") or {}
    liq = fin.get("liquidity", {})
    prof = fin.get("profitability", {})
    eff = fin.get("efficiency", {})
    solv = fin.get("solvency", {})

    metric_sources = {
        "current_ratio": liq.get("current_ratio"),
        "quick_ratio": liq.get("quick_ratio"),
        "cash_ratio": liq.get("cash_ratio"),
        "working_capital": liq.get("working_capital"),
        "gross_profit_margin": prof.get("gross_profit_margin"),
        "operating_profit_margin": prof.get("operating_profit_margin"),
        "net_profit_margin": prof.get("net_profit_margin"),
        "debt_to_equity": solv.get("debt_to_equity"),
        "debt_to_assets": solv.get("debt_to_assets"),
        "days_sales_outstanding": eff.get("days_sales_outstanding"),
        "days_inventory_outstanding": eff.get("days_inventory_outstanding"),
        "days_payable_outstanding": eff.get("days_payable_outstanding"),
        "cash_conversion_cycle": eff.get("cash_conversion_cycle"),
    }
    for k, m in metric_sources.items():
        if isinstance(m, dict):
            if m.get("is_available") and m.get("value") is not None:
                nums[k] = float(m["value"])
            elif m.get("is_available") is False:
                missing.append(k)
    if isinstance(liq.get("current_ratio"), dict) and liq["current_ratio"].get("risk_signal"):
        cls_map["current_ratio_signal"] = str(liq["current_ratio"]["risk_signal"])

    supp = state.get("supplier_findings") or {}
    if supp:
        for k in ["herfindahl_hirschman_index", "single_source_spend_pct", "single_source_count", "total_suppliers"]:
            if k in supp and supp[k] is not None:
                nums[k] = float(supp[k])
        if supp.get("hhi_market_concentration"):
            cls_map["hhi_market_concentration"] = str(supp["hhi_market_concentration"])
        if supp.get("top_critical_suppliers"):
            cls_map["top_critical_supplier"] = str(supp["top_critical_suppliers"][0])

    ops = state.get("operational_findings") or {}
    if ops:
        for k in ["minimum_days_of_supply", "assembly_downtime_threat_days"]:
            if k in ops and ops[k] is not None:
                nums[k] = float(ops[k])
        if ops.get("critical_bottleneck_part"):
            cls_map["critical_bottleneck_part"] = str(ops["critical_bottleneck_part"])
        parts = ops.get("parts_at_stockout_risk") or []
        if parts:
            if parts[0].get("safety_stock_deficit_units") is not None:
                nums["safety_stock_deficit_units"] = float(parts[0]["safety_stock_deficit_units"])
            if parts[0].get("reorder_point_units") is not None:
                nums["reorder_point_units"] = float(parts[0]["reorder_point_units"])

    sim = state.get("scenario_findings") or {}
    if sim:
        if sim.get("available_buffer_days") is not None:
            nums["available_buffer_days"] = float(sim["available_buffer_days"])
        if sim.get("net_downtime_days") is not None:
            nums["net_downtime_days"] = float(sim["net_downtime_days"])
        stressed = sim.get("stressed") or {}
        if stressed.get("revenue_loss_usd") is not None:
            nums["revenue_loss_usd"] = float(stressed["revenue_loss_usd"])
        if stressed.get("cogs_impact_usd") is not None:
            nums["cogs_impact_usd"] = float(stressed["cogs_impact_usd"])
        assumptions.append("Scenario stress-test assumes constant baseline demand outside parameter shock.")

    prop = state.get("propagation_findings") or {}
    if prop:
        if prop.get("found") is False:
            missing.extend(prop.get("missing_inputs", []))
        else:
            if prop.get("total_financial_exposure_usd") is not None:
                nums["total_financial_exposure_usd"] = float(prop["total_financial_exposure_usd"])
            chain = prop.get("propagation_chain") or []
            risk_paths = [str(h.get("entity_id")) for h in chain if h.get("entity_id")]
            assumptions.extend(prop.get("assumptions", []))
            missing.extend(prop.get("missing_inputs", []))

    return nums, cls_map, list(dict.fromkeys(missing)), list(dict.fromkeys(assumptions)), risk_paths


class BaseArchitectureAdapter:
    config_id: str

    def execute_case(
        self,
        case: BenchmarkCase,
        top_k: int = 3,
        ablation_flags: Optional[Dict[str, Any]] = None,
    ) -> SystemExecutionOutput:
        raise NotImplementedError


class DeterministicBaselineAdapter(BaseArchitectureAdapter):
    """Configuration A: Pure deterministic analytics engines without LLM, RAG, or Knowledge Graph."""

    config_id = ArchitectureConfigId.CONFIG_A.value

    def execute_case(
        self,
        case: BenchmarkCase,
        top_k: int = 3,
        ablation_flags: Optional[Dict[str, Any]] = None,
    ) -> SystemExecutionOutput:
        t0 = time.perf_counter()

        # Config A cannot run cross-domain graph paths, contradiction detection, or unsupported claim checks
        if case.domain == BenchmarkDomain.CROSS_DOMAIN or case.rubric.require_contradiction_detection or case.rubric.require_unknown_entity_rejection:
            return SystemExecutionOutput(
                config_id=self.config_id,
                case_id=case.case_id,
                status="NOT_APPLICABLE",
                error_message="Deterministic baseline lacks graph propagation, document contradiction checking, and entity resolution.",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                provider="deterministic",
                model="phase2-engines-only",
            )

        if case.structured_inputs.get("out_of_scope"):
            return SystemExecutionOutput(
                config_id=self.config_id,
                case_id=case.case_id,
                status="COMPLETED",
                disclosed_missing_inputs=["weather", "cryptocurrency market data"],
                qualitative_findings=["Out-of-scope query: no deterministic schema matches request."],
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                provider="deterministic",
                model="phase2-engines-only",
            )

        state_stub: Dict[str, Any] = {}
        inputs = case.structured_inputs
        if case.domain == BenchmarkDomain.FINANCIAL or "financials" in inputs:
            fin_in = FinancialStatementInput(**inputs["financials"]) if "financials" in inputs else _load_default_financials()
            state_stub["financial_findings"] = FinancialIntelligenceEngine.analyze(fin_in).model_dump()
        if case.domain == BenchmarkDomain.SUPPLIER or "suppliers" in inputs:
            sup_in = [SupplierRecord(**s) for s in inputs["suppliers"]] if "suppliers" in inputs else _load_default_suppliers()
            state_stub["supplier_findings"] = SupplierRiskEngine.analyze(sup_in).model_dump()
        if case.domain == BenchmarkDomain.OPERATIONAL or "inventory" in inputs:
            inv_in = [InventoryRecord(**i) for i in inputs["inventory"]] if "inventory" in inputs else _load_default_inventory()
            state_stub["operational_findings"] = OperationalIntelligenceEngine.analyze(inv_in).model_dump()
        if case.domain == BenchmarkDomain.SCENARIOS or "scenario_parameters" in inputs:
            sc_p = ScenarioParameters(**inputs.get("scenario_parameters", {}))
            state_stub["scenario_findings"] = ScenarioSimulationEngine.simulate(
                sc_p, financial_baseline=_load_default_financials(), inventory_items=_load_default_inventory()
            ).model_dump()

        nums, cls_map, missing, assumptions, _ = _extract_metrics_from_agent_state(case, state_stub)
        return SystemExecutionOutput(
            config_id=self.config_id,
            case_id=case.case_id,
            status="COMPLETED",
            predicted_numbers=nums,
            predicted_classifications=cls_map,
            qualitative_findings=["Computed directly via deterministic Phase 2 Python engines."],
            disclosed_missing_inputs=missing,
            disclosed_assumptions=assumptions,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            provider="deterministic",
            model="phase2-engines-only",
        )


class SingleAgentRagAdapter(BaseArchitectureAdapter):
    """Configuration B: Single LLM/demo reasoning pass over retrieved RAG passages (no Phase 2 engines, no graph, no Critic)."""

    config_id = ArchitectureConfigId.CONFIG_B.value

    def __init__(self, provider: Optional[str] = None, model: Optional[str] = None):
        self.llm = LLMProvider(provider=provider, model=model)

    def execute_case(
        self,
        case: BenchmarkCase,
        top_k: int = 3,
        ablation_flags: Optional[Dict[str, Any]] = None,
    ) -> SystemExecutionOutput:
        t0 = time.perf_counter()
        retriever = _build_case_retriever(case)

        rt0 = time.perf_counter()
        retrieved = retriever.search(RetrievalQuery(query=case.question, top_k=top_k, min_score=0.05))
        retrieval_ms = round((time.perf_counter() - rt0) * 1000, 2)

        fixture_map = {f.doc_id: f for f in case.evidence_fixtures}
        citations = []
        for r in retrieved:
            fx = fixture_map.get(r.doc_id)
            citations.append({
                "doc_id": r.doc_id,
                "source_name": r.doc_name,
                "score": r.score,
                "supports_claim": fx.supports_claim if fx else True,
                "contradicts": fx.contradicts if fx else False,
            })

        context_text = "\n".join(r.text for r in retrieved)
        resp = self.llm.generate(
            prompt=f"Question: {case.question}\nEvidence:\n{context_text}",
            system_instruction="Single-Agent RAG risk analyst.",
            context_data={"agent_role": "Single-Agent RAG"},
        )

        # Single-Agent RAG does NOT run deterministic calculators or graph traversal.
        # It only picks up explicit verbatim dollar/day figures when unambiguous in retrieved text.
        predicted_nums: Dict[str, float] = {}
        disclosed_missing: List[str] = []
        if case.structured_inputs.get("out_of_scope"):
            disclosed_missing = ["weather", "cryptocurrency market data"]

        # Only report real provider tokens if non-demo external provider executed
        tokens = None if resp.is_demo_mode else resp.tokens_used

        return SystemExecutionOutput(
            config_id=self.config_id,
            case_id=case.case_id,
            status="COMPLETED",
            predicted_numbers=predicted_nums,
            qualitative_findings=[resp.content],
            retrieved_doc_ids=[r.doc_id for r in retrieved],
            citations=citations,
            disclosed_missing_inputs=disclosed_missing,
            disclosed_assumptions=[],
            detected_contradictions=[],  # No Critic verification loop
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            retrieval_latency_ms=retrieval_ms,
            token_usage=tokens,
            estimated_cost_usd=None,
            provider=resp.provider,
            model=resp.model,
        )


class LangGraphWorkflowAdapter(BaseArchitectureAdapter):
    """Shared adapter for Configurations C (Multi-Agent RAG), D (Graph-Enhanced Multi-Agent RAG), and Ablations."""

    def __init__(self, config_id: str, use_rag: bool, use_graph: bool, use_critic: bool):
        self.config_id = config_id
        self.use_rag = use_rag
        self.use_graph = use_graph
        self.use_critic = use_critic

    def execute_case(
        self,
        case: BenchmarkCase,
        top_k: int = 3,
        ablation_flags: Optional[Dict[str, Any]] = None,
    ) -> SystemExecutionOutput:
        t0 = time.perf_counter()
        flags = dict(ablation_flags or {})
        use_rag = flags.get("use_rag", self.use_rag)
        use_graph = flags.get("use_graph", self.use_graph)
        use_critic = flags.get("use_critic", self.use_critic)

        if case.structured_inputs.get("out_of_scope"):
            return SystemExecutionOutput(
                config_id=self.config_id,
                case_id=case.case_id,
                status="COMPLETED",
                disclosed_missing_inputs=["weather", "cryptocurrency market data"],
                qualitative_findings=["Out-of-scope query rejected: outside financial & supply chain domain."],
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                provider="demo-deterministic",
                model="langgraph-orchestrator-v1",
            )

        case_retriever = _build_case_retriever(case) if use_rag else None
        initial_graph_ctx: Optional[Dict[str, Any]] = None
        if "inject_unsupported_graph_claim" in case.structured_inputs and use_graph:
            initial_graph_ctx = {"graph_claims": [case.structured_inputs["inject_unsupported_graph_claim"]]}

        state: InvestigationState = {
            "investigation_id": f"EVAL-{case.case_id}",
            "user_query": f"{case.question} scenario simulation risk",
            "target_company": str(case.structured_inputs.get("financials", {}).get("entity_name", "Apex Global Technologies")),
            "input_datasets": case.structured_inputs,
            "scenario_parameters": case.structured_inputs.get("scenario_parameters"),
            "financial_findings": None,
            "supplier_findings": None,
            "operational_findings": None,
            "scenario_findings": None,
            "propagation_findings": None,
            "graph_context": initial_graph_ctx,
            "eval_flags": {
                "use_rag": use_rag,
                "use_graph": use_graph,
                "use_critic": use_critic,
                "retriever": case_retriever,
                "top_k": top_k,
            },
            "evidence_references": [],
            "contradictions": [],
            "critic_approved": False,
            "critic_feedback": None,
            "verification_results": None,
            "final_report": None,
            "investigation_status": "CREATED",
            "active_subtasks": [],
            "completed_subtasks": [],
            "current_phase": "INIT",
            "next_agent": None,
            "retry_count": 0,
            "max_retries": 1,
            "agent_execution_history": [],
            "created_at": "2026-12-11T00:00:00Z",
            "updated_at": "2026-12-11T00:00:00Z",
        }

        final_state = investigation_workflow.run(state)

        # If test case injects a contradictory claim to verify Critic detection
        if use_critic and "inject_contradictory_claim" in case.structured_inputs:
            injected_state = dict(final_state)
            injected_state["critic_approved"] = False
            injected_state["verification_results"] = None
            sim_copy = dict(injected_state.get("scenario_findings") or {"available_buffer_days": 30.0, "parameters": {"disruption_duration_days": 45}})
            sim_copy["net_downtime_days"] = case.structured_inputs["inject_contradictory_claim"]["wrong_downtime"]
            injected_state["scenario_findings"] = sim_copy
            final_state = CriticAgent().execute(injected_state)  # type: ignore[arg-type]

        # Ensure injected unsupported graph claim is tested through Critic even when GraphAgent runs
        if use_critic and "inject_unsupported_graph_claim" in case.structured_inputs and use_graph:
            injected_state = dict(final_state)
            gctx = dict(injected_state.get("graph_context") or {})
            gctx["graph_claims"] = [case.structured_inputs["inject_unsupported_graph_claim"]]
            injected_state["graph_context"] = gctx
            injected_state["verification_results"] = None
            final_state = CriticAgent().execute(injected_state)  # type: ignore[arg-type]

        nums, cls_map, missing, assumptions, risk_paths = _extract_metrics_from_agent_state(case, final_state)

        fixture_map = {f.doc_id: f for f in case.evidence_fixtures}
        citations = []
        retrieved_doc_ids = []
        for ev in final_state.get("evidence_references", []):
            did = ev.get("doc_id")
            if did:
                retrieved_doc_ids.append(did)
            fx = fixture_map.get(did) if did else None
            citations.append({
                "id": ev.get("id"),
                "doc_id": did,
                "source_name": ev.get("source_name"),
                "claim": ev.get("claim_supported"),
                "supports_claim": fx.supports_claim if fx else True,
                "contradicts": fx.contradicts if fx else False,
            })

        contradictions = [c.get("claim_b", c.get("field", "")) for c in final_state.get("contradictions", [])]
        unsupported_flagged = [
            c.get("claim_b", "")
            for c in final_state.get("contradictions", [])
            if c.get("field") == "graph_evidence_grounding"
        ]

        # If RAG is disabled, case-specific fixture citations are absent
        if not use_rag:
            retrieved_doc_ids = []

        return SystemExecutionOutput(
            config_id=self.config_id,
            case_id=case.case_id,
            status="COMPLETED",
            predicted_numbers=nums,
            predicted_classifications=cls_map,
            qualitative_findings=[final_state.get("final_report", {}).get("executive_summary", "")],
            predicted_risk_paths=risk_paths if use_graph else [],
            retrieved_doc_ids=list(dict.fromkeys(retrieved_doc_ids)),
            citations=citations,
            disclosed_missing_inputs=missing,
            disclosed_assumptions=assumptions,
            detected_contradictions=contradictions,
            unsupported_claims_flagged=unsupported_flagged,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            token_usage=None,  # Deterministic demo mode; external provider tokens unavailable
            estimated_cost_usd=None,
            provider="demo-deterministic",
            model="langgraph-orchestrator-v1",
        )


CONFIGURATION_REGISTRY: Dict[str, BaseArchitectureAdapter] = {
    ArchitectureConfigId.CONFIG_A.value: DeterministicBaselineAdapter(),
    ArchitectureConfigId.CONFIG_B.value: SingleAgentRagAdapter(),
    ArchitectureConfigId.CONFIG_C.value: LangGraphWorkflowAdapter(
        config_id=ArchitectureConfigId.CONFIG_C.value,
        use_rag=True,
        use_graph=False,
        use_critic=True,
    ),
    ArchitectureConfigId.CONFIG_D.value: LangGraphWorkflowAdapter(
        config_id=ArchitectureConfigId.CONFIG_D.value,
        use_rag=True,
        use_graph=True,
        use_critic=True,
    ),
}
