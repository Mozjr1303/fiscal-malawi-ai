from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import relationship
from app.db.base import Base


def generate_uuid():
    return str(uuid.uuid4())


def get_utc_now():
    return datetime.now(timezone.utc)


class TransactionScore(Base):
    """
    Stores the calibrated component scores and combined risk output from the
    7-step FinGuard AI hybrid detection pipeline for full auditability.
    """
    __tablename__ = "transaction_scores"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    transaction_id = Column(String(36), ForeignKey("transactions.id"), nullable=False, unique=True, index=True)
    model_version = Column(String(80), nullable=False, default="hybrid-v2.0")
    fraud_probability = Column(Float, nullable=False, default=0.0)   # Calibrated supervised probability (0.0 - 1.0)
    fraud_score = Column(Float, nullable=False, default=0.0)         # 0 - 100
    anomaly_score = Column(Float, nullable=False, default=0.0)       # Calibrated Isolation Forest score (0 - 100)
    anomaly_raw = Column(Float, nullable=True)                       # Raw Isolation Forest score_samples value
    behaviour_score = Column(Float, nullable=True)                   # 0 - 100, or NULL when history insufficient
    behaviour_status = Column(String(30), nullable=False, default="NOT_AVAILABLE")  # AVAILABLE | NOT_AVAILABLE
    rule_score = Column(Float, nullable=False, default=0.0)          # 0 - 100
    combined_risk = Column(Float, nullable=False, default=0.0, index=True)  # Calibrated 0 - 100 combined score
    risk_band = Column(String(30), nullable=False, default="Low priority", index=True)  # Low priority | Review | High priority | Urgent review
    reasons_json = Column(Text, nullable=True)
    features_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)

    transaction = relationship("Transaction")


class ModelVersion(Base):
    """
    Tracks trained supervised and unsupervised models, their dataset, preprocessing,
    held-out test evaluation metrics, and governance approval status.
    """
    __tablename__ = "model_versions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    version = Column(String(80), unique=True, nullable=False, index=True)
    algorithm = Column(String(80), nullable=False)  # LogisticRegression | RandomForest | IsolationForest | HybridEnsemble
    training_dataset = Column(String(150), nullable=False)
    split_strategy = Column(String(120), nullable=False, default="Chronological 60/20/20 (Train/Val/Test)")
    parameters_json = Column(Text, nullable=True)
    metrics_json = Column(Text, nullable=True)  # precision, recall, f1, pr_auc, fpr, confusion_matrix, latency_ms
    threshold = Column(Float, nullable=False, default=0.5)
    approval_status = Column(String(30), nullable=False, default="Approved")  # Approved | Candidate | Archived
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)


class RuleDefinition(Base):
    """
    Versioned, configurable non-ML detection rules stored in DB for governance.
    """
    __tablename__ = "rule_definitions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    rule_id = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    condition_summary = Column(Text, nullable=False)
    threshold_value = Column(Float, nullable=False, default=0.0)
    severity = Column(String(20), nullable=False, default="High")
    version = Column(String(20), nullable=False, default="v2.0")
    enabled = Column(Boolean, default=True, nullable=False)
    updated_by = Column(String(120), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now, nullable=False)


class NotificationRecord(Base):
    """
    Role-targeted alert delivery & human acknowledgement log (Module 4.15).
    """
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    alert_id = Column(String(36), ForeignKey("anomaly_alerts.id"), nullable=True, index=True)
    target_role = Column(String(40), nullable=False, default="Analyst")
    channel = Column(String(40), nullable=False, default="In-App SSE")
    delivery_status = Column(String(30), nullable=False, default="Delivered")  # Delivered | Acknowledged
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    risk_band = Column(String(30), nullable=False, default="High priority")
    acknowledged_by = Column(String(120), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)

    __table_args__ = (
        Index("ix_notifications_user_created", "user_id", "created_at"),
    )
