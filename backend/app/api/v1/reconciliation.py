"""
Bank Statement Reconciliation API endpoints.
"""
import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_write_access
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.bank import BankLine, BankStatement
from app.models.transaction import Transaction
from app.models.user import User
from app.reconciliation.matcher import run_reconciliation
from app.reconciliation.parser import parse_statement_csv

router = APIRouter(prefix="/reconciliation", tags=["Bank Reconciliation"])


class ManualMatchRequest(BaseModel):
    bank_line_id: str
    transaction_id: str


@router.post("/statements", status_code=status.HTTP_201_CREATED)
async def upload_bank_statement(
    file: UploadFile = File(...),
    bank_name: str = Form("Malawi Commercial Bank"),
    account_number: Optional[str] = Form(None),
    column_mapping_json: Optional[str] = Form(None),
    auto_reconcile: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_write_access),
):
    """Upload a bank statement CSV, auto-detect columns, store lines, and optionally run reconciliation."""
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded statement file is empty.")

    manual_map = None
    if column_mapping_json:
        try:
            manual_map = json.loads(column_mapping_json)
        except ValueError:
            raise HTTPException(status_code=400, detail="column_mapping_json must be valid JSON.")

    try:
        parsed_lines, detected_cols, rejected = parse_statement_csv(raw, manual_map=manual_map)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not parsed_lines:
        raise HTTPException(status_code=400, detail="No valid transaction lines could be parsed from the CSV.")

    dates = [ln["line_date"] for ln in parsed_lines]
    stmt = BankStatement(
        user_id=current_user.id,
        bank_name=(bank_name or "Unspecified Bank").strip(),
        account_number=account_number.strip() if account_number else None,
        file_name=file.filename or "statement.csv",
        period_start=min(dates),
        period_end=max(dates),
        total_lines=len(parsed_lines),
        debit_lines=sum(1 for ln in parsed_lines if ln["direction"] == "debit"),
        rejected_lines=rejected,
        detected_columns_json=json.dumps(detected_cols),
    )
    db.add(stmt)
    db.flush()

    for ln in parsed_lines:
        db.add(BankLine(
            statement_id=stmt.id,
            user_id=current_user.id,
            line_date=ln["line_date"],
            amount=ln["amount"],
            direction=ln["direction"],
            reference=ln["reference"],
            narrative=ln["narrative"],
            source_row_number=ln["source_row_number"],
            match_status="Unmatched" if ln["direction"] == "debit" else "Ignored",
        ))

    db.add(AuditLog(
        actor_id=current_user.id,
        action="BANK_STATEMENT_UPLOAD",
        entity_type="BankStatement",
        entity_id=stmt.id,
        metadata_json=json.dumps({
            "bank_name": stmt.bank_name,
            "file_name": stmt.file_name,
            "total_lines": stmt.total_lines,
            "debit_lines": stmt.debit_lines,
        }),
    ))
    db.commit()
    db.refresh(stmt)

    recon_summary = None
    if auto_reconcile:
        recon_summary = run_reconciliation(db, stmt, user_id=current_user.id)

    return {
        "statement": {
            "id": stmt.id,
            "bank_name": stmt.bank_name,
            "account_number": stmt.account_number,
            "file_name": stmt.file_name,
            "period_start": stmt.period_start.isoformat() if stmt.period_start else None,
            "period_end": stmt.period_end.isoformat() if stmt.period_end else None,
            "total_lines": stmt.total_lines,
            "debit_lines": stmt.debit_lines,
            "rejected_lines": stmt.rejected_lines,
            "detected_columns": detected_cols,
            "created_at": stmt.created_at.isoformat() if stmt.created_at else None,
        },
        "reconciliation": recon_summary,
    }


