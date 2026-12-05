from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, DateTime
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

class Business(Base):
    __tablename__ = "businesses"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    business_reference = Column(String(50), unique=True, index=True, nullable=False) # e.g. MRA-TPIN-100234
    display_name = Column(String(255), nullable=False) # e.g. Nyika Logistics Ltd
    business_category = Column(String(100), nullable=False) # e.g. Wholesale, Manufacturing, Retail
    registration_reference = Column(String(100), nullable=True) # e.g. REG-MW-2021-9981
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)

    # Relationships
    transactions = relationship("Transaction", back_populates="business")
