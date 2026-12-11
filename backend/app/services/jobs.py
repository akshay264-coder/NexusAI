from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.models.investigation import BackgroundJob


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BackgroundJobManager:
    """Persistent database-backed job manager with idempotency, retry tracking, and cancellation."""

    @staticmethod
    def enqueue_or_get(
        db: Session,
        job_type: str,
        target_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        created_by: Optional[str] = None,
        max_retries: int = 2,
    ) -> tuple[BackgroundJob, bool]:
        """Create a QUEUED job, or return an existing active job if idempotency_key matches."""
        if idempotency_key:
            existing = (
                db.query(BackgroundJob)
                .filter(
                    BackgroundJob.idempotency_key == idempotency_key,
                    BackgroundJob.status.in_(["QUEUED", "RUNNING"]),
                )
                .first()
            )
            if existing:
                return existing, False

        job = BackgroundJob(
            job_type=job_type,
            target_id=target_id,
            idempotency_key=idempotency_key,
            status="QUEUED",
            max_retries=max_retries,
            created_by=created_by,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job, True

    @staticmethod
    def mark_running(db: Session, job_id: str) -> None:
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if job and job.status != "CANCELLED":
            job.status = "RUNNING"
            job.started_at = _utc_now()
            db.commit()

    @staticmethod
    def mark_completed(db: Session, job_id: str, result_summary: Optional[Dict[str, Any]] = None) -> None:
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if job:
            job.status = "COMPLETED"
            job.result_summary = result_summary or {}
            job.completed_at = _utc_now()
            db.commit()

    @staticmethod
    def mark_failed(db: Session, job_id: str, error_message: str) -> None:
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if job:
            job.status = "FAILED"
            job.error_message = error_message[:2000]
            job.completed_at = _utc_now()
            db.commit()

    @staticmethod
    def cancel_job(db: Session, job_id: str) -> Optional[BackgroundJob]:
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if not job:
            return None
        if job.status in {"QUEUED", "RUNNING"}:
            job.status = "CANCELLED"
            job.completed_at = _utc_now()
            db.commit()
            db.refresh(job)
        return job

    @staticmethod
    def list_jobs(db: Session, limit: int = 50) -> List[BackgroundJob]:
        return db.query(BackgroundJob).order_by(BackgroundJob.created_at.desc()).limit(limit).all()

    @staticmethod
    def get_job(db: Session, job_id: str) -> Optional[BackgroundJob]:
        return db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
