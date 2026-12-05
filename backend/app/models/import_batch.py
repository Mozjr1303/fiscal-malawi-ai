from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

class ImportBatch(Base):
    __tablename__ = "imports"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    original_filename = Column(String(255), nullable=False)
    file_checksum = Column(String(64), index=True, nullable=False)
    uploaded_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    total_rows = Column(Integer, default=0, nullable=False)
    accepted_rows = Column(Integer, default=0, nullable=False)
    rejected_rows = Column(Integer, default=0, nullable=False)
    processing_status = Column(String(50), default="Pending", nullable=False) # Pending, Processing, Completed, Failed
    error_summary = Column(Text, nullable=True)
    analysis_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    uploader = relationship("User", back_populates="imports", foreign_keys=[uploaded_by])
    transactions = relationship("Transaction", back_populates="import_batch", cascade="all, delete-orphan")
    errors = relationship("ImportRowError", back_populates="import_batch", cascade="all, delete-orphan")

class ImportRowError(Base):
    __tablename__ = "import_row_errors"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    import_id = Column(String(36), ForeignKey("imports.id"), nullable=False, index=True)
    row_number = Column(Integer, nullable=False)
    invoice_number = Column(String(100), nullable=True)
    error_type = Column(String(100), nullable=False)
    error_message = Column(Text, nullable=False)
    raw_data = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)

    import_batch = relationship("ImportBatch", back_populates="errors")
