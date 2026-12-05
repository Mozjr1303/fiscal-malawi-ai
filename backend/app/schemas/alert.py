from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel

class AnomalyAlertBase(BaseModel):
    model_config = {"protected_namespaces": ()}

    transaction_id: str
    detection_method: str
    anomaly_type: str
    risk_score: float
    risk_level: str
    explanation: str
    evidence_json: Optional[str] = None
    model_version: str = "rule-engine-v1.0"
    alert_status: str = "New"

class AnomalyAlertOut(AnomalyAlertBase):
    id: str
    created_at: datetime
    reviewed_at: Optional[datetime] = None
    disposition: Optional[str] = None
    disposition_reason: Optional[str] = None
    reviewed_by: Optional[str] = None
    invoice_number: Optional[str] = None
    business_id: Optional[str] = None
    business_name: Optional[str] = None
    business_reference: Optional[str] = None
    transaction_date: Optional[datetime] = None
    total_amount: Optional[float] = None
    case_id: Optional[str] = None
    case_reference: Optional[str] = None

    class Config:
        from_attributes = True

class AlertUpdate(BaseModel):
    alert_status: Optional[str] = None # "New", "Investigating", "Resolved", "Dismissed"
    disposition: Optional[str] = None # "Confirmed Fraud", "False Positive", "Legitimate Exception"
    disposition_reason: Optional[str] = None
    suppress_for_vendor: bool = False
    suppress_days: Optional[int] = None # None = permanent until revoked

class AlertFilterParams(BaseModel):
    risk_level: Optional[str] = None
    anomaly_type: Optional[str] = None
    detection_method: Optional[str] = None
    alert_status: Optional[str] = None
    page: int = 1
    page_size: int = 20
