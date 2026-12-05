from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="Analyst") # Administrator, Analyst, Investigator, Auditor
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    imports = relationship("ImportBatch", back_populates="uploader", foreign_keys="ImportBatch.uploaded_by")
    assigned_cases = relationship("Investigation", back_populates="assignee", foreign_keys="Investigation.assigned_to")
    created_cases = relationship("Investigation", back_populates="creator", foreign_keys="Investigation.created_by")
    notes = relationship("InvestigationNote", back_populates="author")
    audit_logs = relationship("AuditLog", back_populates="actor")
    api_keys = relationship("ApiKey", back_populates="user", cascade="all, delete-orphan")
