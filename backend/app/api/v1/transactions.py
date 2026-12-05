import asyncio
import json
from typing import List, Optional
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc
from app.db.session import get_db
from app.models.transaction import Transaction
from app.models.business import Business
from app.models.alert import AnomalyAlert
from app.models.audit_log import AuditLog
from app.schemas.transaction import TransactionOut
from app.api.deps import get_current_user, require_write_access
from app.detection.engine import detection_engine
from app.core.events import event_broker

router = APIRouter(prefix="/transactions", tags=["Transactions"])


class ManualTransactionCreate(BaseModel):
    business_reference: str = Field(..., min_length=2, max_length=100, description="Vendor ID or business reference")
    business_name: Optional[str] = Field(None, max_length=200, description="Business legal or trading name")
    invoice_number: str = Field(..., min_length=2, max_length=100, description="Invoice number")
    transaction_date: Optional[str] = Field(None, description="ISO date or YYYY-MM-DD")
    taxable_amount: Optional[float] = Field(None, ge=0.0)
    vat_amount: Optional[float] = Field(0.0, ge=0.0)
    total_amount: float = Field(..., ge=0.0)
    currency: str = Field("MWK", max_length=10)
    payment_reference: Optional[str] = Field(None, max_length=100)
    payment_amount: Optional[float] = Field(None, ge=0.0)
    auto_detect: bool = Field(True)


@router.get("", response_model=List[TransactionOut])
def get_transactions(
    response: Response,
    scope: Optional[str] = Query(None, description="'personal' for current user's dedicated transactions or 'all'"),
    search: Optional[str] = Query(None, description="Search by invoice number or business reference"),
    business_id: Optional[str] = Query(None),
    import_id: Optional[str] = Query(None),
    validation_status: Optional[str] = Query(None),
    min_amount: Optional[float] = Query(None),
    max_amount: Optional[float] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Search and filter fiscal transactions with pagination and total count headers."""
    query = db.query(Transaction).join(Business, Business.id == Transaction.business_id)

    is_personal = (scope != "all") or (current_user.role not in ("Administrator", "Auditor"))
    if is_personal:
        query = query.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Transaction.invoice_number.ilike(s),
                Business.business_reference.ilike(s),
                Business.display_name.ilike(s),
                Transaction.payment_reference.ilike(s)
            )
        )

    if business_id:
        query = query.filter(Transaction.business_id == business_id)
    if import_id:
        query = query.filter(Transaction.import_id == import_id)
    if validation_status:
        query = query.filter(Transaction.validation_status == validation_status)
    if min_amount is not None:
        query = query.filter(Transaction.total_amount >= min_amount)
    if max_amount is not None:
        query = query.filter(Transaction.total_amount <= max_amount)

    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)

    offset = (page - 1) * page_size
    results = query.order_by(Transaction.transaction_date.desc()).offset(offset).limit(page_size).all()

    # Pre-index alert counts
    tx_ids = [tx.id for tx in results]
    alert_counts = {}
    if tx_ids:
        alert_rows = db.query(AnomalyAlert.transaction_id).filter(AnomalyAlert.transaction_id.in_(tx_ids)).all()
        for r in alert_rows:
            alert_counts[r[0]] = alert_counts.get(r[0], 0) + 1

    out = []
    for tx in results:
        t_out = TransactionOut(
            id=tx.id,
            import_id=tx.import_id,
            business_id=tx.business_id,
            invoice_number=tx.invoice_number,
            transaction_date=tx.transaction_date,
            taxable_amount=tx.taxable_amount,
            vat_amount=tx.vat_amount,
            total_amount=tx.total_amount,
            currency=tx.currency,
            payment_reference=tx.payment_reference,
            payment_amount=tx.payment_amount,
            validation_status=tx.validation_status,
            source_row_number=tx.source_row_number,
            created_at=tx.created_at,
            updated_at=tx.updated_at,
            business_name=tx.business.display_name if tx.business else None,
            business_reference=tx.business.business_reference if tx.business else None,
            alert_count=alert_counts.get(tx.id, 0)
        )
        out.append(t_out)

    return out


@router.get("/live-feed")
def get_live_transaction_feed(
    limit: int = Query(12, ge=1, le=50),
    scope: Optional[str] = Query(None, description="'personal' or 'all'"),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Real-time live transaction & anomaly notification stream for the signed-in user's account.
    Returns the most recently ingested/created transactions ordered by created_at DESC.
    """
    query = db.query(Transaction).join(Business, Business.id == Transaction.business_id)
    is_personal = (scope != "all") or (current_user.role not in ("Administrator", "Auditor"))
    if is_personal:
        query = query.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))

    recent_txs = query.order_by(Transaction.created_at.desc()).limit(limit).all()
    tx_ids = [t.id for t in recent_txs]
    alerts_by_tx = {}
    if tx_ids:
        al_rows = (
            db.query(AnomalyAlert)
            .filter(AnomalyAlert.transaction_id.in_(tx_ids))
            .order_by(AnomalyAlert.risk_score.desc())
            .all()
        )
        for a in al_rows:
            alerts_by_tx.setdefault(a.transaction_id, []).append(a)

    feed = []
    for tx in recent_txs:
        tx_alerts = alerts_by_tx.get(tx.id, [])
        top_alert = tx_alerts[0] if tx_alerts else None
        feed.append({
            "id": tx.id,
            "invoice_number": tx.invoice_number,
            "business_name": tx.business.display_name if tx.business else "Unknown Taxpayer",
            "business_reference": tx.business.business_reference if tx.business else "N/A",
            "total_amount": float(tx.total_amount),
            "taxable_amount": float(tx.taxable_amount),
            "vat_amount": float(tx.vat_amount),
            "currency": tx.currency,
            "payment_reference": tx.payment_reference,
            "validation_status": tx.validation_status,
            "created_at": tx.created_at,
            "transaction_date": tx.transaction_date,
            "alert_count": len(tx_alerts),
            "top_anomaly_type": top_alert.anomaly_type if top_alert else None,
            "top_risk_level": top_alert.risk_level if top_alert else "Low",
            "top_risk_score": top_alert.risk_score if top_alert else 0.0,
            "top_explanation": top_alert.explanation if top_alert else "Compliant invoice arithmetic and payment settlement check.",
        })
    return feed


