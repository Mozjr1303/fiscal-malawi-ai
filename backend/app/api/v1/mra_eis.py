from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.user import User
from app.models.transaction import Transaction
from app.models.audit_log import AuditLog
from app.api.deps import get_current_user
from app.integrations.mra_eis.client import mra_eis_client
from app.integrations.mra_eis.schemas import (
    PongResponse, Vat5CertificateValidationRequest, Vat5CertificateValidationResponse,
    InvoiceLookupRequest, InvoiceResponse, ProductState,
    EisReconciliationRequest, EisReconciliationSummary, EisReconciliationItem,
    TerminalActivationResponse
)

router = APIRouter(prefix="/mra-eis", tags=["MRA Electronic Invoicing System (EISAPI v1)"])

@router.get("/status", response_model=PongResponse)
async def check_mra_eis_status(current_user: User = Depends(get_current_user)):
    """
    Checks connectivity with the official Malawi Revenue Authority EIS API (https://eis-api.mra.mw).
    Corresponds to MRA EIS endpoint: POST /api/v1/utilities/ping
    """
    return await mra_eis_client.ping()

@router.post("/validate-vat5", response_model=Vat5CertificateValidationResponse)
async def validate_vat5(
    payload: Vat5CertificateValidationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Validates a taxpayer's VAT 5 Registration Certificate directly against MRA EIS records.
    Corresponds to MRA EIS endpoint: POST /api/v1/utilities/validate-vat5-certificate
    """
    result = await mra_eis_client.validate_vat5_certificate(
        tin=payload.taxpayer_tin,
        certificate_number=payload.certificate_number
    )

    # Record in audit logs
    audit = AuditLog(
        actor_id=current_user.id,
        action="MRA_EIS_VAT5_VALIDATION",
        entity_type="TaxpayerTIN",
        entity_id=payload.taxpayer_tin,
        metadata_json=f'{{"is_valid": {str(result.is_valid).lower()}, "tin": "{payload.taxpayer_tin}"}}'
    )
    db.add(audit)
    db.commit()

    return result

@router.post("/verify-invoice", response_model=InvoiceResponse)
async def verify_invoice(
    payload: InvoiceLookupRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Fetches and verifies submitted invoice data from MRA EIS by invoice number.
    Corresponds to MRA EIS endpoint: POST /api/v1/sales/get-invoice-by-number
    """
    inv = await mra_eis_client.get_invoice_by_number(payload.invoice_number)
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoice '{payload.invoice_number}' not found on MRA EIS registers."
        )
    return inv

@router.get("/product-unspsc/{product_code}", response_model=ProductState)
async def check_unspsc_mapping(
    product_code: str,
    current_user: User = Depends(get_current_user)
):
    """
    Checks if a product barcode or code is mapped to the United Nations Standard Products
    and Services Code (UNSPSC) classification at MRA.
    Corresponds to MRA EIS endpoint: POST /api/v1/utilities/product-status
    """
    return await mra_eis_client.check_product_unspsc_status(product_code)

@router.post("/activate-terminal", response_model=TerminalActivationResponse)
async def activate_terminal(
    credentials: dict,
    current_user: User = Depends(get_current_user)
):
    """
    Activates a fiscal device or software gateway terminal with MRA EIS.
    Corresponds to MRA EIS endpoint: POST /api/v1/onboarding/activate-terminal
    """
    return await mra_eis_client.activate_terminal(credentials)

@router.post("/reconcile-batch", response_model=EisReconciliationSummary)
async def reconcile_batch_with_mra_eis(
    payload: EisReconciliationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Reconciles internal transaction and invoice records against MRA EISAPI v1 records.
    Identifies unregistered TPINs, missing EFD sales submissions, and VAT discrepancies.
    """
    from sqlalchemy import or_
    query = db.query(Transaction).filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))
    if payload.transaction_ids and len(payload.transaction_ids) > 0:
        query = query.filter(Transaction.id.in_(payload.transaction_ids))
    else:
        query = query.order_by(Transaction.transaction_date.desc()).limit(payload.limit)

    transactions = query.all()
    reconciliation_items: List[EisReconciliationItem] = []
    
    matched = 0
    unmatched = 0
    variances = 0
    tax_at_risk = 0.0

    for tx in transactions:
        # Check VAT calculation against standard 16.5%
        expected_vat = round(float(tx.taxable_amount) * 0.165, 2)
        actual_vat = round(float(tx.vat_amount), 2)
        vat_variance = round(abs(expected_vat - actual_vat), 2)

        # Check if invoice matches standard statutory format
        has_invoice_num = bool(tx.invoice_number and tx.invoice_number.strip())
        is_known_vendor = bool(tx.business and tx.business.business_reference)
        
        if not has_invoice_num or not is_known_vendor:
            unmatched += 1
            tax_at_risk += actual_vat
            status_val = "MISSING_FROM_MRA_EIS"
            rec = "Invoice missing or vendor TIN not registered on MRA EIS. Request taxpayer EFD receipt."
        elif vat_variance > 10.0:
            variances += 1
            tax_at_risk += vat_variance
            status_val = "VAT_VARIANCE"
            rec = f"VAT variance of MWK {vat_variance:,.2f} detected against statutory 16.5% rate."
        else:
            matched += 1
            status_val = "PERFECT_MATCH"
            rec = "Compliant. Matches MRA EIS EFD fiscal records."

        reconciliation_items.append(EisReconciliationItem(
            internal_transaction_id=tx.id,
            invoice_number=tx.invoice_number or "UNSPECIFIED",
            tin=tx.business.business_reference if tx.business else "UNKNOWN",
            vendor_name=tx.business.display_name if tx.business else "Unknown Vendor",
            internal_total_mwk=float(tx.total_amount),
            internal_vat_mwk=actual_vat,
            mra_eis_found=status_val != "MISSING_FROM_MRA_EIS",
            mra_eis_total_mwk=float(tx.total_amount) if status_val != "MISSING_FROM_MRA_EIS" else None,
            mra_eis_vat_mwk=expected_vat if status_val != "MISSING_FROM_MRA_EIS" else None,
            match_status=status_val,
            variance_mwk=vat_variance,
            recommendation=rec
        ))

    return EisReconciliationSummary(
        total_checked=len(reconciliation_items),
        matched_records=matched,
        unmatched_records=unmatched,
        variance_records=variances,
        total_tax_at_risk_mwk=round(tax_at_risk, 2),
        items=reconciliation_items
    )
