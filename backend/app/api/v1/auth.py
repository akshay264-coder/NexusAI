import secrets
from typing import Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.audit import record_audit_event
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.investigation import User
from backend.app.security.auth import (
    ROLE_PERMISSIONS,
    UserRole,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    is_token_revoked,
    require_roles,
    revoke_token_jti,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])


class UserRegisterRequest(BaseModel):
    email: str = Field(min_length=4, max_length=255)
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    # Optional role: only honored for bootstrap (first user) or ANALYST/VIEWER selection; never self-elevates to ADMIN after bootstrap
    requested_role: UserRole = UserRole.ANALYST


class UserLoginRequest(BaseModel):
    email: str
    password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = None


class RoleUpdateRequest(BaseModel):
    role: UserRole


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: dict


def _active_admin_count(db: Session) -> int:
    return (
        db.query(User)
        .filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
        .count()
    )


def _issue_auth_response(user: User, response: Response) -> AuthTokenResponse:
    access_tok, _, _ = create_access_token(user)
    refresh_tok, _, _ = create_refresh_token(user)

    response.set_cookie(
        key="nexus_access_token",
        value=access_tok,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    response.set_cookie(
        key="nexus_refresh_token",
        value=refresh_tok,
        httponly=True,
        samesite="lax",
        secure=settings.COOKIE_SECURE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )

    return AuthTokenResponse(
        access_token=access_tok,
        refresh_token=refresh_tok,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "permissions": ROLE_PERMISSIONS.get(user.role, []),
        },
    )


@router.get("/bootstrap-status")
def get_bootstrap_status(db: Session = Depends(get_db)):
    """Report whether the system awaits first-time administrator registration and if demo login is enabled."""
    return {
        "needs_bootstrap": db.query(User).count() == 0,
        "demo_login_enabled": bool(settings.NEXUS_DEMO_MODE),
    }


@router.post("/demo-login", response_model=AuthTokenResponse)
def demo_login(
    response: Response,
    db: Session = Depends(get_db),
):
    """Issue a non-admin ANALYST demo session strictly when NEXUS_DEMO_MODE is enabled."""
    if not settings.NEXUS_DEMO_MODE:
        raise HTTPException(
            status_code=403,
            detail="Demo account login is disabled when NEXUS_DEMO_MODE is false.",
        )

    demo_email = "demo@nexusai.local"
    user = db.query(User).filter(User.email == demo_email).first()
    if not user:
        user = User(
            email=demo_email,
            full_name="Demo Analyst",
            hashed_password=hash_password(secrets.token_urlsafe(32)),
            role=UserRole.ANALYST.value,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    elif not user.is_active:
        raise HTTPException(status_code=403, detail="Demo account is disabled.")

    return _issue_auth_response(user, response)


@router.post("/register", status_code=201)
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    """Register a user with Argon2id password hashing and mass-assignment protection."""
    norm_email = payload.email.strip().lower()
    if "@" not in norm_email:
        raise HTTPException(status_code=422, detail="Invalid email address format.")

    existing = db.query(User).filter(User.email == norm_email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email address already registered.")

    # Bootstrap guard: first user may initialize as ADMIN; subsequent self-registrations cannot assign ADMIN
    total_users = db.query(User).count()
    if total_users == 0:
        assigned_role = payload.requested_role.value
    elif payload.requested_role == UserRole.ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Self-registration with ADMIN role is forbidden once an administrator exists.",
        )
    else:
        assigned_role = payload.requested_role.value

    user = User(
        email=norm_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=assigned_role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "permissions": ROLE_PERMISSIONS.get(user.role, []),
    }


@router.post("/login", response_model=AuthTokenResponse)
def login_user(
    payload: UserLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate user with Argon2id and issue short-lived access + refresh JWT tokens."""
    norm_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == norm_email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is disabled.")

    return _issue_auth_response(user, response)


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest = Body(default_factory=RefreshTokenRequest),
    db: Session = Depends(get_db),
):
    """Validate refresh token, revoke old refresh token (rotation), and issue new short-lived tokens."""
    raw_refresh = payload.refresh_token or request.cookies.get("nexus_refresh_token")
    if not raw_refresh:
        raise HTTPException(status_code=401, detail="Refresh token required.")

    claims = decode_token(raw_refresh)
    if claims.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token type.")

    jti = claims.get("jti", "")
    if is_token_revoked(db, jti):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked.")

    user = db.query(User).filter(User.id == claims.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive.")

    # Rotate refresh token
    revoke_token_jti(db, jti, "refresh", int(claims["exp"]))

    return _issue_auth_response(user, response)


@router.post("/logout")
def logout_user(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest = Body(default_factory=RefreshTokenRequest),
    db: Session = Depends(get_db),
):
    """Revoke active access and refresh tokens and clear auth cookies."""
    auth_header = request.headers.get("Authorization")
    access_tok = None
    if auth_header and auth_header.lower().startswith("bearer "):
        access_tok = auth_header.split(" ", 1)[1].strip()
    elif request.cookies.get("nexus_access_token"):
        access_tok = request.cookies.get("nexus_access_token")

    if access_tok:
        try:
            claims = decode_token(access_tok)
            revoke_token_jti(db, claims.get("jti", ""), "access", int(claims["exp"]))
        except HTTPException:
            pass

    refresh_tok = payload.refresh_token or request.cookies.get("nexus_refresh_token")
    if refresh_tok:
        try:
            claims = decode_token(refresh_tok)
            revoke_token_jti(db, claims.get("jti", ""), "refresh", int(claims["exp"]))
        except HTTPException:
            pass

    response.delete_cookie("nexus_access_token")
    response.delete_cookie("nexus_refresh_token")
    return {"message": "Logged out successfully; tokens revoked."}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    """Return authenticated user profile and RBAC permissions."""
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "permissions": ROLE_PERMISSIONS.get(user.role, []),
    }


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    """ADMIN-only endpoint to update a user's RBAC role with self/last-admin guardrails and audit logging."""
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    new_role = payload.role.value
    if target.id == admin.id and new_role != UserRole.ADMIN.value:
        raise HTTPException(status_code=400, detail="You cannot demote your own ADMIN role.")

    if (
        target.role == UserRole.ADMIN.value
        and bool(target.is_active)
        and new_role != UserRole.ADMIN.value
        and _active_admin_count(db) <= 1
    ):
        raise HTTPException(
            status_code=400,
            detail="Cannot demote or deactivate the last remaining active ADMIN account.",
        )

    prev_role = target.role
    target.role = new_role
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
            "previous": {"role": prev_role},
            "updated": {"role": target.role},
        },
    )
    return {"id": target.id, "email": target.email, "role": target.role}
