from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.user import User
from app.models.audit_log import AuditLog
from app.schemas.user import UserOut, UserCreate, UserUpdate
from app.core.security import get_password_hash
from app.api.deps import get_current_user, require_role

router = APIRouter(prefix="/users", tags=["User Administration"])

@router.get("", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _admin = Depends(require_role(["Administrator"]))
):
    """List system users. Restricted to Administrators."""
    return db.query(User).order_by(User.created_at.desc()).all()

@router.post("", response_model=UserOut)
def create_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
    admin = Depends(require_role(["Administrator"]))
):
    """Provision a new user account with assigned role."""
    existing = db.query(User).filter(User.email == user_in.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="User with this email already exists.")

    new_user = User(
        email=user_in.email,
        full_name=user_in.full_name,
        role=user_in.role,
        password_hash=get_password_hash(user_in.password),
        is_active=user_in.is_active
    )
    db.add(new_user)
    db.flush()

    audit = AuditLog(
        actor_id=admin.id,
        action="USER_CREATE",
        entity_type="User",
        entity_id=new_user.id,
        metadata_json=f'{{"email": "{new_user.email}", "role": "{new_user.role}"}}'
    )
    db.add(audit)
    db.commit()

    return new_user

@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    user_update: UserUpdate,
    db: Session = Depends(get_db),
    admin = Depends(require_role(["Administrator"]))
):
    """Modify user permissions, active status, or reset credentials."""
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")

    if user_update.email:
        u.email = user_update.email
    if user_update.full_name:
        u.full_name = user_update.full_name
    if user_update.role:
        u.role = user_update.role
    if user_update.is_active is not None:
        u.is_active = user_update.is_active
    if user_update.password:
        u.password_hash = get_password_hash(user_update.password)

    audit = AuditLog(
        actor_id=admin.id,
        action="USER_UPDATE",
        entity_type="User",
        entity_id=u.id,
        metadata_json=f'{{"email": "{u.email}", "role": "{u.role}", "active": {u.is_active}}}'
    )
    db.add(audit)
    db.commit()

    return u