@router.get("/stream")
async def stream_live_transactions(
    request: Request,
    current_user = Depends(get_current_user),
):
    """
    Server-Sent Events (SSE) push stream for the signed-in user's dedicated ledger.
    Emits new transactions and alerts the instant they are committed via ingestion, import, or manual entry.
    """
    user_id = current_user.id
    queue = event_broker.subscribe(user_id)

    async def event_generator():
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'connected', 'user_id': user_id})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: {payload.get('type', 'transaction')}\ndata: {json.dumps(payload, default=str)}\n\n"
                except asyncio.TimeoutError:
                    # Keep-alive comment so proxies/browsers keep the connection open
                    yield ": keep-alive\n\n"
        finally:
            event_broker.unsubscribe(user_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/simulate-live", status_code=status.HTTP_201_CREATED)
def simulate_incoming_live_transaction(
    mode: Optional[str] = Query(None, description="'auto', 'clean', or 'anomaly'"),
    scenario: Optional[str] = Query(None, description="FinGuard AI Section 8.1 scenario: 'normal', 'unusual_amount', 'rapid_burst', 'new_recipient', 'combined'"),
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """
    Synthetic Transaction Simulator (FinGuard AI Section 2.2 & 8.1):
    Generates clearly labelled synthetic banking transactions (not connected to a real bank)
    and lets the 7-step hybrid engine calculate all component scores dynamically.
    """
    import random
    from datetime import timedelta

    vendors = [
        ("CUST-2001", "Chikondi Banda (Commercial)"),
        ("CUST-1004", "Mphatso Phiri (Wholesale)"),
        ("CUST-3004", "Kondwani Mwale (Retail)"),
        ("CUST-5003", "Thoko Nkhoma (Distribution)"),
    ]
    v_ref, v_name = random.choice(vendors)
    biz = db.query(Business).filter(Business.business_reference == v_ref).first()
    if not biz:
        biz = Business(
            business_reference=v_ref,
            display_name=v_name,
            business_category="Synthetic Customer Profile",
            registration_reference=f"SYN-{v_ref[-4:]}"
        )
        db.add(biz)
        db.flush()

    now = datetime.now(timezone.utc)
    rand_id = random.randint(1000, 9999)
    inv_no = f"EFD-LIVE-{rand_id}"

    chosen_scenario = scenario
    if not chosen_scenario:
        if mode == "clean":
            chosen_scenario = "normal"
        elif mode == "anomaly":
            chosen_scenario = random.choice(["unusual_amount", "rapid_burst", "new_recipient", "combined"])
        else:
            chosen_scenario = random.choice(["normal", "unusual_amount", "new_recipient", "combined"])

    base_mwk = round(random.choice([45450.0, 82800.0, 124650.0]), 2)
    vat_mwk = 0.0
    channel = "mobile"
    tx_type = "transfer"
    recipient_id = f"REC-{v_ref[-4:]}-01"
    created_batch: List[Transaction] = []

    if chosen_scenario == "normal":
        tot_mwk = base_mwk
        pay_ref = f"EFT-NBM-{rand_id}"
        pay_amt = tot_mwk
    elif chosen_scenario == "unusual_amount":
        base_mwk = 1850400.0
        tot_mwk = 1850400.0
        pay_ref = f"RTGS-OUT-{rand_id}"
        pay_amt = tot_mwk
        channel = "web"
    elif chosen_scenario == "rapid_burst":
        for idx in range(3):
            b_tx = Transaction(
                user_id=current_user.id,
                business_id=biz.id,
                invoice_number=f"EFD-LIVE-{rand_id}-B{idx+1}",
                transaction_date=now - timedelta(minutes=(3 - idx) * 4),
                taxable_amount=Decimal("62500.00"),
                vat_amount=Decimal("0.00"),
                total_amount=Decimal("62500.00"),
                currency="MWK",
                payment_reference=f"MOB-BURST-{rand_id}{idx}",
                payment_amount=Decimal("62500.00"),
                account_id=f"ACC-****-{v_ref[-4:]}",
                transaction_type="transfer",
                channel="mobile",
                recipient_id=f"REC-NEW-{rand_id}",
                is_synthetic=1,
                source_system="synthetic-simulator",
                validation_status="Valid",
            )
            db.add(b_tx)
            created_batch.append(b_tx)
        base_mwk = 95000.0
        tot_mwk = 95000.0
        pay_ref = f"MOB-BURST-{rand_id}9"
        pay_amt = 95000.0
        recipient_id = f"REC-NEW-{rand_id}"
    elif chosen_scenario == "new_recipient":
        base_mwk = 340000.0
        tot_mwk = 340000.0
        pay_ref = None
        pay_amt = None
        channel = "web"
        recipient_id = f"REC-UNKNOWN-{rand_id}"
    else:  # combined
        base_mwk = 2500000.0
        tot_mwk = 2650000.0
        pay_ref = f"CHQ-COMB-{rand_id}"
        pay_amt = 1400000.0
        channel = "atm"
        tx_type = "withdrawal"
        recipient_id = f"REC-OFFSHORE-{rand_id}"

    tx = Transaction(
        user_id=current_user.id,
        business_id=biz.id,
        invoice_number=inv_no,
        transaction_date=now,
        taxable_amount=Decimal(str(base_mwk)),
        vat_amount=Decimal(str(vat_mwk)),
        total_amount=Decimal(str(tot_mwk)),
        currency="MWK",
        payment_reference=pay_ref,
        payment_amount=Decimal(str(pay_amt)) if pay_amt is not None else None,
        account_id=f"ACC-****-{v_ref[-4:]}",
        transaction_type=tx_type,
        channel=channel,
        recipient_id=recipient_id,
        is_synthetic=1,
        source_system="synthetic-simulator",
        validation_status="Valid"
    )
    db.add(tx)
    created_batch.append(tx)
    db.flush()

    alerts = detection_engine.run_detection_for_transactions(db, created_batch)
    db.refresh(tx)
    tx_alerts = [a for a in alerts if a.transaction_id == tx.id]
    top_alert = sorted(tx_alerts, key=lambda a: a.risk_score, reverse=True)[0] if tx_alerts else None
    from app.models.finguard import TransactionScore
    score_rec = db.query(TransactionScore).filter(TransactionScore.transaction_id == tx.id).first()

    return {
        "id": tx.id,
        "invoice_number": tx.invoice_number,
        "business_name": biz.display_name,
        "business_reference": biz.business_reference,
        "total_amount": float(tx.total_amount),
        "taxable_amount": float(tx.taxable_amount),
        "vat_amount": float(tx.vat_amount),
        "currency": tx.currency,
        "channel": tx.channel,
        "transaction_type": tx.transaction_type,
        "is_synthetic": True,
        "scenario": chosen_scenario,
        "payment_reference": tx.payment_reference,
        "validation_status": tx.validation_status,
        "combined_risk": score_rec.combined_risk if score_rec else 0.0,
        "risk_band": score_rec.risk_band if score_rec else "Low priority",
        "created_at": tx.created_at,
        "transaction_date": tx.transaction_date,
        "alert_count": len(tx_alerts),
        "top_anomaly_type": top_alert.anomaly_type if top_alert else None,
        "top_risk_level": top_alert.risk_level if top_alert else "Low",
        "top_risk_score": top_alert.risk_score if top_alert else 0.0,
        "top_explanation": top_alert.explanation if top_alert else "Passed rules, Isolation Forest, and behavioural checks.",
    }

@router.get("/{transaction_id}")
def get_transaction(transaction_id: str, db: Session = Depends(get_db), _user = Depends(get_current_user)):
    """Retrieve full details of a transaction including linked alerts and business profile."""
    tx = db.query(Transaction).filter(Transaction.id == transaction_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    alerts = db.query(AnomalyAlert).filter(AnomalyAlert.transaction_id == tx.id).all()

    return {
        "transaction": {
            "id": tx.id,
            "import_id": tx.import_id,
            "business_id": tx.business_id,
            "invoice_number": tx.invoice_number,
            "transaction_date": tx.transaction_date,
            "taxable_amount": float(tx.taxable_amount),
            "vat_amount": float(tx.vat_amount),
            "total_amount": float(tx.total_amount),
            "currency": tx.currency,
            "payment_reference": tx.payment_reference,
            "payment_amount": float(tx.payment_amount) if tx.payment_amount is not None else None,
            "validation_status": tx.validation_status,
            "business_name": tx.business.display_name if tx.business else "Unknown Taxpayer",
            "business_reference": tx.business.business_reference if tx.business else "N/A",
            "business_category": tx.business.business_category if tx.business else "General Commercial",
            "business": {
                "id": tx.business.id,
                "business_reference": tx.business.business_reference,
                "display_name": tx.business.display_name,
                "business_category": tx.business.business_category
            } if tx.business else None
        },
        "alerts": [
            {
                "id": a.id,
                "detection_method": a.detection_method,
                "anomaly_type": a.anomaly_type,
                "risk_score": a.risk_score,
                "risk_level": a.risk_level,
                "explanation": a.explanation,
                "evidence_json": a.evidence_json,
                "model_version": a.model_version,
                "alert_status": a.alert_status,
                "created_at": a.created_at
            }
            for a in alerts
        ]
    }


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_manual_transaction(
    payload: ManualTransactionCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """Manually record a fiscal invoice transaction and run immediate statutory/ML audit."""
    biz_ref = payload.business_reference.strip()
    biz = db.query(Business).filter(Business.business_reference == biz_ref).first()
    if not biz:
        biz = Business(
            business_reference=biz_ref,
            display_name=(payload.business_name or f"Taxpayer {biz_ref}").strip(),
            business_category="General Commercial",
            registration_reference=f"REG-MW-{biz_ref[-6:]}"
        )
        db.add(biz)
        db.flush()

    dt = datetime.now(timezone.utc)
    if payload.transaction_date:
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                dt = datetime.strptime(payload.transaction_date.strip(), fmt).replace(tzinfo=timezone.utc)
                break
            except ValueError:
                pass

    effective_taxable = payload.taxable_amount if payload.taxable_amount is not None else payload.total_amount
    effective_vat = payload.vat_amount if payload.vat_amount is not None else 0.0

    tx = Transaction(
        user_id=current_user.id,
        business_id=biz.id,
        invoice_number=payload.invoice_number.strip(),
        transaction_date=dt,
        taxable_amount=Decimal(str(round(effective_taxable, 2))),
        vat_amount=Decimal(str(round(effective_vat, 2))),
        total_amount=Decimal(str(round(payload.total_amount, 2))),
        currency=payload.currency or "MWK",
        payment_reference=payload.payment_reference.strip() if payload.payment_reference else None,
        payment_amount=Decimal(str(round(payload.payment_amount, 2))) if payload.payment_amount is not None else None,
        validation_status="Valid"
    )
    db.add(tx)
    db.flush()

    audit = AuditLog(
        actor_id=current_user.id,
        action="TRANSACTION_MANUAL_CREATE",
        entity_type="Transaction",
        entity_id=tx.id,
        metadata_json=f'{{"invoice_number": "{tx.invoice_number}", "total_amount": {float(tx.total_amount)}}}'
    )
    db.add(audit)
    db.commit()
    db.refresh(tx)

    alerts = []
    if payload.auto_detect:
        alerts = detection_engine.run_detection_for_transactions(db, [tx])
        db.refresh(tx)

    return TransactionOut(
        id=tx.id,
        import_id=tx.import_id,
        business_id=tx.business_id,
        invoice_number=tx.invoice_number,
        transaction_date=tx.transaction_date,
        taxable_amount=tx.taxable_amount,
        vat_amount=tx.vat_amount,
        total_amount=tx.total_amount,
        currency=tx.currency,
        payment_reference=tx.payment_reference,
        payment_amount=tx.payment_amount,
        validation_status=tx.validation_status,
        source_row_number=tx.source_row_number,
        created_at=tx.created_at,
        updated_at=tx.updated_at,
        business_name=biz.display_name,
        business_reference=biz.business_reference,
        alert_count=len(alerts)
    )


@router.post("/seed-personal", status_code=status.HTTP_201_CREATED)
def seed_personal_user_transactions(
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """Populate a user's dedicated transaction dashboard with 8 sample Malawi Kwacha invoices (clean & anomalous)."""
    import random
    from datetime import timedelta

    sample_vendors = [
        ("20019283", "Illovo Sugar Malawi Plc"),
        ("10049281", "Press Corporation Plc"),
        ("30048291", "Castel Malawi Ltd"),
        ("50039281", "Telekom Networks Malawi (TNM)"),
    ]
    businesses = {}
    for ref, name in sample_vendors:
        b = db.query(Business).filter(Business.business_reference == ref).first()
        if not b:
            b = Business(
                business_reference=ref,
                display_name=name,
                business_category="Commercial Enterprise",
                registration_reference=f"REG-MW-{ref[-4:]}"
            )
            db.add(b)
            db.flush()
        businesses[ref] = b

    now = datetime.now(timezone.utc)
    prefix = (current_user.email.split("@")[0] if current_user.email else "USR").upper()[:4]
    seq_base = random.randint(100, 899)

    templates = [
        # (vendor_ref, days_ago, sub_amount, zero_fee, total, pay_ref, pay_amt)
        ("20019283", 6, 233000.0, 0.0, 233000.0, f"EFT-NBM-{seq_base}1", 233000.0),       # Clean Invoice
        ("10049281", 5, 524250.0, 0.0, 524250.0, f"RTGS-STD-{seq_base}2", 524250.0),      # Clean Invoice
        ("30048291", 4, 300000.0, 0.0, 300000.0, f"MPAMBA-{seq_base}3", 750000.0),        # Anomaly: Excessive Payment/Credit Ratio (> 2.0x)
        ("50039281", 3, 180000.0, 0.0, 250000.0, f"AIRTEL-{seq_base}4", 250000.0),        # Anomaly: Subtotal vs Grand Total Mismatch
        ("20019283", 2, 139800.0, 0.0, 139800.0, f"EFT-FDH-{seq_base}5", 139800.0),       # Clean Invoice
        ("10049281", 2, 407750.0, 0.0, 407750.0, None, None),                             # Anomaly: High-value missing payment reference
        ("30048291", 1, 104850.0, 0.0, 104850.0, f"EFT-NBM-{seq_base}7", 104850.0),       # Clean Invoice
        ("50039281", 0, 582500.0, 0.0, 582500.0, f"CHQ-NBS-{seq_base}8", 410000.0),       # Anomaly: Payment settlement discrepancy
    ]

    created_txs = []
    for idx, (v_ref, d_ago, tax, vat, tot, p_ref, p_amt) in enumerate(templates, start=1):
        tx = Transaction(
            user_id=current_user.id,
            business_id=businesses[v_ref].id,
            invoice_number=f"INV-{prefix}-{seq_base + idx}",
            transaction_date=now - timedelta(days=d_ago),
            taxable_amount=Decimal(str(tax)),
            vat_amount=Decimal(str(vat)),
            total_amount=Decimal(str(tot)),
            currency="MWK",
            payment_reference=p_ref,
            payment_amount=Decimal(str(p_amt)) if p_amt is not None else None,
            validation_status="Valid"
        )
        db.add(tx)
        created_txs.append(tx)

    db.flush()
    alerts = detection_engine.run_detection_for_transactions(db, created_txs)

    audit = AuditLog(
        actor_id=current_user.id,
        action="USER_PERSONAL_WORKSPACE_SEED",
        entity_type="UserWorkspace",
        entity_id=current_user.id,
        metadata_json=f'{{"transactions_seeded": {len(created_txs)}, "alerts_detected": {len(alerts)}}}'
    )
    db.add(audit)
    db.commit()

    return {
        "status": "success",
        "transactions_created": len(created_txs),
        "alerts_flagged": len(alerts),
        "message": f"Added {len(created_txs)} transactions ({len(alerts)} flagged anomalies) to {current_user.full_name}'s dedicated dashboard."
    }
