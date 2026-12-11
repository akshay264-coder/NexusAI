import time
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.api.v1.analytics import _load_default_financials, _load_default_inventory
from backend.app.evaluation.configuration_registry import (
    CONFIGURATION_REGISTRY,
    LangGraphWorkflowAdapter,
)
from backend.app.evaluation.dataset_loader import BenchmarkDatasetLoader
from backend.app.evaluation.experiment_registry import ExperimentRegistry
from backend.app.evaluation.metrics.performance_metrics import summarize_performance
from backend.app.evaluation.metrics.reliability_metrics import safe_mean
from backend.app.evaluation.metrics.retrieval_metrics import compute_retrieval_metrics
from backend.app.evaluation.models import (
    AblationComparisonItem,
    AggregateMetrics,
    ArchitectureConfigId,
    BenchmarkCase,
    BenchmarkDomain,
    CaseScoreBreakdown,
    ExperimentRecord,
    ExperimentRequest,
    ScenarioBenchmarkItem,
    SystemExecutionOutput,
)
from backend.app.evaluation.scoring.evidence_scoring import score_evidence_and_reliability
from backend.app.evaluation.scoring.financial_scoring import score_financial_case
from backend.app.evaluation.scoring.graph_scoring import score_graph_case
from backend.app.evaluation.scoring.operational_scoring import score_operational_case
from backend.app.evaluation.scoring.scenario_scoring import score_scenario_case
from backend.app.evaluation.scoring.supplier_scoring import score_supplier_case
from backend.app.schemas.analytics import ScenarioParameters


def evaluate_case_output(
    case: BenchmarkCase,
    output: SystemExecutionOutput,
    top_k: int = 3,
) -> CaseScoreBreakdown:
    """Compute all applicable domain, retrieval, graph, and evidence metrics for one executed case."""
    if output.status != "COMPLETED":
        return CaseScoreBreakdown(
            case_id=case.case_id,
            domain=case.domain,
            config_id=output.config_id,
            status=output.status,
            latency_ms=output.latency_ms,
            token_usage=output.token_usage,
            estimated_cost_usd=output.estimated_cost_usd,
            output=output,
        )

    if case.domain == BenchmarkDomain.FINANCIAL:
        num_acc, mae, cls_acc = score_financial_case(case, output)
    elif case.domain == BenchmarkDomain.SUPPLIER:
        num_acc, mae, cls_acc = score_supplier_case(case, output)
    elif case.domain == BenchmarkDomain.OPERATIONAL:
        num_acc, mae, cls_acc = score_operational_case(case, output)
    elif case.domain == BenchmarkDomain.SCENARIOS:
        num_acc, mae, cls_acc = score_scenario_case(case, output)
    else:
        num_acc, mae, cls_acc = score_scenario_case(case, output)

    ret = compute_retrieval_metrics(case.evidence_fixtures, output.retrieved_doc_ids, top_k=top_k)
    g_prec, g_rec, g_comp = score_graph_case(case, output)
    ev_scores = score_evidence_and_reliability(case, output)

    component_scores = [
        v
        for v in [
            num_acc,
            cls_acc,
            g_rec,
            ev_scores["citation_coverage"],
            ev_scores["claim_support_rate"],
            ev_scores["assumption_disclosure_rate"],
            ev_scores["missing_data_disclosure_rate"],
            ev_scores["contradiction_detection_rate"],
        ]
        if v is not None
    ]
    overall = round(sum(component_scores) / len(component_scores), 4) if component_scores else None

    return CaseScoreBreakdown(
        case_id=case.case_id,
        domain=case.domain,
        config_id=output.config_id,
        status=output.status,
        numerical_accuracy=num_acc,
        mean_absolute_error=mae,
        classification_accuracy=cls_acc,
        retrieval_precision_at_k=ret["precision_at_k"],
        retrieval_recall_at_k=ret["recall_at_k"],
        retrieval_mrr=ret["mrr"],
        retrieval_ndcg=ret["ndcg"],
        graph_path_precision=g_prec,
        graph_path_recall=g_rec,
        graph_path_completeness=g_comp,
        citation_coverage=ev_scores["citation_coverage"],
        claim_support_rate=ev_scores["claim_support_rate"],
        unsupported_claim_rate=ev_scores["unsupported_claim_rate"],
        assumption_disclosure_rate=ev_scores["assumption_disclosure_rate"],
        missing_data_disclosure_rate=ev_scores["missing_data_disclosure_rate"],
        contradiction_detection_rate=ev_scores["contradiction_detection_rate"],
        overall_case_score=overall,
        latency_ms=output.latency_ms,
        token_usage=output.token_usage,
        estimated_cost_usd=output.estimated_cost_usd,
        output=output,
    )


