from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    alert_id = Column(String(36), ForeignKey("anomaly_alerts.id"), nullable=False, index=True)
    case_reference = Column(String(50), unique=True, index=True, nullable=False) # e.g. "INV-2026-0042"
    assigned_to = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    status = Column(String(50), default="New", nullable=False, index=True) # New, Under Review, Escalated, Resolved, Dismissed
    priority = Column(String(20), default="Medium", nullable=False) # Low, Medium, High, Urgent
    findings = Column(Text, nullable=True)
    resolution = Column(Text, nullable=True)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now, nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    alert = relationship("AnomalyAlert", back_populates="investigations")
    assignee = relationship("User", back_populates="assigned_cases", foreign_keys=[assigned_to])
    creator = relationship("User", back_populates="created_cases", foreign_keys=[created_by])
    notes = relationship("InvestigationNote", back_populates="investigation", cascade="all, delete-orphan", order_by="InvestigationNote.created_at.desc()")

class InvestigationNote(Base):
    __tablename__ = "investigation_notes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    investigation_id = Column(String(36), ForeignKey("investigations.id"), nullable=False, index=True)
    author_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    note = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)

    # Relationships
    investigation = relationship("Investigation", back_populates="notes")
    author = relationship("User", back_populates="notes")