@router.get("/statements")
def list_bank_statements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List uploaded bank statements with reconciliation counts."""
    q = db.query(BankStatement)
    if current_user.role not in ("Administrator", "Auditor"):
        q = q.filter(or_(BankStatement.user_id == current_user.id, BankStatement.user_id.is_(None)))
    stmts = q.order_by(BankStatement.created_at.desc()).limit(50).all()

    out = []
    for s in stmts:
        debits = [l for l in s.lines if l.direction == "debit"]
        matched = sum(1 for l in debits if l.match_status in ("Matched", "Manual"))
        partial = sum(1 for l in debits if l.match_status == "Partial")
        unmatched = sum(1 for l in debits if l.match_status == "Unmatched")
        out.append({
            "id": s.id,
            "bank_name": s.bank_name,
            "account_number": s.account_number,
            "file_name": s.file_name,
            "period_start": s.period_start.isoformat() if s.period_start else None,
            "period_end": s.period_end.isoformat() if s.period_end else None,
            "total_lines": s.total_lines,
            "debit_lines": len(debits),
            "matched_lines": matched,
            "partial_lines": partial,
            "unmatched_lines": unmatched,
            "match_rate_pct": round(((matched + partial) / len(debits)) * 100.0, 1) if debits else 0.0,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })
    return {"statements": out}


@router.get("/statements/{statement_id}")
def get_bank_statement_detail(
    statement_id: str,
    status_filter: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return statement lines, their matched ledger invoices, and unmatched ledger invoices in the period."""
    stmt = db.query(BankStatement).filter(BankStatement.id == statement_id).first()
    if not stmt:
        raise HTTPException(status_code=404, detail="Bank statement not found")
    if current_user.role not in ("Administrator", "Auditor") and stmt.user_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Access denied to this bank statement")

    q = db.query(BankLine).filter(BankLine.statement_id == stmt.id, BankLine.direction == "debit")
    if status_filter and status_filter != "All":
        q = q.filter(BankLine.match_status == status_filter)
    lines = q.order_by(BankLine.line_date.desc()).all()

    all_debits = db.query(BankLine).filter(BankLine.statement_id == stmt.id, BankLine.direction == "debit").all()
    matched_tx_ids = {l.matched_transaction_id for l in all_debits if l.matched_transaction_id}

    # Unmatched ledger transactions inside statement period (available for manual matching + ghost payment review)
    tx_q = db.query(Transaction).filter(or_(Transaction.user_id == stmt.user_id, Transaction.user_id.is_(None)))
    if stmt.period_start and stmt.period_end:
        tx_q = tx_q.filter(Transaction.transaction_date >= stmt.period_start, Transaction.transaction_date <= stmt.period_end)
    period_txs = tx_q.order_by(Transaction.transaction_date.desc()).limit(200).all()
    unmatched_ledger = [
        {
            "id": t.id,
            "invoice_number": t.invoice_number,
            "business_name": t.business.display_name if t.business else "Unknown Vendor",
            "transaction_date": t.transaction_date.isoformat() if t.transaction_date else None,
            "total_amount": float(t.total_amount),
            "payment_amount": float(t.payment_amount) if t.payment_amount is not None else None,
            "payment_reference": t.payment_reference,
            "validation_status": t.validation_status,
        }
        for t in period_txs
        if t.id not in matched_tx_ids
    ]

    matched_cnt = sum(1 for l in all_debits if l.match_status in ("Matched", "Manual"))
    partial_cnt = sum(1 for l in all_debits if l.match_status == "Partial")
    unmatched_bank = [l for l in all_debits if l.match_status == "Unmatched"]

    return {
        "statement": {
            "id": stmt.id,
            "bank_name": stmt.bank_name,
            "account_number": stmt.account_number,
            "file_name": stmt.file_name,
            "period_start": stmt.period_start.isoformat() if stmt.period_start else None,
            "period_end": stmt.period_end.isoformat() if stmt.period_end else None,
            "total_lines": stmt.total_lines,
            "debit_lines": len(all_debits),
        },
        "summary": {
            "total_debit_lines": len(all_debits),
            "matched_lines": matched_cnt,
            "partial_lines": partial_cnt,
            "unmatched_bank_lines": len(unmatched_bank),
            "unmatched_bank_value_mwk": round(sum(float(l.amount) for l in unmatched_bank), 2),
            "unmatched_ledger_count": len(unmatched_ledger),
            "unmatched_ledger_value_mwk": round(sum(float(t["payment_amount"] or t["total_amount"]) for t in unmatched_ledger), 2),
            "match_rate_pct": round(((matched_cnt + partial_cnt) / len(all_debits)) * 100.0, 1) if all_debits else 0.0,
        },
        "lines": [
            {
                "id": l.id,
                "line_date": l.line_date.isoformat() if l.line_date else None,
                "amount": float(l.amount),
                "direction": l.direction,
                "reference": l.reference,
                "narrative": l.narrative,
                "match_status": l.match_status,
                "match_confidence": l.match_confidence,
                "match_method": l.match_method,
                "matched_transaction": {
                    "id": l.matched_transaction.id,
                    "invoice_number": l.matched_transaction.invoice_number,
                    "business_name": l.matched_transaction.business.display_name if l.matched_transaction.business else "Unknown",
                    "total_amount": float(l.matched_transaction.total_amount),
                    "payment_amount": float(l.matched_transaction.payment_amount) if l.matched_transaction.payment_amount is not None else None,
                    "payment_reference": l.matched_transaction.payment_reference,
                } if l.matched_transaction else None,
            }
            for l in lines
        ],
        "unmatched_ledger": unmatched_ledger,
        "unsupported_bank_exceptions": [
            {
                "rule_id": "RECON-005",
                "bank_line_id": l.id,
                "line_date": l.line_date.isoformat() if l.line_date else None,
                "amount": float(l.amount),
                "reference": l.reference,
                "narrative": l.narrative,
                "explanation": f"Bank debit of MWK {float(l.amount):,.2f} ({l.narrative or l.reference or 'no narrative'}) has no matching invoice in the ledger.",
            }
            for l in unmatched_bank
        ],
    }