def aggregate_config_metrics(config_id: str, results: List[CaseScoreBreakdown]) -> AggregateMetrics:
    perf = summarize_performance(results)
    completed = sum(1 for r in results if r.status == "COMPLETED")
    not_app = sum(1 for r in results if r.status == "NOT_APPLICABLE")
    failed = sum(1 for r in results if r.status == "FAILED")

    return AggregateMetrics(
        config_id=config_id,
        total_cases=len(results),
        completed_cases=completed,
        not_applicable_cases=not_app,
        failed_cases=failed,
        completion_rate=perf["completion_rate"],
        error_rate=perf["error_rate"],
        numerical_accuracy=safe_mean([r.numerical_accuracy for r in results]),
        mean_absolute_error=safe_mean([r.mean_absolute_error for r in results]),
        classification_accuracy=safe_mean([r.classification_accuracy for r in results]),
        retrieval_precision_at_k=safe_mean([r.retrieval_precision_at_k for r in results]),
        retrieval_recall_at_k=safe_mean([r.retrieval_recall_at_k for r in results]),
        retrieval_mrr=safe_mean([r.retrieval_mrr for r in results]),
        retrieval_ndcg=safe_mean([r.retrieval_ndcg for r in results]),
        graph_path_precision=safe_mean([r.graph_path_precision for r in results]),
        graph_path_recall=safe_mean([r.graph_path_recall for r in results]),
        graph_path_completeness=safe_mean([r.graph_path_completeness for r in results]),
        citation_coverage=safe_mean([r.citation_coverage for r in results]),
        claim_support_rate=safe_mean([r.claim_support_rate for r in results]),
        unsupported_claim_rate=safe_mean([r.unsupported_claim_rate for r in results]),
        assumption_disclosure_rate=safe_mean([r.assumption_disclosure_rate for r in results]),
        missing_data_disclosure_rate=safe_mean([r.missing_data_disclosure_rate for r in results]),
        contradiction_detection_rate=safe_mean([r.contradiction_detection_rate for r in results]),
        overall_score=safe_mean([r.overall_case_score for r in results]),
        avg_latency_ms=perf["avg_latency_ms"],
        total_tokens=perf["total_tokens"],
        total_cost_usd=perf["total_cost_usd"],
    )


def execute_experiment_in_place(
    db: Session,
    experiment_id: str,
    request: ExperimentRequest,
) -> ExperimentRecord:
    """Execute benchmark cases for an already-created ExperimentRun and persist results (or failure)."""
    t0 = time.perf_counter()
    loader = BenchmarkDatasetLoader()
    all_cases = loader.get_cases(case_ids=request.case_ids, domains=request.domains)

    all_breakdowns: List[CaseScoreBreakdown] = []
    agg_map: Dict[str, AggregateMetrics] = {}
    errors: List[str] = []

    try:
        if not all_cases:
            raise ValueError("No benchmark cases matched the requested filter.")

        for cfg in request.configs:
            adapter = CONFIGURATION_REGISTRY.get(cfg.value)
            if adapter is None:
                errors.append(f"Unknown configuration '{cfg.value}'.")
                continue

            cfg_results: List[CaseScoreBreakdown] = []
            for case in all_cases:
                try:
                    out = adapter.execute_case(case, top_k=request.top_k)
                except Exception as exc:
                    errors.append(f"{cfg.value}::{case.case_id}: {exc}")
                    out = SystemExecutionOutput(
                        config_id=cfg.value,
                        case_id=case.case_id,
                        status="FAILED",
                        error_message=str(exc),
                    )
                scored = evaluate_case_output(case, out, top_k=request.top_k)
                cfg_results.append(scored)
                all_breakdowns.append(scored)

            agg_map[cfg.value] = aggregate_config_metrics(cfg.value, cfg_results)

        status = "FAILED" if (not all_breakdowns and errors) else "COMPLETED"
    except Exception as exc:
        errors.append(str(exc))
        status = "FAILED"

    total_ms = round((time.perf_counter() - t0) * 1000, 2)
    return ExperimentRegistry.finalize_experiment_run(
        db=db,
        experiment_id=experiment_id,
        status=status,
        aggregate_metrics=agg_map,
        case_results=all_breakdowns,
        runtime_ms=total_ms,
        execution_errors=errors,
    )


