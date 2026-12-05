from datetime import datetime
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field

# 1. Utility & Health Schemas
class PongResponse(BaseModel):
    status: str = "Success"
    server_time: str
    message: str = "MRA EISAPI v1 service is online"
    version: str = "1.0 OAS3"

class PongResponseAPIResponse(BaseModel):
    is_success: bool = True
    data: PongResponse
    message: Optional[str] = None
    errors: Optional[List[str]] = None

# 2. Configuration & Onboarding Schemas
class TerminalCredentials(BaseModel):
    terminal_id: str
    taxpayer_tin: str
    branch_code: str = "001"
    device_serial: str

class ActivatedTerminal(BaseModel):
    terminal_id: str
    terminal_token: str
    activation_date: str
    taxpayer_tin: str
    taxpayer_name: str
    is_active: bool = True
    offline_limit_mwk: float = 5000000.0

class TerminalActivationResponse(BaseModel):
    is_success: bool
    activated_terminal: Optional[ActivatedTerminal] = None
    message: str

# 3. VAT 5 Certificate Validation Schemas
class Vat5CertificateValidationRequest(BaseModel):
    taxpayer_tin: str
    certificate_number: str

class Vat5CertificateDto(BaseModel):
    tin: str
    taxpayer_name: str
    certificate_number: str
    vat_registered: bool
    effective_date: str
    status: str # "Active", "Suspended", "Revoked", "NotFound"
    standard_rate: str = "16.5%"
    tax_office: str

class Vat5CertificateValidationResponse(BaseModel):
    is_valid: bool
    certificate_details: Optional[Vat5CertificateDto] = None
    verification_source: str = "MRA EISAPI v1 /utilities/validate-vat5-certificate"
    message: str

# 4. Sales & Invoice Verification Schemas
class LineItemDto(BaseModel):
    item_code: str
    description: str
    quantity: float
    unit_price: float
    tax_code: str = "A" # A: 16.5% standard VAT, B: 0% zero-rated, C: exempt
    tax_rate: float = 0.165
    taxable_amount: float
    vat_amount: float
    total_amount: float

class TaxBreakDown(BaseModel):
    tax_code: str # "A" = 16.5%, "B" = 0%, "C" = Exempt
    taxable_amount: float
    tax_amount: float

class LevyBreakDown(BaseModel):
    levy_name: str
    levy_rate: float
    levy_amount: float

class SalesInvoice(BaseModel):
    terminal_id: str
    invoice_number: str
    invoice_date: str
    buyer_tin: Optional[str] = None
    buyer_name: Optional[str] = None
    items: List[LineItemDto]
    tax_breakdown: List[TaxBreakDown]
    levy_breakdown: Optional[List[LevyBreakDown]] = None
    subtotal_taxable: float
    vat_total: float
    grand_total: float
    payment_mode: str = "Bank Transfer" # Bank Transfer, Airtel Money, TNM Mpamba, Cash
    qr_code_url: Optional[str] = None

class InvoiceLookupRequest(BaseModel):
    invoice_number: str
    taxpayer_tin: Optional[str] = None

class InvoiceResponse(BaseModel):
    invoice_number: str
    taxpayer_tin: str
    taxpayer_name: str
    invoice_date: str
    taxable_amount: float
    vat_amount: float
    total_amount: float
    status: str # "Submitted", "Verified", "Voided", "Discrepancy"
    validation_url: str
    mra_qr_signature: str
    is_fiscalised: bool = True

class InvoiceLookupResponseAPIResponse(BaseModel):
    is_success: bool
    data: Optional[InvoiceResponse] = None
    message: str

# 5. Product UNSPSC Classification & Inventory Schemas
class ProductState(BaseModel):
    product_code: str
    description: str
    unspsc_code: str
    is_mapped_at_mra: bool
    tax_category: str # "Standard 16.5%", "Zero-Rated", "Exempt"

class ProductStateAPIResponse(BaseModel):
    is_success: bool
    data: ProductState

# 6. Reconcile Request & Result Schemas for Malawi FiscalGuard
class EisReconciliationRequest(BaseModel):
    transaction_ids: Optional[List[str]] = None
    limit: int = 50

class EisReconciliationItem(BaseModel):
    internal_transaction_id: str
    invoice_number: str
    tin: str
    vendor_name: str
    internal_total_mwk: float
    internal_vat_mwk: float
    mra_eis_found: bool
    mra_eis_total_mwk: Optional[float] = None
    mra_eis_vat_mwk: Optional[float] = None
    match_status: str # "PERFECT_MATCH", "VAT_VARIANCE", "MISSING_FROM_MRA_EIS", "AMOUNT_MISMATCH"
    variance_mwk: float
    recommendation: str

class EisReconciliationSummary(BaseModel):
    total_checked: int
    matched_records: int
    unmatched_records: int
    variance_records: int
    total_tax_at_risk_mwk: float
    items: List[EisReconciliationItem]
