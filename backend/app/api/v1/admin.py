import csv
import io
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.app.core.audit import record_audit_event
from backend.app.core.database import get_db
from backend.app.models.investigation import AuditLog, User
from backend.app.security.auth import UserRole, hash_password, require_roles

router = APIRouter(prefix="/admin", tags=["Admin Governance & Audit"])


class AdminCreateUserRequest(BaseModel):
    email: str = Field(min_length=4, max_length=255)
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.ANALYST


class AdminUpdateUserRequest(BaseModel):
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class AdminResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


def _user_to_dict(u: User) -> Dict[str, Any]:
    return {
        "id": u.id,
        "name": u.full_name,
        "full_name": u.full_name,
        "email": u.email,
        "role": u.role,
        "is_active": bool(u.is_active),
        "created_at": u.created_at.isoformat() if u.created_at else "",
    }


def _audit_to_dict(a: AuditLog) -> Dict[str, Any]:
    return {
        "id": a.id,
        "timestamp": a.timestamp.isoformat() if a.timestamp else "",
        "actor_id": a.actor_id,
        "actor_email": a.actor_email,
        "actor_role": a.actor_role,
        "action": a.action,
        "target_type": a.target_type,
        "target_id": a.target_id,
        "details_json": a.details_json or {},
        "status": a.status,
    }


def _neutralize_csv_cell(val: Any) -> str:
    if val is None:
        return ""
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


def _active_admin_count(db: Session) -> int:
    return (
        db.query(User)
        .filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
        .count()
    )


def _remove_file_quietly(path: str) -> None:
    try:
        if os.path.exists(path):
            os.unlink(path)
    except OSError:
        pass


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> List[Dict[str, Any]]:
    """ADMIN-only: List all workspace users (never returns password hashes)."""
    rows = db.query(User).order_by(User.created_at.desc()).all()
    return [_user_to_dict(u) for u in rows]


