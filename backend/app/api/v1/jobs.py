from typing import Annotated, Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.investigation import BackgroundJob, User
from backend.app.security.auth import UserRole, require_roles
from backend.app.services.jobs import BackgroundJobManager

router = APIRouter(prefix="/jobs", tags=["Background Jobs"])


def _serialize_job(j: BackgroundJob) -> Dict[str, Any]:
    return {
        "job_id": j.id,
        "job_type": j.job_type,
        "target_id": j.target_id,
        "idempotency_key": j.idempotency_key,
        "status": j.status,
        "retry_count": j.retry_count,
        "error_message": j.error_message,
        "result_summary": j.result_summary,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }


@router.get("")
def list_background_jobs(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
) -> List[Dict[str, Any]]:
    return [_serialize_job(j) for j in BackgroundJobManager.list_jobs(db, limit=limit)]


@router.get("/{job_id}")
def get_background_job(
    job_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
) -> Dict[str, Any]:
    job = BackgroundJobManager.get_job(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Background job not found.")
    return _serialize_job(job)


@router.post("/{job_id}/cancel")
def cancel_background_job(
    job_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> Dict[str, Any]:
    job = BackgroundJobManager.cancel_job(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Background job not found.")
    return _serialize_job(job)
