import csv
import io
from datetime import datetime, timezone
from typing import Optional, List, Any
from fastapi import APIRouter, Depends, Query, Response, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, or_
from app.db.session import get_db
from app.models.alert import AnomalyAlert
from app.models.transaction import Transaction
from app.models.business import Business
from app.models.investigation import Investigation
from app.models.audit_log import AuditLog
from app.api.deps import get_current_user

router = APIRouter(prefix="/reports", tags=["Reports"])

def sanitize_csv_cell(value: Any) -> str:
    """Protect against CSV / Spreadsheet formula injection (CWE-1236)."""
    s = str(value) if value is not None else ""
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s

@router.get("/summary")
def get_reports_summary(
    scope: Optional[str] = Query(None, description="'personal' or 'all'"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Aggregate fiscal intelligence and risk exposure summary report for the user's dedicated account."""
    is_personal = (scope != "all") or (current_user.role not in ("Administrator", "Auditor"))
    user_tx_filter = or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None))

    query = db.query(AnomalyAlert).join(Transaction, Transaction.id == AnomalyAlert.transaction_id)
    if is_personal:
        query = query.filter(user_tx_filter)
    if start_date:
        query = query.filter(Transaction.transaction_date >= start_date)
    if end_date:
        query = query.filter(Transaction.transaction_date <= end_date)

    total_alerts = query.count()

    # Financial exposure by risk level
    exp_q = db.query(
        AnomalyAlert.risk_level,
        func.count(AnomalyAlert.id).label("count"),
        func.sum(Transaction.total_amount).label("exposure_mwk")
    ).join(Transaction, Transaction.id == AnomalyAlert.transaction_id)
    if is_personal:
        exp_q = exp_q.filter(user_tx_filter)
    exposure_query = exp_q.group_by(AnomalyAlert.risk_level).all()

    exposure = [
        {
            "risk_level": r.risk_level,
            "count": r.count,
            "exposure_amount_mwk": float(r.exposure_mwk or 0.0)
        }
        for r in exposure_query
    ]

    # Top flagged businesses
    top_q = db.query(
        Business.business_reference,
        Business.display_name,
        func.count(AnomalyAlert.id).label("alert_count"),
        func.sum(Transaction.total_amount).label("total_flagged_amount")
    ).join(Transaction, Transaction.business_id == Business.id)\
     .join(AnomalyAlert, AnomalyAlert.transaction_id == Transaction.id)
    if is_personal:
        top_q = top_q.filter(user_tx_filter)
    top_taxpayers = top_q.group_by(Business.id)\
     .order_by(desc("alert_count"))\
     .limit(5).all()

    taxpayers = [
        {
            "business_reference": t.business_reference,
            "business_name": t.display_name,
            "alert_count": t.alert_count,
            "total_flagged_mwk": float(t.total_flagged_amount or 0.0)
        }
        for t in top_taxpayers
    ]

    return {
        "report_generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "INDEPENDENT DEMONSTRATION PROTOTYPE - SYNTHETIC DATA AUDIT",
        "total_alerts": total_alerts,
        "exposure_by_risk_level": exposure,
        "top_flagged_taxpayers": taxpayers
    }

@router.get("/alerts")
def export_alerts_report(
    export_format: str = Query("json", pattern="^(json|csv)$"),
    scope: Optional[str] = Query(None, description="'personal' or 'all'"),
    risk_level: Optional[str] = Query(None),
    anomaly_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Generate filtered alerts report with formula-injection-safe CSV export."""
    is_personal = (scope != "all") or (current_user.role not in ("Administrator", "Auditor"))
    query = db.query(AnomalyAlert).join(Transaction, Transaction.id == AnomalyAlert.transaction_id)\
                                  .join(Business, Business.id == Transaction.business_id)

    if is_personal:
        query = query.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))

    if risk_level:
        query = query.filter(AnomalyAlert.risk_level == risk_level)
    if anomaly_type:
        query = query.filter(AnomalyAlert.anomaly_type == anomaly_type)

    alerts = query.order_by(AnomalyAlert.risk_score.desc()).limit(1000).all()

    if export_format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "# DISCLAIMER: Malawi FiscalGuard Prototype - Demonstration Synthetic Data",
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            f"Requested By: {current_user.email}"
        ])
        writer.writerow([
            "Alert ID", "Business Reference", "Business Name", "Invoice Number",
            "Transaction Date", "Total Amount (MWK)", "Anomaly Type",
            "Detection Method", "Risk Score", "Risk Level", "Alert Status", "Explanation"
        ])
        for a in alerts:
            tx = a.transaction
            biz = tx.business if tx else None
            writer.writerow([
                sanitize_csv_cell(a.id),
                sanitize_csv_cell(biz.business_reference if biz else ""),
                sanitize_csv_cell(biz.display_name if biz else ""),
                sanitize_csv_cell(tx.invoice_number if tx else ""),
                sanitize_csv_cell(tx.transaction_date.strftime("%Y-%m-%d %H:%M:%S") if tx and tx.transaction_date else ""),
                sanitize_csv_cell(f"{float(tx.total_amount):.2f}" if tx else "0.00"),
                sanitize_csv_cell(a.anomaly_type),
                sanitize_csv_cell(a.detection_method),
                sanitize_csv_cell(a.risk_score),
                sanitize_csv_cell(a.risk_level),
                sanitize_csv_cell(a.alert_status),
                sanitize_csv_cell(a.explanation)
            ])

        # Record audit log
        audit = AuditLog(
            actor_id=current_user.id,
            action="REPORT_EXPORT_CSV",
            entity_type="Report",
            entity_id="alerts",
            metadata_json=f'{{"records_exported": {len(alerts)}}}'
        )
        db.add(audit)
        db.commit()

        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=fiscalguard-alerts-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}.csv"}
        )

    # JSON response
    return [
        {
            "id": a.id,
            "business_reference": a.transaction.business.business_reference if a.transaction and a.transaction.business else None,
            "business_name": a.transaction.business.display_name if a.transaction and a.transaction.business else None,
            "invoice_number": a.transaction.invoice_number if a.transaction else None,
            "total_amount": float(a.transaction.total_amount) if a.transaction else None,
            "anomaly_type": a.anomaly_type,
            "detection_method": a.detection_method,
            "risk_score": a.risk_score,
            "risk_level": a.risk_level,
            "alert_status": a.alert_status,
            "created_at": a.created_at
        }
        for a in alerts
    ]

@router.get("/investigations")
def export_investigations_report(db: Session = Depends(get_db), _user = Depends(get_current_user)):
    """Summary of investigation case resolution times and outcomes."""
    cases = db.query(Investigation).all()
    by_status = {}
    for c in cases:
        by_status[c.status] = by_status.get(c.status, 0) + 1

    return {
        "total_cases": len(cases),
        "status_distribution": by_status,
        "cases": [
            {
                "case_reference": c.case_reference,
                "status": c.status,
                "priority": c.priority,
                "assigned_to": c.assignee.full_name if c.assignee else "Unassigned",
                "created_at": c.created_at,
                "closed_at": c.closed_at
            }
            for c in cases
        ]
    }
