import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.audit import record_audit_event
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.workspace import (
    ensure_demo_company,
    get_membership,
    slugify_company,
    verify_company_access,
)
from backend.app.models.investigation import (
    Company,
    CompanyFinancial,
    CompanyInventory,
    CompanyMembership,
    CompanySupplier,
    CompanySupplyLink,
    PdfExtractedSuggestion,
    User,
)
from backend.app.security.auth import UserRole, get_current_user

router = APIRouter(prefix="/companies", tags=["Company Workspaces"])


class CompanyCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    default_currency: str = Field(default="USD", min_length=3, max_length=8)


class CompanyMemberAddRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    role: str = Field(default="ANALYST", description="ADMIN | ANALYST | VIEWER")


class CloudConsentRequest(BaseModel):
    consent: bool


def _company_to_dict(db: Session, company: Company, user: User) -> Dict[str, Any]:
    membership = get_membership(db, company.id, user.id)
    effective_role = (
        membership.role
        if membership
        else (
            "ADMIN"
            if user.role == UserRole.ADMIN.value
            else ("VIEWER" if company.is_demo else None)
        )
    )
    return {
        "id": company.id,
        "name": company.name,
        "slug": company.slug,
        "is_demo": bool(company.is_demo),
        "default_currency": company.default_currency,
        "cloud_ai_consent": bool(company.cloud_ai_consent),
        "cloud_ai_consent_by": company.cloud_ai_consent_by,
        "cloud_ai_consent_at": company.cloud_ai_consent_at.isoformat() if company.cloud_ai_consent_at else None,
        "my_role": effective_role,
        "dataset_counts": {
            "suppliers": db.query(CompanySupplier).filter(CompanySupplier.company_id == company.id).count(),
            "inventory": db.query(CompanyInventory).filter(CompanyInventory.company_id == company.id).count(),
            "financials": db.query(CompanyFinancial).filter(CompanyFinancial.company_id == company.id).count(),
            "links": db.query(CompanySupplyLink).filter(CompanySupplyLink.company_id == company.id).count(),
            "pending_pdf_suggestions": (
                db.query(PdfExtractedSuggestion)
                .filter(
                    PdfExtractedSuggestion.company_id == company.id,
                    PdfExtractedSuggestion.status == "pending",
                )
                .count()
            ),
        },
        "created_by": company.created_by,
        "created_at": company.created_at.isoformat() if company.created_at else "",
    }


