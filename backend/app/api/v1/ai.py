from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.user import User
from app.models.transaction import Transaction
from app.models.audit_log import AuditLog
from app.api.deps import get_current_user
from app.ai.ollama_service import ollama_service
from app.schemas.ai import (
    OllamaStatusResponse, TransactionAnalysisRequest, TransactionAnalysisResponse,
    CopilotChatRequest, CopilotChatResponse, PullModelRequest, PullModelResponse
)

router = APIRouter(prefix="/ai", tags=["Local Machine Learning & Ollama Intelligence"])

@router.get("/ollama-status", response_model=OllamaStatusResponse)
async def get_ollama_status(current_user: User = Depends(get_current_user)):
    """Check connectivity to the local Ollama instance and query available models."""
    status_info = await ollama_service.get_status()
    return OllamaStatusResponse(**status_info)

@router.post("/pull-model", response_model=PullModelResponse)
async def pull_ollama_model(
    payload: PullModelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Initiate pulling a machine learning / LLM model into the local Ollama engine."""
    result = await ollama_service.pull_model(payload.model_name)
    
    # Audit log
    audit = AuditLog(
        actor_id=current_user.id,
        action="OLLAMA_MODEL_PULL_INITIATED",
        entity_type="AIModel",
        entity_id=payload.model_name,
        metadata_json=f'{{"model": "{payload.model_name}"}}'
    )
    db.add(audit)
    db.commit()

    return PullModelResponse(**result)

@router.post("/analyze-transaction", response_model=TransactionAnalysisResponse)
async def analyze_transaction_with_ollama(
    payload: TransactionAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Executes forensic anomaly detection on a transaction using the local Ollama model.
    Evaluates 16.5% standard VAT, EFD compliance, and payment settlement integrity.
    """
    tx_dict = {}
    if payload.transaction_id:
        tx = db.query(Transaction).filter(Transaction.id == payload.transaction_id).first()
        if not tx:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Transaction '{payload.transaction_id}' not found."
            )
        tx_dict = {
            "id": tx.id,
            "invoice_number": tx.invoice_number,
            "vendor_name": tx.business.display_name if tx.business else "Unknown Vendor",
            "tax_id": tx.business.business_reference if tx.business else "N/A",
            "taxable_amount": float(tx.taxable_amount),
            "vat_amount": float(tx.vat_amount),
            "total_amount": float(tx.total_amount),
            "payment_amount": float(tx.payment_amount) if tx.payment_amount is not None else float(tx.total_amount),
            "payment_method": tx.payment_reference or "Bank Transfer",
        }
    else:
        # Default sample transaction for instant inspection
        tx_dict = {
            "id": "TX-DEMO-SAMPLE",
            "invoice_number": "INV-2026-MRA-001",
            "vendor_name": "Illovo Sugar Malawi Plc",
            "tax_id": "20019283",
            "taxable_amount": 100000.0,
            "vat_amount": 16500.0,
            "total_amount": 116500.0,
            "payment_amount": 116500.0,
            "payment_method": "Bank Transfer",
        }

    analysis = await ollama_service.analyze_transaction(
        tx=tx_dict,
        model=payload.model,
        custom_notes=payload.custom_notes
    )

    # Record in audit trail
    audit = AuditLog(
        actor_id=current_user.id,
        action="OLLAMA_AI_TRANSACTION_ANALYSIS",
        entity_type="Transaction",
        entity_id=tx_dict.get("id", "Custom"),
        metadata_json=f'{{"risk_score": {analysis["risk_score"]}, "model": "{analysis["model_used"]}"}}'
    )
    db.add(audit)
    db.commit()

    return TransactionAnalysisResponse(**analysis)

@router.post("/copilot-chat", response_model=CopilotChatResponse)
async def copilot_chat(
    payload: CopilotChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Interactive dialogue with FiscalGuard AI Copilot powered by Ollama.
    Answers queries regarding Malawi fiscal law, fraud schemes, and transaction records.
    """
    context_tx = None
    if payload.context_transaction_id:
        tx = db.query(Transaction).filter(Transaction.id == payload.context_transaction_id).first()
        if tx:
            context_tx = {
                "id": tx.id,
                "invoice_number": tx.invoice_number,
                "vendor_name": tx.business.display_name if tx.business else "Unknown",
                "tax_id": tx.business.business_reference if tx.business else "N/A",
                "taxable_amount": float(tx.taxable_amount),
                "vat_amount": float(tx.vat_amount),
                "total_amount": float(tx.total_amount),
            }

    result = await ollama_service.chat_copilot(
        message=payload.message,
        context_tx=context_tx,
        model=payload.model,
        conversation_history=payload.conversation_history
    )

    return CopilotChatResponse(**result)
