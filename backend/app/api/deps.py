from typing import Generator, Optional
from datetime import datetime, timezone
import hashlib
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.user import User
from app.models.api_key import ApiKey
from app.core.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

def get_current_user(
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key")
) -> User:
    """
    Validate access credentials and return current active user.
    Seamlessly supports both Bearer JWT tokens and developer API Keys ('fg_live_...').
    """
    # 1. Check for API Key in X-API-Key header OR Bearer token starting with 'fg_'
    raw_api_key = x_api_key
    if not raw_api_key and token and token.startswith("fg_"):
        raw_api_key = token

    if raw_api_key:
        key_hash = hashlib.sha256(raw_api_key.encode("utf-8")).hexdigest()
        api_key = db.query(ApiKey).filter(ApiKey.key_hash == key_hash).first()
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid developer API key provided",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not api_key.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This developer API key has been revoked or deactivated",
            )
        now = datetime.utcnow()
        if api_key.expires_at:
            exp = api_key.expires_at.replace(tzinfo=None) if hasattr(api_key.expires_at, "tzinfo") and api_key.expires_at.tzinfo else api_key.expires_at
            if exp < now:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="This developer API key has expired",
                )
        
        # Track usage
        api_key.last_used_at = now
        api_key.requests_count += 1
        db.commit()

        user = api_key.user
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account associated with this API key is inactive",
            )
        setattr(user, "_api_key_scopes", api_key.scopes_list)
        return user

    # 2. Enforce strict Bearer JWT authentication (no unauthenticated admin fallback)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Process standard JWT token
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id: str = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )
    return user

def require_role(allowed_roles: list[str]):
    """Role-based access control dependency."""
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Requires one of {allowed_roles} role(s)",
            )
        return current_user
    return role_checker


def require_write_access(current_user: User = Depends(get_current_user)) -> User:
    """Enforces that read-only Auditors cannot perform state-mutating operations."""
    if current_user.role == "Auditor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Auditor role is restricted to read-only oversight and export operations.",
        )
    return current_user


def require_api_scope(required_scope: str):
    """Validates that an API key possesses the required scope (or 'all')."""
    def scope_checker(current_user: User = Depends(get_current_user)) -> User:
        scopes = getattr(current_user, "_api_key_scopes", None)
        if scopes is not None:
            if "all" not in scopes and required_scope not in scopes:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"API key lacks required scope: '{required_scope}'",
                )
        return current_user
    return scope_checker
