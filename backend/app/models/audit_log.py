from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    actor_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True) # e.g. "USER_LOGIN", "IMPORT_UPLOAD", "DETECTION_RUN", "CASE_STATUS_CHANGE", "CASE_RESOLVE", "USER_CREATE"
    entity_type = Column(String(50), nullable=False, index=True) # e.g. "Transaction", "Alert", "Investigation", "User", "ImportBatch"
    entity_id = Column(String(100), nullable=True, index=True)
    timestamp = Column(DateTime(timezone=True), default=get_utc_now, nullable=False, index=True)
    request_reference = Column(String(50), nullable=True) # Correlation ID
    metadata_json = Column(Text, nullable=True) # Full details, diffs, previous vs new status

    # Relationships
    actor = relationship("User", back_populates="audit_logs")
