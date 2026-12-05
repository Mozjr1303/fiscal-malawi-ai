from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

class AnomalyAlert(Base):
    __tablename__ = "anomaly_alerts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    transaction_id = Column(String(36), ForeignKey("transactions.id"), nullable=False, index=True)
    detection_method = Column(String(50), nullable=False) # "Deterministic Rule", "Machine Learning", "Hybrid Ensemble"
    anomaly_type = Column(String(100), nullable=False, index=True) # e.g. "VAT Arithmetic Inconsistency", "Duplicate Invoice", "High Outlier Isolation", etc.
    risk_score = Column(Float, nullable=False, index=True) # Normalized 0.0 to 100.0
    risk_level = Column(String(20), nullable=False, index=True) # "Low", "Medium", "High", "Critical"
    explanation = Column(Text, nullable=False)
    evidence_json = Column(Text, nullable=True) # JSON payload with trigger parameters, expected vs observed values
    model_version = Column(String(50), default="rule-engine-v1.0", nullable=False)
    alert_status = Column(String(50), default="New", nullable=False, index=True) # "New", "Investigating", "Resolved", "Dismissed"
    disposition = Column(String(50), nullable=True, index=True) # "Confirmed Fraud", "False Positive", "Legitimate Exception"
    disposition_reason = Column(Text, nullable=True)
    reviewed_by = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    transaction = relationship("Transaction", back_populates="alerts")
    investigations = relationship("Investigation", back_populates="alert", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_alerts_risk_status", "risk_level", "alert_status"),
        Index("ix_alerts_method_type", "detection_method", "anomaly_type"),
    )