@router.post("/users", status_code=201)
def create_user(
    payload: AdminCreateUserRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> Dict[str, Any]:
    """ADMIN-only: Create a new ADMIN, ANALYST, or VIEWER account."""
    norm_email = payload.email.strip().lower()
    if "@" not in norm_email:
        raise HTTPException(status_code=422, detail="Invalid email address format.")
    if db.query(User).filter(User.email == norm_email).first():
        raise HTTPException(status_code=409, detail="Email address already registered.")

    user = User(
        email=norm_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role.value,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit_event(
        db,
        admin,
        action="user.created",
        target_type="user",
        target_id=user.id,
        details={"email": user.email, "role": user.role},
    )
    return _user_to_dict(user)


@router.patch("/users/{user_id}")
def update_user(
    user_id: str,
    payload: AdminUpdateUserRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> Dict[str, Any]:
    """ADMIN-only: Update a user's role or active status with self/last-admin guardrails."""
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    new_role = payload.role.value if payload.role is not None else target.role
    new_active = payload.is_active if payload.is_active is not None else bool(target.is_active)

    if target.id == admin.id:
        if not new_active:
            raise HTTPException(status_code=400, detail="You cannot deactivate your own active ADMIN account.")
        if new_role != UserRole.ADMIN.value:
            raise HTTPException(status_code=400, detail="You cannot demote your own ADMIN role.")

    if target.role == UserRole.ADMIN.value and bool(target.is_active):
        if (not new_active or new_role != UserRole.ADMIN.value) and _active_admin_count(db) <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot demote or deactivate the last remaining active ADMIN account.",
            )

    prev = {"role": target.role, "is_active": bool(target.is_active)}
    target.role = new_role
    target.is_active = new_active
    db.commit()
    db.refresh(target)

    record_audit_event(
        db,
        admin,
        action="user.updated",
        target_type="user",
        target_id=target.id,
        details={
            "email": target.email,
            "previous": prev,
            "updated": {"role": target.role, "is_active": bool(target.is_active)},
        },
    )
    return _user_to_dict(target)


@router.post("/users/{user_id}/reset-password")
def reset_user_password(
    user_id: str,
    payload: AdminResetPasswordRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
) -> Dict[str, Any]:
    """ADMIN-only: Reset a user's password (minimum 8 characters)."""
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    target.hashed_password = hash_password(payload.new_password)
    db.commit()

    record_audit_event(
        db,
        admin,
        action="user.password_reset",
        target_type="user",
        target_id=target.id,
        details={"email": target.email},
    )
    return {"message": f"Password reset successfully for {target.email}.", "id": target.id}


@router.get("/audit-logs")
def list_audit_logs(
    q: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> List[Dict[str, Any]]:
    """ADMIN-only: Searchable, newest-first governance audit log."""
    query = db.query(AuditLog)
    if action and action.strip():
        query = query.filter(AuditLog.action == action.strip())
    if q and q.strip():
        needle = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(func.coalesce(AuditLog.actor_email, "")).like(needle),
                func.lower(AuditLog.action).like(needle),
                func.lower(func.coalesce(AuditLog.target_type, "")).like(needle),
                func.lower(func.coalesce(AuditLog.target_id, "")).like(needle),
            )
        )
    rows = query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
    return [_audit_to_dict(a) for a in rows]


@router.get("/audit-logs/export")
def export_audit_logs_csv(
    q: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
):
    """ADMIN-only: Formula-safe CSV export of audit logs."""
    rows = list_audit_logs(q=q, action=action, limit=500, db=db, _=admin)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(["Timestamp", "Actor Email", "Actor Role", "Action", "Target Type", "Target ID", "Status", "Details"])
    for r in rows:
        writer.writerow(
            [
                _neutralize_csv_cell(r["timestamp"]),
                _neutralize_csv_cell(r["actor_email"]),
                _neutralize_csv_cell(r["actor_role"]),
                _neutralize_csv_cell(r["action"]),
                _neutralize_csv_cell(r["target_type"]),
                _neutralize_csv_cell(r["target_id"]),
                _neutralize_csv_cell(r["status"]),
                _neutralize_csv_cell(json.dumps(r["details_json"])),
            ]
        )
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return Response(
        content=buf.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="nexusai-audit-logs-{ts}.csv"'},
    )


@router.get("/backup/status")
def get_backup_status(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> Dict[str, Any]:
    """ADMIN-only: Report database dialect and SQLite file size for backup UI."""
    bind = db.get_bind()
    dialect = bind.dialect.name
    db_path = bind.url.database if dialect == "sqlite" else None
    size_bytes: Optional[int] = None
    if db_path and db_path != ":memory:" and Path(db_path).exists():
        size_bytes = Path(db_path).stat().st_size
    return {
        "dialect": dialect,
        "sqlite_backup_supported": dialect == "sqlite" and bool(db_path and db_path != ":memory:"),
        "size_bytes": size_bytes,
    }


@router.get("/backup/sqlite")
def download_sqlite_backup(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
):
    """ADMIN-only: Stream a consistent hot SQLite backup snapshot via sqlite3.Connection.backup()."""
    bind = db.get_bind()
    if bind.dialect.name != "sqlite":
        raise HTTPException(
            status_code=400,
            detail="Hot SQLite backup is only available on SQLite databases. Use pg_dump for PostgreSQL deployments.",
        )
    db_path = bind.url.database
    if not db_path or db_path == ":memory:" or not Path(db_path).exists():
        raise HTTPException(
            status_code=400,
            detail="In-memory or missing SQLite database file cannot be backed up via file snapshot.",
        )

    fd, tmp_path = tempfile.mkstemp(prefix="nexusai-backup-", suffix=".db")
    os.close(fd)
    try:
        src_conn = sqlite3.connect(db_path)
        dst_conn = sqlite3.connect(tmp_path)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()
    except Exception as exc:
        _remove_file_quietly(tmp_path)
        raise HTTPException(status_code=500, detail=f"Failed to create SQLite backup: {exc}")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"nexusai-backup-{ts}.db"
    record_audit_event(
        db,
        admin,
        action="backup.downloaded",
        target_type="database",
        target_id=filename,
        details={"dialect": "sqlite", "size_bytes": Path(tmp_path).stat().st_size},
    )
    background_tasks.add_task(_remove_file_quietly, tmp_path)
    return FileResponse(
        path=tmp_path,
        media_type="application/x-sqlite3",
        filename=filename,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