@router.get("")
def list_companies(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """List company workspaces accessible to the current user (plus Demo Apex when demo mode is enabled)."""
    if settings.NEXUS_DEMO_MODE:
        ensure_demo_company(db)

    if user.role == UserRole.ADMIN.value:
        rows = db.query(Company).order_by(Company.is_demo.desc(), Company.created_at.asc()).all()
    else:
        member_ids = [
            m.company_id
            for m in db.query(CompanyMembership).filter(CompanyMembership.user_id == user.id).all()
        ]
        all_rows = db.query(Company).order_by(Company.is_demo.desc(), Company.created_at.asc()).all()
        rows = [
            c
            for c in all_rows
            if (c.is_demo and settings.NEXUS_DEMO_MODE) or c.id in member_ids
        ]
    return [_company_to_dict(db, c, user) for c in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Create a new isolated real company workspace. Creator becomes workspace ADMIN."""
    clean_name = payload.name.strip()
    currency = payload.default_currency.strip().upper()
    if len(currency) != 3 or not currency.isalpha():
        raise HTTPException(status_code=422, detail="default_currency must be a 3-letter ISO currency code (e.g. USD, EUR, INR).")

    base_slug = slugify_company(clean_name)
    slug = base_slug
    counter = 2
    while db.query(Company).filter(Company.slug == slug).first() is not None:
        slug = f"{base_slug}-{counter}"
        counter += 1

    company_id = str(uuid.uuid4())
    company = Company(
        id=company_id,
        name=clean_name,
        slug=slug,
        is_demo=False,
        default_currency=currency,
        cloud_ai_consent=False,
        created_by=user.email,
    )
    db.add(company)
    db.flush()

    db.add(
        CompanyMembership(
            company_id=company.id,
            user_id=user.id,
            role=UserRole.ADMIN.value,
        )
    )
    db.commit()
    db.refresh(company)

    record_audit_event(
        db,
        user,
        action="company.created",
        target_type="company",
        target_id=company.id,
        details={"name": company.name, "currency": company.default_currency},
    )
    return _company_to_dict(db, company, user)


@router.get("/{company_id}")
def get_company(
    company_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    company = verify_company_access(db, user, company_id, require_write=False)
    return _company_to_dict(db, company, user)


@router.delete("/{company_id}")
def delete_company(
    company_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    company = verify_company_access(db, user, company_id, require_admin=True)
    if company.is_demo:
        raise HTTPException(status_code=400, detail="The built-in Demo workspace cannot be deleted.")
    name = company.name
    db.delete(company)
    db.commit()
    record_audit_event(
        db,
        user,
        action="company.deleted",
        target_type="company",
        target_id=company_id,
        details={"name": name},
    )
    return {"message": f"Deleted company workspace '{name}'.", "id": company_id}


@router.get("/{company_id}/members")
def list_company_members(
    company_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    company = verify_company_access(db, user, company_id, require_write=False)
    if company.is_demo:
        return []
    memberships = db.query(CompanyMembership).filter(CompanyMembership.company_id == company.id).all()
    out: List[Dict[str, Any]] = []
    for m in memberships:
        u = db.query(User).filter(User.id == m.user_id).first()
        if u:
            out.append(
                {
                    "id": m.id,
                    "user_id": u.id,
                    "email": u.email,
                    "full_name": u.full_name,
                    "role": m.role,
                    "created_at": m.created_at.isoformat() if m.created_at else "",
                }
            )
    return out


@router.post("/{company_id}/members")
def add_company_member(
    company_id: str,
    payload: CompanyMemberAddRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    company = verify_company_access(db, user, company_id, require_admin=True)
    if company.is_demo:
        raise HTTPException(status_code=400, detail="Cannot manage memberships on the built-in Demo workspace.")

    role = payload.role.strip().upper()
    if role not in (UserRole.ADMIN.value, UserRole.ANALYST.value, UserRole.VIEWER.value):
        raise HTTPException(status_code=422, detail="Role must be ADMIN, ANALYST, or VIEWER.")

    target_user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not target_user:
        raise HTTPException(status_code=404, detail=f"User '{payload.email}' not found.")

    existing = get_membership(db, company.id, target_user.id)
    if existing:
        existing.role = role
        db.commit()
        membership = existing
    else:
        membership = CompanyMembership(company_id=company.id, user_id=target_user.id, role=role)
        db.add(membership)
        db.commit()
        db.refresh(membership)

    record_audit_event(
        db,
        user,
        action="company.member_updated",
        target_type="company",
        target_id=company.id,
        details={"member_email": target_user.email, "role": role},
    )
    return {
        "id": membership.id,
        "company_id": company.id,
        "user_id": target_user.id,
        "email": target_user.email,
        "role": membership.role,
    }


@router.post("/{company_id}/cloud-consent")
def set_company_cloud_consent(
    company_id: str,
    payload: CloudConsentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Grant or revoke explicit consent to send this company's data to a cloud LLM provider."""
    company = verify_company_access(db, user, company_id, require_admin=True)
    company.cloud_ai_consent = bool(payload.consent)
    company.cloud_ai_consent_by = user.email if payload.consent else None
    company.cloud_ai_consent_at = datetime.now(timezone.utc) if payload.consent else None
    db.commit()
    db.refresh(company)

    record_audit_event(
        db,
        user,
        action="company.cloud_consent_updated",
        target_type="company",
        target_id=company.id,
        details={"consent": company.cloud_ai_consent},
    )
    return _company_to_dict(db, company, user)
