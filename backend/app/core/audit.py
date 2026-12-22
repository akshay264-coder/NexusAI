from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from backend.app.models.investigation import AuditLog, User

REDACTED_KEYS = {"password", "hashed_password", "api_key", "secret", "token", "access_token", "refresh_token"}


def _sanitize_details(details: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not details:
        return {}
    clean: Dict[str, Any] = {}
    for k, v in details.items():
        if str(k).lower() in REDACTED_KEYS or "api_key" in str(k).lower() or "password" in str(k).lower():
            clean[k] = "[REDACTED]"
        else:
            clean[k] = v
    return clean


def record_audit_event(
    db: Session,
    user: Optional[User],
    action: str,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    status: str = "success",
) -> Optional[AuditLog]:
    """Persist a structured governance audit event (never stores passwords or raw API keys)."""
    try:
        entry = AuditLog(
            actor_id=user.id if user is not None else None,
            actor_email=user.email if user is not None else None,
            actor_role=user.role if user is not None else None,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            details_json=_sanitize_details(details),
            status=status,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        return None
