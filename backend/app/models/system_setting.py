import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Boolean, DateTime, Text
from app.db.base import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    key = Column(String(100), unique=True, index=True, nullable=False)
    standard_vat_rate = Column(Float, default=0.165, nullable=False)
    vat_tolerance_absolute = Column(Float, default=1.00, nullable=False)
    vat_tolerance_relative = Column(Float, default=0.015, nullable=False)
    high_value_threshold_mwk = Column(Float, default=100000.0, nullable=False)
    isolation_forest_contamination = Column(Float, default=0.05, nullable=False)
    mra_eis_terminal_id = Column(String(100), default="FG-MW-TERM-001", nullable=False)
    mra_eis_tax_office_code = Column(String(50), default="LLW-01", nullable=False)
    mra_eis_simulation_mode = Column(Boolean, default=True, nullable=False)
    auto_detect_on_import = Column(Boolean, default=True, nullable=False)
    # Tunable rule-engine thresholds (feedback loop for false positives)
    payment_tolerance_pct = Column(Float, default=0.01, nullable=False)
    round_amount_multiple = Column(Float, default=50000.0, nullable=False)
    round_amount_min = Column(Float, default=250000.0, nullable=False)
    zscore_threshold = Column(Float, default=3.0, nullable=False)
    credit_ratio_multiple = Column(Float, default=2.0, nullable=False)
    large_invoice_multiplier = Column(Float, default=6.0, nullable=False)
    disabled_rules_json = Column(Text, default="[]", nullable=False)
    updated_by = Column(String(150), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now, nullable=False)


class ConsultationRequest(Base):
    __tablename__ = "consultation_requests"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    full_name = Column(String(150), nullable=False)
    organization = Column(String(200), nullable=False)
    email = Column(String(150), nullable=False)
    phone = Column(String(50), nullable=True)
    focus_area = Column(String(100), default="Reconcile & 16.5% VAT Audit", nullable=False)
    message = Column(Text, nullable=True)
    status = Column(String(50), default="Pending Review", nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
