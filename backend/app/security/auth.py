import uuid
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Callable, Optional
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
import jwt
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.investigation import RevokedToken, User

_ph = PasswordHasher()  # Argon2id default in argon2-cffi


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"


ROLE_PERMISSIONS = {
    UserRole.ADMIN.value: [
        "investigations:read",
        "investigations:write",
        "analytics:read",
        "scenarios:run",
        "documents:upload",
        "documents:delete",
        "graph:read",
        "graph:modify",
        "evaluation:run",
        "settings:manage",
        "users:manage",
    ],
    UserRole.ANALYST.value: [
        "investigations:read",
        "investigations:write",
        "analytics:read",
        "scenarios:run",
        "documents:upload",
        "graph:read",
        "evaluation:run",
    ],
    UserRole.VIEWER.value: [
        "investigations:read",
        "analytics:read",
        "graph:read",
    ],
}


def hash_password(plain_password: str) -> str:
    return _ph.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return _ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, Exception):
        return False


def create_access_token(user: User, expires_minutes: Optional[int] = None) -> tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jti = str(uuid.uuid4())
    payload = {
        "sub": user.id,
        "email": user.email,
        "role": user.role,
        "type": "access",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
    return token, jti, exp


def create_refresh_token(user: User, expires_days: Optional[int] = None) -> tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(days=expires_days or settings.REFRESH_TOKEN_EXPIRE_DAYS)
    jti = str(uuid.uuid4())
    payload = {
        "sub": user.id,
        "role": user.role,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
    return token, jti, exp


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired.")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.")


def is_token_revoked(db: Session, jti: str) -> bool:
    return db.query(RevokedToken).filter(RevokedToken.jti == jti).first() is not None


def revoke_token_jti(db: Session, jti: str, token_type: str, exp_ts: int) -> None:
    if not jti or is_token_revoked(db, jti):
        return
    db.add(
        RevokedToken(
            jti=jti,
            token_type=token_type,
            expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
        )
    )
    db.commit()


def _extract_bearer_or_cookie(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    cookie_token = request.cookies.get("nexus_access_token")
    if cookie_token:
        return cookie_token.strip()
    return None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _extract_bearer_or_cookie(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required.",
        )

    payload = decode_token(token)
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token type.")

    jti = payload.get("jti", "")
    if is_token_revoked(db, jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked.")

    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or missing.")

    request.state.user_id = user.id
    request.state.user_role = user.role
    return user


def require_roles(*allowed_roles: UserRole) -> Callable:
    allowed = {r.value for r in allowed_roles}

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' lacks permission. Required: {sorted(allowed)}",
            )
        return user

    return _checker