def run_benchmark_experiment(db: Session, request: ExperimentRequest) -> ExperimentRecord:
    """Create and run a persistent benchmark evaluation experiment."""
    loader = BenchmarkDatasetLoader()
    ds = loader.load_dataset()
    run = ExperimentRegistry.create_experiment_run(
        db=db,
        experiment_name=request.experiment_name or f"Benchmark Run ({len(request.configs)} configs)",
        dataset_id=ds.dataset_id,
        dataset_version=ds.version,
        configs=[c.value for c in request.configs],
        model_name=request.model_name,
        provider=request.provider,
        prompt_version=request.prompt_version,
        temperature=request.temperature,
        retrieval_params={"top_k": request.top_k},
        experiment_params={
            "case_ids": request.case_ids,
            "domains": [d.value for d in request.domains] if request.domains else None,
        },
    )
    return execute_experiment_in_place(db, run.id, request)


def run_controlled_scenario_benchmarks(
    configs: Optional[List[ArchitectureConfigId]] = None,
) -> List[ScenarioBenchmarkItem]:
    """Execute the 9 required controlled scenario stress experiments across selected configurations."""
    selected_configs = configs or [
        ArchitectureConfigId.CONFIG_A,
        ArchitectureConfigId.CONFIG_C,
        ArchitectureConfigId.CONFIG_D,
    ]
    scenario_specs = [
        ("SCEN_BENCH_1", "1. Supplier Shutdown (SUP-001 45d)", "SUPPLIER_FAILURE", ScenarioParameters(scenario_name="Supplier Shutdown", scenario_type="SUPPLIER_FAILURE", affected_supplier_id="SUP-001", disruption_duration_days=45)),
        ("SCEN_BENCH_2", "2. Supplier Lead-Time Increase (SUP-004 35d)", "SUPPLIER_FAILURE", ScenarioParameters(scenario_name="Lead-Time Increase", scenario_type="SUPPLIER_FAILURE", affected_supplier_id="SUP-004", disruption_duration_days=35)),
        ("SCEN_BENCH_3", "3. Freight Cost Increase ($3M)", "FREIGHT_SURGE", ScenarioParameters(scenario_name="Freight Cost Increase", scenario_type="FREIGHT_SURGE", affected_supplier_id="SUP-001", disruption_duration_days=30, expedited_shipping_cost_usd=3000000.0)),
        ("SCEN_BENCH_4", "4. Raw Material Price Increase (+30%)", "PRICE_SURGE", ScenarioParameters(scenario_name="Price Surge", scenario_type="PRICE_SURGE", affected_supplier_id="SUP-001", disruption_duration_days=30, material_price_increase_pct=30.0)),
        ("SCEN_BENCH_5", "5. Demand Increase (+40%)", "DEMAND_FLUCTUATION", ScenarioParameters(scenario_name="Demand Increase", scenario_type="DEMAND_FLUCTUATION", affected_supplier_id="SUP-001", disruption_duration_days=45, demand_fluctuation_pct=40.0)),
        ("SCEN_BENCH_6", "6. Demand Decrease (-30%)", "DEMAND_FLUCTUATION", ScenarioParameters(scenario_name="Demand Decrease", scenario_type="DEMAND_FLUCTUATION", affected_supplier_id="SUP-001", disruption_duration_days=45, demand_fluctuation_pct=-30.0)),
        ("SCEN_BENCH_7", "7. Inventory Depletion (SUP-005 30d)", "COMPONENT_SHORTAGE", ScenarioParameters(scenario_name="Inventory Depletion", scenario_type="COMPONENT_SHORTAGE", affected_supplier_id="SUP-005", disruption_duration_days=30)),
        ("SCEN_BENCH_8", "8. Alternative Supplier Activation (SUP-001)", "ALTERNATIVE_SUPPLIER", ScenarioParameters(scenario_name="Alt Supplier Activation", scenario_type="ALTERNATIVE_SUPPLIER", affected_supplier_id="SUP-001", disruption_duration_days=45, alternative_supplier_available=True, alternative_supplier_lead_time_delay_days=5, alternative_supplier_cost_premium_pct=25.0)),
        ("SCEN_BENCH_9", "9. Multiple Simultaneous Disruptions", "COMBINED_DISRUPTION", ScenarioParameters(scenario_name="Combined Disruptions", scenario_type="COMBINED_DISRUPTION", affected_supplier_id="SUP-005", disruption_duration_days=30, demand_fluctuation_pct=20.0, material_price_increase_pct=15.0, expedited_shipping_cost_usd=1000000.0)),
    ]

    fin_base = _load_default_financials()
    inv_items = _load_default_inventory()
    items: List[ScenarioBenchmarkItem] = []

    for key, name, stype, params in scenario_specs:
        expected_sim = ScenarioSimulationEngine.simulate(params, financial_baseline=fin_base, inventory_items=inv_items)
        expected_nums = {
            "available_buffer_days": expected_sim.available_buffer_days,
            "net_downtime_days": expected_sim.net_downtime_days,
            "revenue_loss_usd": expected_sim.stressed.revenue_loss_usd,
            "cogs_impact_usd": expected_sim.stressed.cogs_impact_usd,
        }
        bench_case = BenchmarkCase(
            case_id=key,
            domain=BenchmarkDomain.SCENARIOS,
            difficulty="MEDIUM",
            question=f"Evaluate {name}",
            structured_inputs={"scenario_parameters": params.model_dump()},
            expected_numbers=expected_nums,
            expected_assumptions=["Deterministic stress-test assumptions apply."],
        )

        cfg_results: Dict[str, CaseScoreBreakdown] = {}
        for cfg in selected_configs:
            adapter = CONFIGURATION_REGISTRY[cfg.value]
            out = adapter.execute_case(bench_case)
            cfg_results[cfg.value] = evaluate_case_output(bench_case, out)

        items.append(
            ScenarioBenchmarkItem(
                scenario_key=key,
                scenario_name=name,
                disruption_type=stype,
                parameters=params.model_dump(),
                expected_outcomes=expected_nums,
                config_results=cfg_results,
                assumptions=[
                    "Baseline Q4 financial statement & default parts inventory used.",
                    "Deterministic stress test; not a probabilistic forecast.",
                ],
                missing_inputs=[],
            )
        )
    return items


