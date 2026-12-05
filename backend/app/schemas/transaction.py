from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from pydantic import BaseModel

class TransactionBase(BaseModel):
    business_id: str
    invoice_number: str
    transaction_date: datetime
    taxable_amount: Decimal
    vat_amount: Decimal
    total_amount: Decimal
    currency: str = "MWK"
    payment_reference: Optional[str] = None
    payment_amount: Optional[Decimal] = None
    validation_status: str = "Valid"
    source_row_number: Optional[int] = None
    account_id: Optional[str] = None
    transaction_type: Optional[str] = "transfer"
    channel: Optional[str] = "mobile"
    recipient_id: Optional[str] = None
    location_or_device: Optional[str] = None
    is_synthetic: int = 0
    is_fraud_label: Optional[int] = None

class TransactionOut(TransactionBase):
    id: str
    import_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    business_name: Optional[str] = None
    business_reference: Optional[str] = None
    alert_count: Optional[int] = 0
    combined_risk: Optional[float] = None
    risk_band: Optional[str] = None

    class Config:
        from_attributes = True

class TransactionFilterParams(BaseModel):
    search: Optional[str] = None
    business_id: Optional[str] = None
    import_id: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    validation_status: Optional[str] = None
    min_amount: Optional[Decimal] = None
    max_amount: Optional[Decimal] = None
    page: int = 1
    page_size: int = 20
