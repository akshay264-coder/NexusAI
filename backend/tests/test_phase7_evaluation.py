import pytest
from backend.app.api.v1.evaluation import (
    compare_configurations,
    compare_experiments,
    get_experiment_aggregate_metrics,
    get_experiment_details,
    get_experiment_status,
    list_benchmark_cases,
    list_benchmark_datasets,
    list_experiments,
    repeat_experiment,
    run_ablation_experiments,
    run_scenario_benchmarks,
    start_evaluation_run,
)
from backend.app.core.database import SessionLocal, init_db
from backend.app.evaluation.benchmark_runner import run_benchmark_experiment
from backend.app.evaluation.dataset_loader import BenchmarkDatasetLoader
from backend.app.evaluation.metrics.retrieval_metrics import compute_retrieval_metrics
from backend.app.evaluation.models import (
    ArchitectureConfigId,
    BenchmarkCase,
    BenchmarkDomain,
    EvidenceFixture,
    ExperimentRequest,
    SystemExecutionOutput,
)
from backend.app.evaluation.scoring.evidence_scoring import score_evidence_and_reliability
from backend.app.evaluation.scoring.graph_scoring import score_graph_case
from backend.app.evaluation.scoring.numeric_scoring import evaluate_numeric_predictions


# ---------------------------------------------------------------------------
# 1. BENCHMARK DATASET & LOADER VALIDATION
# ---------------------------------------------------------------------------

def test_benchmark_dataset_integrity_and_filtering():
    loader = BenchmarkDatasetLoader()
    ds = loader.load_dataset()
    assert ds.is_synthetic is True
    assert len(ds.cases) >= 30

    domains_present = {c.domain for c in ds.cases}
    assert domains_present == {
        BenchmarkDomain.FINANCIAL,
        BenchmarkDomain.SUPPLIER,
        BenchmarkDomain.OPERATIONAL,
        BenchmarkDomain.SCENARIOS,
        BenchmarkDomain.CROSS_DOMAIN,
        BenchmarkDomain.RELIABILITY,
    }

    fin_cases = loader.get_cases(domains=[BenchmarkDomain.FINANCIAL])
    assert len(fin_cases) >= 6


# ---------------------------------------------------------------------------
# 2. METRICS & SCORING FORMULAS
# ---------------------------------------------------------------------------

def test_scoring_formulas_and_retrieval_metrics():
    # Numerical tolerance & MAE
    acc, mae = evaluate_numeric_predictions(
        expected={"a": 100.0, "b": 50.0},
        predicted={"a": 101.0, "b": 40.0},
        tolerance_pct=2.0,
    )
    assert acc == 0.5  # 'a' within 2%, 'b' outside 2%
    assert mae == 5.5  # (1.0 + 10.0) / 2

    # Retrieval metrics: P@K, R@K, MRR, NDCG
    fixtures = [
        EvidenceFixture(doc_id="D1", filename="d1.txt", text="Relevant high", relevance=3),
        EvidenceFixture(doc_id="D2", filename="d2.txt", text="Relevant med", relevance=1),
        EvidenceFixture(doc_id="D3", filename="d3.txt", text="Irrelevant", relevance=0),
    ]
    ret = compute_retrieval_metrics(fixtures, ["D3", "D1", "D2"], top_k=3)
    assert ret["precision_at_k"] == pytest.approx(2 / 3, abs=1e-3)
    assert ret["recall_at_k"] == 1.0
    assert ret["mrr"] == 0.5
    assert 0.0 < ret["ndcg"] < 1.0

    # Graph path scoring
    case_cd = BenchmarkCase(
        case_id="G1",
        domain=BenchmarkDomain.CROSS_DOMAIN,
        question="Trace",
        expected_risk_paths=["SUP-001", "PART-MCU-88", "PROD-1", "FIN-REV"],
    )
    out_cd = SystemExecutionOutput(
        config_id="D",
        case_id="G1",
        predicted_risk_paths=["SUP-001", "PART-MCU-88", "FIN-REV"],
    )
    gp, gr, gc = score_graph_case(case_cd, out_cd)
    assert gp == 1.0
    assert gr == 0.75
    assert gc == 0.75

    # Evidence support & contradiction scoring
    out_ev = SystemExecutionOutput(
        config_id="C",
        case_id="G1",
        citations=[{"doc_id": "D1", "supports_claim": False, "contradicts": True}],
        detected_contradictions=["Contradiction flagged"],
    )
    case_ev = BenchmarkCase(
        case_id="E1",
        domain=BenchmarkDomain.RELIABILITY,
        question="Check",
        rubric={"require_citations": True, "require_contradiction_detection": True},
    )
    ev_scores = score_evidence_and_reliability(case_ev, out_ev)
    assert ev_scores["citation_coverage"] == 1.0
    assert ev_scores["unsupported_claim_rate"] == 1.0
    assert ev_scores["contradiction_detection_rate"] == 1.0


# ---------------------------------------------------------------------------
# 3. CONFIGURATION ISOLATION, PERSISTENCE, REPRODUCIBILITY & FAILURES
# ---------------------------------------------------------------------------

