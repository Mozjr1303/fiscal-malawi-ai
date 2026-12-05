import json
from datetime import datetime, timedelta, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.user import User
from app.models.api_key import ApiKey, generate_api_key_credentials
from app.models.audit_log import AuditLog
from app.schemas.api_key import ApiKeyCreate, ApiKeyOut, ApiKeyCreateResponse
from app.api.deps import get_current_user

router = APIRouter(prefix="/api-keys", tags=["Developer & API Keys"])

@router.get("", response_model=List[ApiKeyOut])
def list_api_keys(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieve all active and revoked API keys created by the current user."""
    keys = db.query(ApiKey).filter(ApiKey.user_id == current_user.id).order_by(ApiKey.created_at.desc()).all()
    out = []
    for k in keys:
        out.append(ApiKeyOut(
            id=k.id,
            name=k.name,
            key_prefix=k.key_prefix,
            scopes=k.scopes_list,
            is_active=k.is_active,
            created_at=k.created_at,
            expires_at=k.expires_at,
            last_used_at=k.last_used_at,
            requests_count=k.requests_count
        ))
    return out

@router.post("", response_model=ApiKeyCreateResponse, status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: ApiKeyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generate a new developer API key with custom name and scopes.
    Returns the secret key token once. Store it securely in your project's .env or secret store.
    """
    raw_key, display_prefix, key_hash = generate_api_key_credentials(prefix="fg_live_")
    
    expires_at = None
    if payload.expires_in_days:
        expires_at = datetime.utcnow() + timedelta(days=payload.expires_in_days)

    api_key = ApiKey(
        user_id=current_user.id,
        name=payload.name.strip(),
        key_prefix=display_prefix,
        key_hash=key_hash,
        scopes=json.dumps(payload.scopes or ["all"]),
        is_active=True,
        expires_at=expires_at
    )
    db.add(api_key)
    db.flush()

    # Record audit log
    audit = AuditLog(
        actor_id=current_user.id,
        action="API_KEY_CREATED",
        entity_type="ApiKey",
        entity_id=api_key.id,
        metadata_json=json.dumps({"name": api_key.name, "prefix": api_key.key_prefix})
    )
    db.add(audit)
    db.commit()

    key_out = ApiKeyOut(
        id=api_key.id,
        name=api_key.name,
        key_prefix=api_key.key_prefix,
        scopes=api_key.scopes_list,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
        expires_at=api_key.expires_at,
        last_used_at=api_key.last_used_at,
        requests_count=api_key.requests_count
    )

    return ApiKeyCreateResponse(
        key_details=key_out,
        secret_key=raw_key
    )

@router.delete("/{key_id}")
def delete_api_key(
    key_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Permanently revoke and delete an API key."""
    api_key = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == current_user.id).first()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    audit = AuditLog(
        actor_id=current_user.id,
        action="API_KEY_DELETED",
        entity_type="ApiKey",
        entity_id=api_key.id,
        metadata_json=json.dumps({"name": api_key.name, "prefix": api_key.key_prefix})
    )
    db.add(audit)
    db.delete(api_key)
    db.commit()

    return {"message": f"API key '{api_key.name}' successfully revoked and deleted."}

@router.patch("/{key_id}/toggle")
def toggle_api_key_status(
    key_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Toggle an API key between Active and Inactive without deleting it."""
    api_key = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == current_user.id).first()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    api_key.is_active = not api_key.is_active
    db.commit()

    status_str = "activated" if api_key.is_active else "deactivated"
    return {"message": f"API key '{api_key.name}' has been {status_str}.", "is_active": api_key.is_active}
