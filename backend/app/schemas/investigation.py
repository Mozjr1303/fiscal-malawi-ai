from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel

class InvestigationNoteBase(BaseModel):
    note: str

class InvestigationNoteCreate(InvestigationNoteBase):
    pass

class InvestigationNoteOut(InvestigationNoteBase):
    id: str
    investigation_id: str
    author_id: Optional[str] = None
    author_name: Optional[str] = "System / User"
    created_at: datetime

    class Config:
        from_attributes = True

class InvestigationBase(BaseModel):
    alert_id: str
    priority: str = "Medium" # Low, Medium, High, Urgent
    findings: Optional[str] = None
    resolution: Optional[str] = None
    assigned_to: Optional[str] = None

class InvestigationCreate(InvestigationBase):
    initial_note: Optional[str] = None

class InvestigationUpdate(BaseModel):
    status: Optional[str] = None # New, Under Review, Escalated, Resolved, Dismissed
    priority: Optional[str] = None
    findings: Optional[str] = None
    resolution: Optional[str] = None
    assigned_to: Optional[str] = None

class InvestigationOut(BaseModel):
    id: str
    alert_id: str
    case_reference: str
    assigned_to: Optional[str] = None
    assignee_name: Optional[str] = None
    status: str
    priority: str
    findings: Optional[str] = None
    resolution: Optional[str] = None
    created_by: Optional[str] = None
    creator_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    closed_at: Optional[datetime] = None

    # Alert & Transaction context
    anomaly_type: Optional[str] = None
    risk_level: Optional[str] = None
    risk_score: Optional[float] = None
    invoice_number: Optional[str] = None
    business_name: Optional[str] = None
    business_reference: Optional[str] = None
    total_amount: Optional[float] = None
    notes: List[InvestigationNoteOut] = []

    class Config:
        from_attributes = True