def test_four_configurations_persistence_and_failed_run():
    init_db()
    with SessionLocal() as db:
        req = ExperimentRequest(
            configs=[
                ArchitectureConfigId.CONFIG_A,
                ArchitectureConfigId.CONFIG_B,
                ArchitectureConfigId.CONFIG_C,
                ArchitectureConfigId.CONFIG_D,
            ],
            case_ids=["FIN-01", "SUP-01", "SCEN-01", "CD-01", "REL-02", "REL-03"],
            experiment_name="Isolation Verification Run",
        )
        rec = run_benchmark_experiment(db, req)
        assert rec.status == "COMPLETED"
        assert len(rec.aggregate_metrics) == 4

        # Config A marks CROSS_DOMAIN (CD-01) and contradiction/unknown checks (REL-02/REL-03) NOT_APPLICABLE
        assert rec.aggregate_metrics[ArchitectureConfigId.CONFIG_A.value].not_applicable_cases >= 3
        # Config A has 100% numerical accuracy on supported cases
        assert rec.aggregate_metrics[ArchitectureConfigId.CONFIG_A.value].numerical_accuracy == 1.0
        # Config C lacks graph paths on CD-01, while Config D achieves 1.0 graph path recall
        assert rec.aggregate_metrics[ArchitectureConfigId.CONFIG_C.value].graph_path_recall == 0.0
        assert rec.aggregate_metrics[ArchitectureConfigId.CONFIG_D.value].graph_path_recall == 1.0
        # Config B lacks Critic so contradiction detection is 0.0; Config D detects REL-02
        assert rec.aggregate_metrics[ArchitectureConfigId.CONFIG_B.value].contradiction_detection_rate == 0.0
        assert rec.aggregate_metrics[ArchitectureConfigId.CONFIG_D.value].contradiction_detection_rate == 1.0
        # Token counts must be None in demo mode (not fabricated)
        assert rec.aggregate_metrics[ArchitectureConfigId.CONFIG_D.value].total_tokens is None

        # Failed experiment (no matching cases) must remain recorded as FAILED
        fail_req = ExperimentRequest(case_ids=["NONEXISTENT-CASE-999"], experiment_name="Expected Failure")
        fail_rec = run_benchmark_experiment(db, fail_req)
        assert fail_rec.status == "FAILED"
        assert len(fail_rec.execution_errors) >= 1
        persisted_fail = get_experiment_details(fail_rec.experiment_id, db=db)
        assert persisted_fail.status == "FAILED"


# ---------------------------------------------------------------------------
# 4. CONTROLLED SCENARIOS, ABLATIONS & EVALUATION APIS
# ---------------------------------------------------------------------------

def test_controlled_scenarios_ablations_and_apis():
    init_db()
    datasets = list_benchmark_datasets()
    assert datasets[0]["total_cases"] >= 30

    cases = list_benchmark_cases(domain=BenchmarkDomain.SCENARIOS, limit=10, offset=0)
    assert len(cases) == 7

    # 9 Controlled Scenario Benchmarks
    scen_items = run_scenario_benchmarks(configs=[ArchitectureConfigId.CONFIG_A, ArchitectureConfigId.CONFIG_D])
    assert len(scen_items) == 9
    for item in scen_items:
        assert item.config_results[ArchitectureConfigId.CONFIG_D.value].numerical_accuracy == 1.0

    # Controlled Ablations on subset for fast deterministic verification
    ablation_items = run_ablation_experiments(case_ids=["FIN-02", "CD-01", "REL-02", "REL-04"])
    assert len(ablation_items) == 3
    ab_map = {a.ablation_id: a for a in ablation_items}
    assert ab_map["ABL-GRAPH"].delta_graph_path_recall > 0.0
    assert ab_map["ABL-CRITIC"].delta_contradiction_detection > 0.0

    # API Persistence, Repeat, and Experiment Comparison
    with SessionLocal() as db:
        e1 = start_evaluation_run(
            request=ExperimentRequest(case_ids=["FIN-01", "CD-01"], configs=[ArchitectureConfigId.CONFIG_D]),
            db=db,
        )
        status = get_experiment_status(e1.experiment_id, db=db)
        assert status["status"] == "COMPLETED"

        metrics = get_experiment_aggregate_metrics(e1.experiment_id, db=db)
        assert ArchitectureConfigId.CONFIG_D.value in metrics

        e2 = repeat_experiment(e1.experiment_id, db=db)
        assert e2.experiment_id != e1.experiment_id
        assert e2.aggregate_metrics[ArchitectureConfigId.CONFIG_D.value].numerical_accuracy == (
            e1.aggregate_metrics[ArchitectureConfigId.CONFIG_D.value].numerical_accuracy
        )

        comp = compare_experiments(exp_a=e1.experiment_id, exp_b=e2.experiment_id, db=db)
        assert comp["config_deltas"][ArchitectureConfigId.CONFIG_D.value]["delta_overall_score"] == 0.0

        exps = list_experiments(limit=10, offset=0, db=db)
        assert len(exps) >= 2

        comp_cfg = compare_configurations(
            request=ExperimentRequest(case_ids=["FIN-01"], configs=[ArchitectureConfigId.CONFIG_A]),
            db=db,
        )
        assert comp_cfg.status == "COMPLETED"
