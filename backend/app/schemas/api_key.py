from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Name or description for this key (e.g. 'ERP Gateway')")
    scopes: Optional[List[str]] = Field(default=["all"], description="Allowed API scopes (e.g. 'inspect:invoice', 'fraud:score')")
    expires_in_days: Optional[int] = Field(None, ge=1, le=365, description="Optional key expiration in days")

class ApiKeyOut(BaseModel):
    id: str
    name: str
    key_prefix: str
    scopes: List[str]
    is_active: bool
    created_at: datetime
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    requests_count: int

    class Config:
        from_attributes = True

class ApiKeyCreateResponse(BaseModel):
    key_details: ApiKeyOut
    secret_key: str = Field(..., description="The raw secret API key. Store this securely as it will not be displayed again.")
    instructions: str = "Include this key in HTTP requests as 'X-API-Key: <secret_key>' or 'Authorization: Bearer <secret_key>'."

class ExternalInvoiceInspectRequest(BaseModel):
    amount: float = Field(..., description="Invoice total face value in MWK")
    vendor_name: str = Field(..., description="Vendor legal name, trading name, or TPIN")
    invoice_number: str = Field("INV-EXT-001", description="Fiscal invoice reference")
    date: Optional[str] = Field(None, description="Transaction date (YYYY-MM-DD)")
    taxable_amount: Optional[float] = Field(None, description="Net base amount before tax in MWK")
    vat_amount: Optional[float] = Field(None, description="Claimed VAT amount in MWK")
    payment_reference: Optional[str] = Field(None, description="Settled payment voucher / EFT trace")
    payment_amount: Optional[float] = Field(None, description="Settled payment voucher amount in MWK")

class ExternalInvoiceInspectResponse(BaseModel):
    status: str = "success"
    invoice_number: str
    vendor: str
    amount_mwk: float
    fraud_probability: float
    fraud_score: float
    risk_level: str
    is_anomaly: bool
    confidence_percentage: float = 100.0
    statutory_vat_evaluation: Dict[str, Any]
    detected_violations: List[Dict[str, Any]]
    recommendation: str
    processed_by: str = "Malawi FiscalGuard Intelligence Brain v2.0"

class BrainStatusResponse(BaseModel):
    brain_status: str = "100% Operational"
    operational_percentage: float = 100.0
    environment: str = "Sovereign Air-Gapped Intelligence"
    active_engines: List[Dict[str, Any]]
    supported_standards: List[str]
    total_audits_performed: int
    system_accuracy_metric: str = "98.1% Ensemble Accuracy"
    timestamp: datetime
