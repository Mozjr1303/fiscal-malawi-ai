from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.user import User
from app.models.audit_log import AuditLog
from app.schemas.user import UserLogin, UserRegister, Token, UserOut
from app.core.security import verify_password, get_password_hash, create_access_token
from app.api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    """Register a new user account, hash password with PBKDF2-HMAC-SHA256, and return access token."""
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this institutional email already exists.",
        )

    if len(user_in.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long.",
        )

    allowed_roles = ["Administrator", "Analyst", "Investigator", "Auditor"]
    role = user_in.role if user_in.role in allowed_roles else "Analyst"

    new_user = User(
        email=user_in.email,
        full_name=user_in.full_name.strip(),
        password_hash=get_password_hash(user_in.password),
        role=role,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(new_user)
    db.flush()

    # Record registration in immutable audit log
    audit = AuditLog(
        actor_id=new_user.id,
        action="USER_REGISTRATION",
        entity_type="User",
        entity_id=new_user.id,
        metadata_json=f'{{"email": "{new_user.email}", "role": "{new_user.role}"}}',
    )
    db.add(audit)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(subject=new_user.id, role=new_user.role)
    return Token(access_token=token, token_type="bearer", user=new_user)

@router.post("/login", response_model=Token)
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    """Authenticate user with email and password, returning JWT access token."""
    user = db.query(User).filter(User.email == login_data.email).first()
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive. Contact an administrator.",
        )

    # Update last login timestamp
    user.last_login_at = datetime.now(timezone.utc)
    
    # Audit log
    audit = AuditLog(
        actor_id=user.id,
        action="USER_LOGIN_SUCCESS",
        entity_type="User",
        entity_id=user.id,
        metadata_json=f'{{"email": "{user.email}", "role": "{user.role}"}}'
    )
    db.add(audit)
    db.commit()

    token = create_access_token(subject=user.id, role=user.role)
    return Token(access_token=token, token_type="bearer", user=user)

@router.post("/logout")
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Log out current user and record audit log."""
    audit = AuditLog(
        actor_id=current_user.id,
        action="USER_LOGOUT",
        entity_type="User",
        entity_id=current_user.id
    )
    db.add(audit)
    db.commit()
    return {"message": "Successfully logged out"}

@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)):
    """Retrieve details of the currently authenticated user."""
    return current_user
