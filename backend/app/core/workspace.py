import re
from typing import Optional

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.investigation import (
    Company,
    CompanyMembership,
    DocumentRecord,
    Investigation,
    ScenarioSnapshot,
    SynthesisRun,
    UploadedDataSource,
    User,
)
from backend.app.security.auth import UserRole, get_current_user

DEMO_COMPANY_ID = "demo-apex"
DEMO_COMPANY_NAME = "Demo — Apex Global Technologies"
DEMO_COMPANY_SLUG = "demo-apex"


def slugify_company(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")[:80]
    return base or "company"


def ensure_demo_company(db: Session) -> Optional[Company]:
    """Idempotently ensure the Demo (Apex) workspace exists when NEXUS_DEMO_MODE=true."""
    if not settings.NEXUS_DEMO_MODE:
        return None
    demo = db.query(Company).filter(Company.id == DEMO_COMPANY_ID).first()
    if not demo:
        demo = Company(
            id=DEMO_COMPANY_ID,
            name=DEMO_COMPANY_NAME,
            slug=DEMO_COMPANY_SLUG,
            is_demo=True,
            default_currency="USD",
            cloud_ai_consent=False,
            created_by="system-demo-seed",
        )
        db.add(demo)
        db.commit()
        db.refresh(demo)

    # Backfill legacy NULL company_id rows into demo-apex once so Demo Mode keeps working
    updated = False
    for model in (Investigation, DocumentRecord, UploadedDataSource, SynthesisRun, ScenarioSnapshot):
        rows = db.query(model).filter(model.company_id.is_(None)).all()
        if rows:
            for r in rows:
                r.company_id = DEMO_COMPANY_ID
            updated = True
    if updated:
        db.commit()
    return demo


def resolve_requested_company_id(request: Request, company_id_query: Optional[str] = None) -> Optional[str]:
    hdr = request.headers.get("X-Company-Id")
    if hdr and hdr.strip():
        return hdr.strip()
    if company_id_query and company_id_query.strip():
        return company_id_query.strip()
    return None


def get_membership(db: Session, company_id: str, user_id: str) -> Optional[CompanyMembership]:
    return (
        db.query(CompanyMembership)
        .filter(
            CompanyMembership.company_id == company_id,
            CompanyMembership.user_id == user_id,
        )
        .first()
    )


def verify_company_access(
    db: Session,
    user: User,
    company_id: str,
    require_write: bool = False,
    require_admin: bool = False,
) -> Company:
    """Enforce server-side multi-tenant access control for a specific company workspace."""
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Company workspace '{company_id}' not found.")

    if company.is_demo:
        if not settings.NEXUS_DEMO_MODE:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Demo workspace is disabled.")
        if require_admin and user.role != UserRole.ADMIN.value:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="ADMIN role required for demo workspace management.")
        if require_write and user.role not in (UserRole.ADMIN.value, UserRole.ANALYST.value):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Write access requires ADMIN or ANALYST role.")
        return company

    # Real company workspace: strict isolation!
    membership = get_membership(db, company.id, user.id)
    if not membership:
        if user.role == UserRole.ADMIN.value:
            return company
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this company workspace.",
        )

    if require_admin and membership.role != UserRole.ADMIN.value and user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Workspace ADMIN role required for this action.",
        )
    if require_write and membership.role not in (UserRole.ADMIN.value, UserRole.ANALYST.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Workspace ANALYST or ADMIN role required for this action.",
        )
    return company


def get_active_company(
    request: Request,
    company_id: Optional[str] = Query(default=None, alias="company_id"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Company:
    """Resolve active company workspace from X-Company-Id header or ?company_id= query param.

    If omitted and NEXUS_DEMO_MODE=true, defaults to demo-apex for backwards compatibility.
    If omitted and demo mode is off, rejects with 400.
    """
    requested = resolve_requested_company_id(request, company_id)
    if not requested:
        demo = ensure_demo_company(db)
        if demo:
            return demo
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Company-Id header or company_id query parameter is required.",
        )
    return verify_company_access(db, user, requested, require_write=False)


def get_active_company_for_write(
    request: Request,
    company_id: Optional[str] = Query(default=None, alias="company_id"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Company:
    """Resolve active company workspace and enforce write permission inside that workspace."""
    requested = resolve_requested_company_id(request, company_id)
    if not requested:
        demo = ensure_demo_company(db)
        if demo:
            return verify_company_access(db, user, demo.id, require_write=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Company-Id header or company_id query parameter is required.",
        )
    return verify_company_access(db, user, requested, require_write=True)


def get_active_company_for_admin(
    request: Request,
    company_id: Optional[str] = Query(default=None, alias="company_id"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Company:
    """Resolve active company workspace and enforce ADMIN permission inside that workspace."""
    requested = resolve_requested_company_id(request, company_id)
    if not requested:
        demo = ensure_demo_company(db)
        if demo:
            return verify_company_access(db, user, demo.id, require_admin=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Company-Id header or company_id query parameter is required.",
        )
    return verify_company_access(db, user, requested, require_admin=True)
