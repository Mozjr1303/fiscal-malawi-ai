"""
Real-time external invoice ingestion API (ERP, accounting software, POS, folder-watcher).

Accepts 1 to 500 invoices per request, authenticates via API key (scope: `ingest:invoice`) or
user session, enforces per-event idempotency via `source_event_id` (or `Idempotency-Key` header),
persists to the key owner's dedicated ledger, runs hybrid anomaly detection (including cross-ledger
duplicate checks), and pushes real-time SSE events to open browser sessions.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import json
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_api_scope, require_write_access
from app.db.session import get_db
from app.detection.engine import detection_engine
from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.transaction import Transaction
from app.models.user import User

router = APIRouter(prefix="/ingest", tags=["Live Ingestion"])


class IngestInvoiceItem(BaseModel):
    business_reference: str = Field(..., min_length=1, max_length=100, description="Supplier ID / TPIN / vendor code")
    business_name: Optional[str] = Field(None, max_length=255)
    invoice_number: str = Field(..., min_length=1, max_length=100)
    transaction_date: Optional[str] = Field(None, description="ISO date (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ)")
    total_amount: float = Field(..., description="Total invoice amount in MWK")
    subtotal_amount: Optional[float] = Field(None, description="Optional line-item subtotal; defaults to total_amount")
    currency: str = Field("MWK", max_length=10)
    payment_reference: Optional[str] = Field(None, max_length=100)
    payment_amount: Optional[float] = None
    source_event_id: Optional[str] = Field(None, max_length=150, description="Unique event ID for safe retries")


class IngestBatchRequest(BaseModel):
    source_system: str = Field("api-ingest", min_length=1, max_length=80, description="Sending system name, e.g. sage-pastel, quickbooks, pos-01")
    invoices: List[IngestInvoiceItem] = Field(..., min_length=1, max_length=500)


def _parse_date(raw: Optional[str]) -> datetime:
    if not raw:
        return datetime.now(timezone.utc)
    s = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw.strip(), fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


@router.post("/invoices", status_code=status.HTTP_201_CREATED)
def ingest_invoices(
    payload: IngestBatchRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_api_scope("ingest:invoice")),
    _writable: User = Depends(require_write_access),
):
    """
    Ingest 1–500 invoices from an external accounting/ERP/POS system into the user's ledger.
    Retries with the same `source_event_id` (or `Idempotency-Key` for single-item calls) are
    returned as `skipped_duplicate_event` without creating duplicate rows. Different events
    sharing an `invoice_number` are still persisted and caught by cross-ledger duplicate detection.
    """
    source_sys = payload.source_system.strip()[:80] or "api-ingest"

    # Build event_id list for batch idempotency lookup
    resolved_event_ids: List[Optional[str]] = []
    for idx, item in enumerate(payload.invoices):
        eid = item.source_event_id.strip() if item.source_event_id else None
        if not eid and idempotency_key:
            eid = idempotency_key.strip() if len(payload.invoices) == 1 else f"{idempotency_key.strip()}::{idx}"
        resolved_event_ids.append(eid)

    non_null_eids = [e for e in resolved_event_ids if e]
    existing_by_eid: Dict[str, Transaction] = {}
    if non_null_eids:
        existing_rows = (
            db.query(Transaction)
            .filter(Transaction.user_id == current_user.id)
            .filter(Transaction.source_event_id.in_(non_null_eids))
            .all()
        )
        for row in existing_rows:
            if row.source_event_id:
                existing_by_eid[row.source_event_id] = row

    # Preload businesses referenced in this batch
    biz_refs = list({i.business_reference.strip() for i in payload.invoices})
    biz_map: Dict[str, Business] = {
        b.business_reference: b
        for b in db.query(Business).filter(Business.business_reference.in_(biz_refs)).all()
    }

    created_txs: List[Transaction] = []
    results: List[Dict[str, Any]] = []
    seen_eids_in_call: set = set()

    for item, eid in zip(payload.invoices, resolved_event_ids):
        if eid and (eid in existing_by_eid or eid in seen_eids_in_call):
            prior_tx = existing_by_eid.get(eid)
            results.append({
                "invoice_number": item.invoice_number,
                "source_event_id": eid,
                "status": "skipped_idempotent_retry",
                "transaction_id": prior_tx.id if prior_tx else None,
                "validation_status": prior_tx.validation_status if prior_tx else None,
                "alerts": [],
            })
            continue
        if eid:
            seen_eids_in_call.add(eid)

        biz_ref = item.business_reference.strip()
        biz = biz_map.get(biz_ref)
        if not biz:
            biz = Business(
                business_reference=biz_ref,
                display_name=(item.business_name or f"Vendor {biz_ref}").strip(),
                business_category="Connected Source Vendor",
                registration_reference=f"REG-MW-{biz_ref[-6:]}",
            )
            db.add(biz)
            db.flush()
            biz_map[biz_ref] = biz

        subtotal = item.subtotal_amount if item.subtotal_amount is not None else item.total_amount
        tx = Transaction(
            user_id=current_user.id,
            business_id=biz.id,
            invoice_number=item.invoice_number.strip(),
            transaction_date=_parse_date(item.transaction_date),
            taxable_amount=Decimal(str(round(subtotal, 2))),
            vat_amount=Decimal("0.00"),
            total_amount=Decimal(str(round(item.total_amount, 2))),
            currency=(item.currency or "MWK").upper(),
            payment_reference=item.payment_reference.strip() if item.payment_reference else None,
            payment_amount=Decimal(str(round(item.payment_amount, 2))) if item.payment_amount is not None else None,
            validation_status="Valid",
            source_system=source_sys,
            source_event_id=eid,
        )
        db.add(tx)
        created_txs.append(tx)

    db.flush()

    alerts = detection_engine.run_detection_for_transactions(db, created_txs, publish_events=True)
    alerts_by_tx: Dict[str, List[Dict[str, Any]]] = {}
    for a in alerts:
        alerts_by_tx.setdefault(a.transaction_id, []).append({
            "id": a.id,
            "anomaly_type": a.anomaly_type,
            "risk_level": a.risk_level,
            "risk_score": a.risk_score,
            "explanation": a.explanation,
        })

    for tx in created_txs:
        tx_alerts = alerts_by_tx.get(tx.id, [])
        results.append({
            "invoice_number": tx.invoice_number,
            "source_event_id": tx.source_event_id,
            "status": "ingested",
            "transaction_id": tx.id,
            "validation_status": tx.validation_status,
            "alerts": tx_alerts,
        })

    audit = AuditLog(
        actor_id=current_user.id,
        action="LIVE_INGEST_BATCH",
        entity_type="Transaction",
        entity_id=created_txs[0].id if created_txs else "idempotent-noop",
        metadata_json=json.dumps({
            "source_system": source_sys,
            "received": len(payload.invoices),
            "ingested": len(created_txs),
            "skipped_retries": len(payload.invoices) - len(created_txs),
            "alerts_raised": len(alerts),
        }),
    )
    db.add(audit)
    db.commit()

    return {
        "source_system": source_sys,
        "received": len(payload.invoices),
        "ingested": len(created_txs),
        "skipped_retries": len(payload.invoices) - len(created_txs),
        "flagged": sum(1 for tx in created_txs if tx.validation_status == "Flagged"),
        "alerts_raised": len(alerts),
        "results": results,
    }


@router.get("/sources")
def list_connected_sources(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Summary of external systems pushing live invoices into the user's ledger."""
    cutoff_24h = datetime.now(timezone.utc) - timedelta(hours=24)

    rows = (
        db.query(
            Transaction.source_system,
            func.count(Transaction.id).label("total_count"),
            func.max(Transaction.created_at).label("last_received_at"),
        )
        .filter(Transaction.user_id == current_user.id)
        .filter(Transaction.source_system.isnot(None))
        .group_by(Transaction.source_system)
        .all()
    )

    # 24h counts & flagged counts per source
    recent_rows = (
        db.query(
            Transaction.source_system,
            func.count(Transaction.id).label("count_24h"),
        )
        .filter(Transaction.user_id == current_user.id)
        .filter(Transaction.source_system.isnot(None))
        .filter(Transaction.created_at >= cutoff_24h)
        .group_by(Transaction.source_system)
        .all()
    )
    count_24h_map = {r[0]: int(r[1]) for r in recent_rows}

    flagged_rows = (
        db.query(
            Transaction.source_system,
            func.count(Transaction.id).label("flagged_count"),
        )
        .filter(Transaction.user_id == current_user.id)
        .filter(Transaction.source_system.isnot(None))
        .filter(Transaction.validation_status == "Flagged")
        .group_by(Transaction.source_system)
        .all()
    )
    flagged_map = {r[0]: int(r[1]) for r in flagged_rows}

    sources = []
    for sys_name, total_cnt, last_dt in rows:
        sources.append({
            "source_system": sys_name,
            "total_transactions": int(total_cnt),
            "last_24h_transactions": count_24h_map.get(sys_name, 0),
            "flagged_transactions": flagged_map.get(sys_name, 0),
            "last_received_at": last_dt.isoformat() if last_dt else None,
        })
    sources.sort(key=lambda x: x["last_received_at"] or "", reverse=True)
    return {"sources": sources}
