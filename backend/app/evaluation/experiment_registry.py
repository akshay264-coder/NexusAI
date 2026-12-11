from datetime import datetime, timezone
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.evaluation.models import (
    AggregateMetrics,
    CaseScoreBreakdown,
    ExperimentRecord,
)
from backend.app.models.investigation import ExperimentCaseResult, ExperimentRun


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ExperimentRegistry:
    """Persistent SQLAlchemy registry for evaluation experiments and case breakdowns."""

    @staticmethod
    def create_experiment_run(
        db: Session,
        experiment_name: str,
        dataset_id: str,
        dataset_version: str,
        configs: List[str],
        model_name: str,
        provider: str,
        prompt_version: str,
        temperature: float,
        retrieval_params: Dict,
        experiment_params: Dict,
    ) -> ExperimentRun:
        run = ExperimentRun(
            experiment_name=experiment_name,
            status="RUNNING",
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            configs_evaluated=configs,
            model_name=model_name,
            provider=provider,
            prompt_version=prompt_version,
            temperature=temperature,
            retrieval_params=retrieval_params,
            experiment_params=experiment_params,
            aggregate_metrics={},
            execution_errors=[],
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    @staticmethod
    def finalize_experiment_run(
        db: Session,
        experiment_id: str,
        status: str,
        aggregate_metrics: Dict[str, AggregateMetrics],
        case_results: List[CaseScoreBreakdown],
        runtime_ms: float,
        execution_errors: List[str],
    ) -> ExperimentRecord:
        run = db.query(ExperimentRun).filter(ExperimentRun.id == experiment_id).first()
        if not run:
            raise ValueError(f"Experiment '{experiment_id}' not found.")

        run.status = status
        run.aggregate_metrics = {k: v.model_dump() for k, v in aggregate_metrics.items()}
        run.runtime_ms = runtime_ms
        run.execution_errors = execution_errors
        run.completed_at = _utc_now()

        for cr in case_results:
            db.add(
                ExperimentCaseResult(
                    experiment_id=run.id,
                    case_id=cr.case_id,
                    domain=cr.domain.value,
                    config_id=cr.config_id,
                    status=cr.status,
                    overall_case_score=cr.overall_case_score,
                    latency_ms=cr.latency_ms,
                    score_payload=cr.model_dump(),
                )
            )
        db.commit()
        db.refresh(run)
        return ExperimentRegistry._to_record(run, include_cases=True)

    @staticmethod
    def list_experiments(db: Session, limit: int = 50, offset: int = 0) -> List[ExperimentRecord]:
        runs = (
            db.query(ExperimentRun)
            .order_by(ExperimentRun.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return [ExperimentRegistry._to_record(r, include_cases=False) for r in runs]

    @staticmethod
    def get_experiment(db: Session, experiment_id: str) -> Optional[ExperimentRecord]:
        run = db.query(ExperimentRun).filter(ExperimentRun.id == experiment_id).first()
        if not run:
            return None
        return ExperimentRegistry._to_record(run, include_cases=True)

    @staticmethod
    def _to_record(run: ExperimentRun, include_cases: bool = True) -> ExperimentRecord:
        agg = {
            k: AggregateMetrics.model_validate(v)
            for k, v in (run.aggregate_metrics or {}).items()
        }
        cases: List[CaseScoreBreakdown] = []
        if include_cases:
            for c in run.case_results:
                cases.append(CaseScoreBreakdown.model_validate(c.score_payload))

        return ExperimentRecord(
            experiment_id=run.id,
            experiment_name=run.experiment_name,
            status=run.status,
            created_at=run.created_at.isoformat() if run.created_at else "",
            completed_at=run.completed_at.isoformat() if run.completed_at else None,
            benchmark_version=run.benchmark_version,
            dataset_id=run.dataset_id,
            dataset_version=run.dataset_version,
            configs_evaluated=list(run.configs_evaluated or []),
            model_name=run.model_name,
            provider=run.provider,
            prompt_version=run.prompt_version,
            temperature=run.temperature,
            retrieval_params=dict(run.retrieval_params or {}),
            experiment_params=dict(run.experiment_params or {}),
            aggregate_metrics=agg,
            case_results=cases,
            runtime_ms=run.runtime_ms or 0.0,
            execution_errors=list(run.execution_errors or []),
        )
