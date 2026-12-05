from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Numeric, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    import_id = Column(String(36), ForeignKey("imports.id"), nullable=True, index=True)
    business_id = Column(String(36), ForeignKey("businesses.id"), nullable=False, index=True)
    invoice_number = Column(String(100), nullable=False, index=True)
    transaction_date = Column(DateTime(timezone=True), nullable=False, index=True)
    taxable_amount = Column(Numeric(16, 2), nullable=False)
    vat_amount = Column(Numeric(16, 2), nullable=False)
    total_amount = Column(Numeric(16, 2), nullable=False)
    currency = Column(String(10), default="MWK", nullable=False)
    payment_reference = Column(String(100), nullable=True, index=True)
    payment_amount = Column(Numeric(16, 2), nullable=True)
    validation_status = Column(String(50), default="Valid", nullable=False) # Valid, Quarantine, Flagged
    source_row_number = Column(Integer, nullable=True)
    source_system = Column(String(80), nullable=True, index=True)  # e.g. "csv-import", "synthetic-stream", "public-dataset"
    source_event_id = Column(String(150), nullable=True)  # Idempotency key supplied by the sending system
    account_id = Column(String(64), nullable=True, index=True)  # Masked/pseudonymous account e.g. ACC-****-4412
    transaction_type = Column(String(40), default="transfer", nullable=False)  # transfer, withdrawal, payment, deposit, invoice
    channel = Column(String(40), default="mobile", nullable=False)  # mobile, atm, pos, web, branch, csv, api
    recipient_id = Column(String(80), nullable=True, index=True)  # Pseudonymous recipient reference
    location_or_device = Column(String(120), nullable=True)
    is_synthetic = Column(Integer, default=0, nullable=False)  # 1 = synthetic/demo stream, 0 = uploaded/historical dataset
    is_fraud_label = Column(Integer, nullable=True)  # Optional known ground-truth label (0/1) when dataset provides it
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now, nullable=False)

    # Relationships
    import_batch = relationship("ImportBatch", back_populates="transactions")
    business = relationship("Business", back_populates="transactions")
    alerts = relationship("AnomalyAlert", back_populates="transaction", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_transactions_biz_invoice", "business_id", "invoice_number"),
        Index("ix_transactions_date_total", "transaction_date", "total_amount"),
        Index("ix_transactions_date_status", "transaction_date", "validation_status"),
        Index("ux_transactions_user_event", "user_id", "source_event_id", unique=True),
    )
