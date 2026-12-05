import json
from typing import List, Optional
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.db.session import get_db
from app.models.alert import AnomalyAlert
from app.models.alert_suppression import AlertSuppression
from app.models.transaction import Transaction
from app.models.business import Business
from app.models.investigation import Investigation
from app.models.audit_log import AuditLog
from app.schemas.alert import AnomalyAlertOut, AlertUpdate
from app.api.deps import get_current_user, require_write_access, require_role

router = APIRouter(prefix="/alerts", tags=["Alerts"])

VALID_DISPOSITIONS = {"Confirmed Fraud", "False Positive", "Legitimate Exception"}
CLOSING_STATUSES = {"Resolved", "Dismissed"}


@router.get("/suppressions")
def list_suppressions(
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """List vendor/rule false-positive suppressions for the current user's ledger."""
    q = (
        db.query(AlertSuppression, Business.display_name, Business.business_reference)
        .join(Business, Business.id == AlertSuppression.business_id)
    )
    if current_user.role not in ("Administrator", "Auditor"):
        q = q.filter(or_(AlertSuppression.user_id == current_user.id, AlertSuppression.user_id.is_(None)))
    if active_only:
        q = q.filter(AlertSuppression.is_active.is_(True))

    rows = q.order_by(AlertSuppression.created_at.desc()).all()
    now = datetime.now(timezone.utc)
    return {
        "suppressions": [
            {
                "id": s.id,
                "business_id": s.business_id,
                "business_name": b_name,
                "business_reference": b_ref,
                "anomaly_type": s.anomaly_type,
                "reason": s.reason,
                "is_active": s.is_active,
                "is_effective": s.is_effective(now),
                "suppressed_hits": s.suppressed_hits,
                "last_hit_at": s.last_hit_at.isoformat() if s.last_hit_at else None,
                "expires_at": s.expires_at.isoformat() if s.expires_at else None,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
            }
            for s, b_name, b_ref in rows
        ]
    }


@router.delete("/suppressions/{suppression_id}")
def revoke_suppression(
    suppression_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access),
):
    """Revoke an active suppression so the rule resumes flagging this vendor."""
    s = db.query(AlertSuppression).filter(AlertSuppression.id == suppression_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Suppression not found")
    if current_user.role != "Administrator" and s.user_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Not authorized to revoke this suppression")

    s.is_active = False
    s.revoked_at = datetime.now(timezone.utc)
    db.add(AuditLog(
        actor_id=current_user.id,
        action="ALERT_SUPPRESSION_REVOKED",
        entity_type="AlertSuppression",
        entity_id=s.id,
        metadata_json=json.dumps({
            "business_id": s.business_id,
            "anomaly_type": s.anomaly_type,
            "suppressed_hits": s.suppressed_hits,
        }),
    ))
    db.commit()
    return {"status": "revoked", "id": s.id}


@router.get("", response_model=List[AnomalyAlertOut])
def get_alerts(
    response: Response,
    scope: Optional[str] = Query(None, description="'personal' or 'all'"),
    search: Optional[str] = Query(None, description="Search by invoice number, taxpayer name/TIN, or anomaly type"),
    risk_level: Optional[str] = Query(None),
    anomaly_type: Optional[str] = Query(None),
    detection_method: Optional[str] = Query(None),
    alert_status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Retrieve filtered and paginated fiscal anomaly alerts."""
    query = db.query(AnomalyAlert).join(Transaction, Transaction.id == AnomalyAlert.transaction_id)
    query = query.join(Business, Business.id == Transaction.business_id)

    is_personal = (scope != "all") or (current_user.role not in ("Administrator", "Auditor"))
    if is_personal:
        query = query.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Transaction.invoice_number.ilike(s),
                Business.display_name.ilike(s),
                Business.business_reference.ilike(s),
                AnomalyAlert.anomaly_type.ilike(s),
                AnomalyAlert.explanation.ilike(s)
            )
        )
    if risk_level:
        query = query.filter(AnomalyAlert.risk_level == risk_level)
    if anomaly_type:
        query = query.filter(AnomalyAlert.anomaly_type == anomaly_type)
    if detection_method:
        query = query.filter(AnomalyAlert.detection_method == detection_method)
    if alert_status:
        query = query.filter(AnomalyAlert.alert_status == alert_status)

    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)

    offset = (page - 1) * page_size
    alerts = query.order_by(AnomalyAlert.created_at.desc()).offset(offset).limit(page_size).all()

    alert_ids = [a.id for a in alerts]
    case_map = {}
    if alert_ids:
        cases = db.query(Investigation).filter(Investigation.alert_id.in_(alert_ids)).all()
        for c in cases:
            case_map[c.alert_id] = c

    out = []
    for a in alerts:
        tx = a.transaction
        biz = tx.business if tx else None
        linked_case = case_map.get(a.id)

        out.append(AnomalyAlertOut(
            id=a.id,
            transaction_id=a.transaction_id,
            detection_method=a.detection_method,
            anomaly_type=a.anomaly_type,
            risk_score=a.risk_score,
            risk_level=a.risk_level,
            explanation=a.explanation,
            evidence_json=a.evidence_json,
            model_version=a.model_version,
            alert_status=a.alert_status,
            disposition=a.disposition,
            disposition_reason=a.disposition_reason,
            reviewed_by=a.reviewed_by,
            created_at=a.created_at,
            reviewed_at=a.reviewed_at,
            invoice_number=tx.invoice_number if tx else None,
            business_id=biz.id if biz else None,
            business_name=biz.display_name if biz else None,
            business_reference=biz.business_reference if biz else None,
            transaction_date=tx.transaction_date if tx else None,
            total_amount=float(tx.total_amount) if tx else None,
            case_id=linked_case.id if linked_case else None,
            case_reference=linked_case.case_reference if linked_case else None
        ))

    return out


@router.get("/{alert_id}", response_model=AnomalyAlertOut)
def get_alert(alert_id: str, db: Session = Depends(get_db), _user = Depends(get_current_user)):
    """Retrieve full details for a single anomaly alert."""
    a = db.query(AnomalyAlert).filter(AnomalyAlert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found")

    tx = a.transaction
    biz = tx.business if tx else None
    linked_case = db.query(Investigation).filter(Investigation.alert_id == a.id).first()

    return AnomalyAlertOut(
        id=a.id,
        transaction_id=a.transaction_id,
        detection_method=a.detection_method,
        anomaly_type=a.anomaly_type,
        risk_score=a.risk_score,
        risk_level=a.risk_level,
        explanation=a.explanation,
        evidence_json=a.evidence_json,
        model_version=a.model_version,
        alert_status=a.alert_status,
        disposition=a.disposition,
        disposition_reason=a.disposition_reason,
        reviewed_by=a.reviewed_by,
        created_at=a.created_at,
        reviewed_at=a.reviewed_at,
        invoice_number=tx.invoice_number if tx else None,
        business_id=biz.id if biz else None,
        business_name=biz.display_name if biz else None,
        business_reference=biz.business_reference if biz else None,
        transaction_date=tx.transaction_date if tx else None,
        total_amount=float(tx.total_amount) if tx else None,
        case_id=linked_case.id if linked_case else None,
        case_reference=linked_case.case_reference if linked_case else None
    )


@router.patch("/{alert_id}", response_model=AnomalyAlertOut)
def update_alert(
    alert_id: str,
    update_data: AlertUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """
    Update alert review status and analyst disposition.
    Closing an alert (`Resolved` or `Dismissed`) requires a `disposition`
    ('Confirmed Fraud', 'False Positive', or 'Legitimate Exception').
    When marking False Positive / Legitimate Exception, `suppress_for_vendor=True`
    creates an AlertSuppression so the same rule stops re-flagging this vendor.
    """
    a = db.query(AnomalyAlert).filter(AnomalyAlert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found")

    if update_data.disposition is not None and update_data.disposition not in VALID_DISPOSITIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid disposition. Choose one of: {sorted(VALID_DISPOSITIONS)}",
        )

    target_status = update_data.alert_status or a.alert_status
    effective_disposition = update_data.disposition or a.disposition
    if target_status in CLOSING_STATUSES and not effective_disposition:
        raise HTTPException(
            status_code=400,
            detail="Closing an alert requires a disposition: 'Confirmed Fraud', 'False Positive', or 'Legitimate Exception'.",
        )

    old_status = a.alert_status
    if update_data.alert_status:
        a.alert_status = update_data.alert_status
    if update_data.disposition:
        a.disposition = update_data.disposition
    if update_data.disposition_reason is not None:
        a.disposition_reason = update_data.disposition_reason.strip()
    a.reviewed_at = datetime.now(timezone.utc)
    a.reviewed_by = current_user.id

    suppression_id = None
    if update_data.suppress_for_vendor:
        tx = a.transaction
        if not tx:
            raise HTTPException(status_code=400, detail="Alert has no linked transaction to suppress")
        expires_at = None
        if update_data.suppress_days and update_data.suppress_days > 0:
            expires_at = datetime.now(timezone.utc) + timedelta(days=update_data.suppress_days)
        reason = (update_data.disposition_reason or f"Marked {effective_disposition or 'False Positive'} on {tx.invoice_number}").strip()

        # Reuse/refresh an existing active suppression for the same (user, business, anomaly_type)
        existing_sup = (
            db.query(AlertSuppression)
            .filter(AlertSuppression.user_id == tx.user_id)
            .filter(AlertSuppression.business_id == tx.business_id)
            .filter(AlertSuppression.anomaly_type == a.anomaly_type)
            .filter(AlertSuppression.is_active.is_(True))
            .first()
        )
        if existing_sup:
            existing_sup.reason = reason
            existing_sup.expires_at = expires_at
            suppression_id = existing_sup.id
        else:
            sup = AlertSuppression(
                user_id=tx.user_id,
                business_id=tx.business_id,
                anomaly_type=a.anomaly_type,
                reason=reason,
                created_by=current_user.id,
                source_alert_id=a.id,
                expires_at=expires_at,
            )
            db.add(sup)
            db.flush()
            suppression_id = sup.id

    audit = AuditLog(
        actor_id=current_user.id,
        action="ALERT_STATUS_UPDATE",
        entity_type="AnomalyAlert",
        entity_id=a.id,
        metadata_json=json.dumps({
            "old_status": old_status,
            "new_status": a.alert_status,
            "disposition": a.disposition,
            "disposition_reason": a.disposition_reason,
            "suppression_id": suppression_id,
        }),
    )
    db.add(audit)
    db.commit()

    return get_alert(alert_id, db, current_user)