def run_ablation_studies(case_ids: Optional[List[str]] = None) -> List[AblationComparisonItem]:
    """Execute controlled ablation studies keeping all other settings fixed."""
    loader = BenchmarkDatasetLoader()
    cases = loader.get_cases(case_ids=case_ids)

    def _run_variant(variant_id: str, use_rag: bool, use_graph: bool, use_critic: bool) -> AggregateMetrics:
        adapter = LangGraphWorkflowAdapter(
            config_id=variant_id,
            use_rag=use_rag,
            use_graph=use_graph,
            use_critic=use_critic,
        )
        scored = [evaluate_case_output(c, adapter.execute_case(c, top_k=3), top_k=3) for c in cases]
        return aggregate_config_metrics(variant_id, scored)

    # 1. Multi-Agent without RAG vs with RAG (graph=True, critic=True fixed)
    no_rag = _run_variant("MULTI_AGENT_NO_RAG", use_rag=False, use_graph=True, use_critic=True)
    with_rag = _run_variant("MULTI_AGENT_WITH_RAG", use_rag=True, use_graph=True, use_critic=True)

    # 2. Multi-Agent without Graph vs with Graph (rag=True, critic=True fixed)
    no_graph = _run_variant("MULTI_AGENT_NO_GRAPH", use_rag=True, use_graph=False, use_critic=True)
    with_graph = with_rag  # Identical settings (rag=True, graph=True, critic=True)

    # 3. Critic disabled vs enabled (rag=True, graph=True fixed)
    no_critic = _run_variant("MULTI_AGENT_NO_CRITIC", use_rag=True, use_graph=True, use_critic=False)
    with_critic = with_rag

    def _delta(a: Optional[float], b: Optional[float]) -> Optional[float]:
        if a is None or b is None:
            return None
        return round(b - a, 4)

    return [
        AblationComparisonItem(
            ablation_id="ABL-RAG",
            name="Multi-Agent without RAG vs. with RAG",
            baseline_variant=no_rag.config_id,
            treatment_variant=with_rag.config_id,
            baseline_metrics=no_rag,
            treatment_metrics=with_rag,
            delta_overall_score=_delta(no_rag.overall_score, with_rag.overall_score),
            delta_citation_coverage=_delta(no_rag.citation_coverage, with_rag.citation_coverage),
            delta_graph_path_recall=_delta(no_rag.graph_path_recall, with_rag.graph_path_recall),
            delta_contradiction_detection=_delta(no_rag.contradiction_detection_rate, with_rag.contradiction_detection_rate),
            delta_latency_ms=round(with_rag.avg_latency_ms - no_rag.avg_latency_ms, 2),
            measured_conclusion=(
                f"Enabling RAG changed retrieval recall from {no_rag.retrieval_recall_at_k} to {with_rag.retrieval_recall_at_k} "
                f"and overall score by {_delta(no_rag.overall_score, with_rag.overall_score)}."
            ),
        ),
        AblationComparisonItem(
            ablation_id="ABL-GRAPH",
            name="Multi-Agent without Graph vs. with Graph Context",
            baseline_variant=no_graph.config_id,
            treatment_variant=with_graph.config_id,
            baseline_metrics=no_graph,
            treatment_metrics=with_graph,
            delta_overall_score=_delta(no_graph.overall_score, with_graph.overall_score),
            delta_citation_coverage=_delta(no_graph.citation_coverage, with_graph.citation_coverage),
            delta_graph_path_recall=_delta(no_graph.graph_path_recall, with_graph.graph_path_recall),
            delta_contradiction_detection=_delta(no_graph.contradiction_detection_rate, with_graph.contradiction_detection_rate),
            delta_latency_ms=round(with_graph.avg_latency_ms - no_graph.avg_latency_ms, 2),
            measured_conclusion=(
                f"Enabling Knowledge Graph improved risk-path recall from {no_graph.graph_path_recall} to {with_graph.graph_path_recall}."
            ),
        ),
        AblationComparisonItem(
            ablation_id="ABL-CRITIC",
            name="Critic Verification Disabled vs. Enabled",
            baseline_variant=no_critic.config_id,
            treatment_variant=with_critic.config_id,
            baseline_metrics=no_critic,
            treatment_metrics=with_critic,
            delta_overall_score=_delta(no_critic.overall_score, with_critic.overall_score),
            delta_citation_coverage=_delta(no_critic.citation_coverage, with_critic.citation_coverage),
            delta_graph_path_recall=_delta(no_critic.graph_path_recall, with_critic.graph_path_recall),
            delta_contradiction_detection=_delta(no_critic.contradiction_detection_rate, with_critic.contradiction_detection_rate),
            delta_latency_ms=round(with_critic.avg_latency_ms - no_critic.avg_latency_ms, 2),
            measured_conclusion=(
                f"Enabling Critic verification changed contradiction detection from {no_critic.contradiction_detection_rate} "
                f"to {with_critic.contradiction_detection_rate}."
            ),
        ),
    ]
