from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Numeric, Text, Index
from sqlalchemy.orm import relationship
from app.db.base import Base


def generate_uuid():
    return str(uuid.uuid4())


def get_utc_now():
    return datetime.now(timezone.utc)


class BankStatement(Base):
    """One uploaded bank / mobile-money statement export."""
    __tablename__ = "bank_statements"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    bank_name = Column(String(120), nullable=False, default="Unspecified Bank")
    account_number = Column(String(80), nullable=True)
    file_name = Column(String(255), nullable=True)
    period_start = Column(DateTime(timezone=True), nullable=True)
    period_end = Column(DateTime(timezone=True), nullable=True)
    total_lines = Column(Integer, default=0, nullable=False)
    debit_lines = Column(Integer, default=0, nullable=False)
    rejected_lines = Column(Integer, default=0, nullable=False)
    detected_columns_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)

    lines = relationship("BankLine", back_populates="statement", cascade="all, delete-orphan")


class BankLine(Base):
    """A single line from a bank statement, and its reconciliation status against the invoice ledger."""
    __tablename__ = "bank_lines"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    statement_id = Column(String(36), ForeignKey("bank_statements.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)
    line_date = Column(DateTime(timezone=True), nullable=False, index=True)
    amount = Column(Numeric(16, 2), nullable=False)  # Always positive; see direction
    direction = Column(String(10), nullable=False, default="debit")  # "debit" (money out) | "credit" (money in)
    reference = Column(String(150), nullable=True, index=True)
    narrative = Column(Text, nullable=True)
    source_row_number = Column(Integer, nullable=True)
    match_status = Column(String(20), nullable=False, default="Unmatched", index=True)  # Matched | Partial | Unmatched | Manual | Ignored
    matched_transaction_id = Column(String(36), ForeignKey("transactions.id"), nullable=True, index=True)
    match_confidence = Column(Float, nullable=True)
    match_method = Column(String(50), nullable=True)  # reference | amount_date_payee | amount_date | manual
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)

    statement = relationship("BankStatement", back_populates="lines")
    matched_transaction = relationship("Transaction")

    __table_args__ = (
        Index("ix_bank_lines_user_status", "user_id", "match_status"),
    )