@router.post("/statements/{statement_id}/run")
def rerun_statement_reconciliation(
    statement_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_write_access),
):
    stmt = db.query(BankStatement).filter(BankStatement.id == statement_id).first()
    if not stmt:
        raise HTTPException(status_code=404, detail="Bank statement not found")
    return run_reconciliation(db, stmt, user_id=stmt.user_id or current_user.id)


@router.post("/match")
def manual_match_bank_line(
    payload: ManualMatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_write_access),
):
    """Manually match a bank line to an invoice transaction (audit-logged)."""
    line = db.query(BankLine).filter(BankLine.id == payload.bank_line_id).first()
    if not line:
        raise HTTPException(status_code=404, detail="Bank line not found")
    tx = db.query(Transaction).filter(Transaction.id == payload.transaction_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    line.matched_transaction_id = tx.id
    line.match_status = "Manual"
    line.match_confidence = 100.0
    line.match_method = "manual"

    db.add(AuditLog(
        actor_id=current_user.id,
        action="BANK_RECON_MANUAL_MATCH",
        entity_type="BankLine",
        entity_id=line.id,
        metadata_json=json.dumps({"transaction_id": tx.id, "invoice_number": tx.invoice_number, "amount": float(line.amount)}),
    ))
    db.commit()
    return {"status": "matched", "bank_line_id": line.id, "transaction_id": tx.id}


@router.post("/unmatch/{bank_line_id}")
def manual_unmatch_bank_line(
    bank_line_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_write_access),
):
    """Clear a match on a bank line (audit-logged)."""
    line = db.query(BankLine).filter(BankLine.id == bank_line_id).first()
    if not line:
        raise HTTPException(status_code=404, detail="Bank line not found")
    prev_tx = line.matched_transaction_id
    line.matched_transaction_id = None
    line.match_status = "Unmatched"
    line.match_confidence = None
    line.match_method = None

    db.add(AuditLog(
        actor_id=current_user.id,
        action="BANK_RECON_UNMATCH",
        entity_type="BankLine",
        entity_id=line.id,
        metadata_json=json.dumps({"previous_transaction_id": prev_tx}),
    ))
    db.commit()
    return {"status": "unmatched", "bank_line_id": line.id}
