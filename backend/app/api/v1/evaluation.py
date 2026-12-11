from typing import Annotated, Any, Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal, get_db
from backend.app.models.investigation import User
from backend.app.security.auth import UserRole, require_roles
from backend.app.evaluation.benchmark_runner import (
    execute_experiment_in_place,
    run_ablation_studies,
    run_benchmark_experiment,
    run_controlled_scenario_benchmarks,
)
from backend.app.evaluation.dataset_loader import BenchmarkDatasetLoader
from backend.app.evaluation.experiment_comparator import compare_two_experiments
from backend.app.evaluation.experiment_registry import ExperimentRegistry
from backend.app.evaluation.models import (
    AblationComparisonItem,
    ArchitectureConfigId,
    BenchmarkCase,
    BenchmarkDomain,
    ExperimentRecord,
    ExperimentRequest,
    ScenarioBenchmarkItem,
)

router = APIRouter(prefix="/evaluation", tags=["Evaluation & Benchmarks"])


def _run_experiment_bg(experiment_id: str, request: ExperimentRequest) -> None:
    with SessionLocal() as db:
        execute_experiment_in_place(db, experiment_id, request)


@router.get("/datasets")
def list_benchmark_datasets(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
) -> List[Dict[str, Any]]:
    """List available benchmark datasets and domain coverage breakdowns."""
    loader = BenchmarkDatasetLoader()
    return loader.list_datasets_metadata()


@router.get("/cases", response_model=List[BenchmarkCase])
def list_benchmark_cases(
    domain: Annotated[Optional[BenchmarkDomain], Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """List controlled benchmark test cases with optional domain filter and pagination."""
    loader = BenchmarkDatasetLoader()
    domains = [domain] if domain else None
    cases = loader.get_cases(domains=domains)
    return cases[offset : offset + limit]


@router.post("/run", response_model=ExperimentRecord)
def start_evaluation_run(
    request: ExperimentRequest = Body(default_factory=ExperimentRequest),
    async_mode: Annotated[bool, Query()] = False,
    background_tasks: BackgroundTasks = None,  # type: ignore[assignment]
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Execute or schedule a multi-configuration benchmark evaluation experiment."""
    if async_mode and background_tasks is not None:
        loader = BenchmarkDatasetLoader()
        ds = loader.load_dataset()
        run = ExperimentRegistry.create_experiment_run(
            db=db,
            experiment_name=request.experiment_name or f"Async Benchmark ({len(request.configs)} configs)",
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
        background_tasks.add_task(_run_experiment_bg, run.id, request)
        rec = ExperimentRegistry.get_experiment(db, run.id)
        if rec is None:
            raise HTTPException(status_code=500, detail="Failed to initialize background experiment.")
        return rec

    return run_benchmark_experiment(db, request)


@router.get("/experiments", response_model=List[ExperimentRecord])
def list_experiments(
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """List persisted evaluation experiments ordered by recency."""
    return ExperimentRegistry.list_experiments(db, limit=limit, offset=offset)


@router.get("/experiments/{experiment_id}/status")
def get_experiment_status(
    experiment_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Check execution status and runtime errors of a persisted experiment."""
    rec = ExperimentRegistry.get_experiment(db, experiment_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")
    return {
        "experiment_id": rec.experiment_id,
        "status": rec.status,
        "runtime_ms": rec.runtime_ms,
        "configs_evaluated": rec.configs_evaluated,
        "execution_errors": rec.execution_errors,
    }


@router.get("/experiments/{experiment_id}", response_model=ExperimentRecord)
def get_experiment_details(
    experiment_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve complete experiment record including case-level breakdowns."""
    rec = ExperimentRegistry.get_experiment(db, experiment_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")
    return rec


@router.get("/experiments/{experiment_id}/metrics")
def get_experiment_aggregate_metrics(
    experiment_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve aggregate configuration metrics for a specific experiment."""
    rec = ExperimentRegistry.get_experiment(db, experiment_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")
    return rec.aggregate_metrics


@router.post("/experiments/{experiment_id}/repeat", response_model=ExperimentRecord)
def repeat_experiment(
    experiment_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Repeat a previously executed experiment using identical configuration and dataset parameters."""
    prev = ExperimentRegistry.get_experiment(db, experiment_id)
    if not prev:
        raise HTTPException(status_code=404, detail=f"Experiment '{experiment_id}' not found.")
    configs = [ArchitectureConfigId(c) for c in prev.configs_evaluated]
    raw_domains = prev.experiment_params.get("domains")
    domains = [BenchmarkDomain(d) for d in raw_domains] if raw_domains else None
    req = ExperimentRequest(
        dataset_id=prev.dataset_id,
        configs=configs,
        case_ids=prev.experiment_params.get("case_ids"),
        domains=domains,
        top_k=int(prev.retrieval_params.get("top_k", 3)),
        temperature=prev.temperature,
        model_name=prev.model_name,
        provider=prev.provider,
        prompt_version=prev.prompt_version,
        experiment_name=f"Repeat of {prev.experiment_name}",
    )
    return run_benchmark_experiment(db, req)


@router.post("/compare-configs", response_model=ExperimentRecord)
def compare_configurations(
    request: ExperimentRequest = Body(default_factory=ExperimentRequest),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Run and persist a four-configuration comparison across the benchmark dataset."""
    return run_benchmark_experiment(db, request)


@router.get("/compare-experiments")
def compare_experiments(
    exp_a: Annotated[str, Query()],
    exp_b: Annotated[str, Query()],
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Compare aggregate metrics between two persisted experiments."""
    rec_a = ExperimentRegistry.get_experiment(db, exp_a)
    rec_b = ExperimentRegistry.get_experiment(db, exp_b)
    if not rec_a or not rec_b:
        raise HTTPException(status_code=404, detail="One or both experiment IDs were not found.")
    return compare_two_experiments(rec_a, rec_b)


@router.post("/scenarios/run", response_model=List[ScenarioBenchmarkItem])
def run_scenario_benchmarks(
    configs: Optional[List[ArchitectureConfigId]] = Body(default=None),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Run the 9 controlled scenario stress-test benchmarks across selected configurations."""
    return run_controlled_scenario_benchmarks(configs=configs)


@router.post("/ablations/run", response_model=List[AblationComparisonItem])
def run_ablation_experiments(
    case_ids: Optional[List[str]] = Body(default=None),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Run controlled ablation studies isolating RAG, Knowledge Graph, and Critic contributions."""
    return run_ablation_studies(case_ids=case_ids)
