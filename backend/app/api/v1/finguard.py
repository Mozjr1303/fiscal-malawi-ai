"""
FINGUARD AI — Unified Backend Endpoints for the 15 Banking Fraud Intelligence Modules
(Sections 4.1 - 4.15, 7.3 Experimental Model Comparison, and 8.1 Scenario Simulator).
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import random
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role, require_write_access
from app.db.session import get_db
from app.detection.engine import combine_calibrated_risk, detection_engine, risk_band_for_score
from app.detection.features import compute_transaction_features
from app.detection.rules import rule_engine
from app.detection.trainer import hybrid_bundle, train_and_evaluate_hybrid_suite
from app.models.alert import AnomalyAlert
from app.models.audit_log import AuditLog
from app.models.business import Business
from app.models.finguard import ModelVersion, NotificationRecord, RuleDefinition, TransactionScore
from app.models.investigation import Investigation
from app.models.system_setting import SystemSetting
from app.models.transaction import Transaction
from app.models.user import User

router = APIRouter(prefix="/finguard", tags=["FinGuard AI Modules"])


def _scope_filter(user: User, scope: Optional[str]):
    is_personal = (scope != "all") or (user.role not in ("Administrator", "Auditor"))
    return is_personal


def _scoped_tx_query(db: Session, user: User, scope: Optional[str]):
    q = db.query(Transaction).join(Business, Business.id == Transaction.business_id)
    if _scope_filter(user, scope):
        q = q.filter(or_(Transaction.user_id == user.id, Transaction.user_id.is_(None)))
    return q


def sync_rule_definitions_and_models(db: Session) -> None:
    """Idempotently populate RuleDefinition & initial ModelVersion records from real code/evaluation."""
    default_rules = [
        ("RULE-ARITH-001", "Arithmetic Consistency", "abs(total - (subtotal + fee)) > tolerance", 1.0, "High"),
        ("RULE-DUP-003", "Duplicate Reference Check", "(customer_id, reference) exists in ledger or batch", 1.0, "Critical"),
        ("RULE-PAY-004", "Payment Settlement Variance", "abs(total - payment_amount) > payment_tolerance_pct * total", 0.01, "High"),
        ("RULE-PAY-005", "High-Value Missing Payment Ref", "total > high_value_threshold_mwk AND payment_reference IS NULL", 100000.0, "Medium"),
        ("RULE-REF-006", "Negative Value / Reversal Check", "total < 0 OR subtotal < 0", 0.0, "Medium"),
        ("RULE-STAT-007", "Extreme Customer Median Multiple", "total > customer_median * large_invoice_multiplier AND total > 500k", 6.0, "High"),
        ("RULE-ZERO-ORD-CREDIT-008", "Zero Value With Active Payment", "total == 0 AND payment_amount > 0", 0.0, "Critical"),
        ("RULE-HIGH-CREDIT-RATIO-009", "Excessive Payment-to-Order Ratio", "payment_amount / total > credit_ratio_multiple", 2.0, "High"),
        ("RULE-WEEKEND-ORDER-010", "High-Value Weekend Activity", "weekday >= 5 AND total > 2,000,000 MWK", 2000000.0, "Medium"),
        ("RULE-ROUND-AMOUNT-011", "Round-Figure Structuring", "total >= round_min AND total % round_multiple == 0", 50000.0, "Medium"),
        ("RULE-VENDOR-ZSCORE-012", "Historical Baseline Z-Score Spike", "(total - mean) / std >= zscore_threshold", 3.0, "High"),
        ("RULE-VEL-013", "High-Frequency Velocity Burst (1h)", "customer transactions_1h >= 3", 3.0, "High"),
    ]
    existing_rules = {r.rule_id for r in db.query(RuleDefinition).all()}
    added = False
    for rid, name, cond, thresh, sev in default_rules:
        if rid not in existing_rules:
            db.add(RuleDefinition(
                rule_id=rid,
                name=name,
                condition_summary=cond,
                threshold_value=thresh,
                severity=sev,
                version="v2.0",
                enabled=rid not in rule_engine.disabled_rules,
            ))
            added = True

    if db.query(ModelVersion).count() == 0:
        bundle = hybrid_bundle.ensure_loaded()
        ev = bundle.get("evaluation", {})
        ds = ev.get("dataset", "Synthetic Banking Stream")
        split = ev.get("split_strategy", "Chronological 60/20/20")
        specs = [
            ("lr-baseline-v2.0", "Logistic Regression (Baseline)", ev.get("logistic_regression", {}), "Approved", False),
            ("rf-supervised-v2.0", "Random Forest Classifier", ev.get("random_forest", {}), "Approved", True),
            ("iforest-unsupervised-v2.0", "Isolation Forest (Anomaly)", ev.get("isolation_forest", {}), "Approved", True),
            ("hybrid-calibrated-v2.0", "Hybrid Calibrated Ensemble (RF + Iso + Behaviour + Rules)", ev.get("hybrid_combined", {}), "Approved", True),
        ]
        for ver, alg, metrics, approval, active in specs:
            db.add(ModelVersion(
                version=ver,
                algorithm=alg,
                training_dataset=ds,
                split_strategy=split,
                parameters_json=json.dumps({"features": 10, "scaler": "StandardScaler (fit on train only)", "class_weight": "balanced"}),
                metrics_json=json.dumps(metrics),
                threshold=float(metrics.get("threshold", 0.5)),
                approval_status=approval,
                is_active=active,
            ))
        added = True

    if added:
        db.commit()


# ---------------------------------------------------------------------------
# 4.1 Overview (Real DB KPIs, 7-day trend, latest activity, work queue)
# ---------------------------------------------------------------------------
@router.get("/overview")
def get_finguard_overview(
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sync_rule_definitions_and_models(db)
    is_personal = _scope_filter(user=current_user, scope=scope)
    tx_q = _scoped_tx_query(db, current_user, scope)
    txs = tx_q.order_by(Transaction.transaction_date.desc()).all()
    tx_ids = [t.id for t in txs]

    alerts_q = db.query(AnomalyAlert).join(Transaction, Transaction.id == AnomalyAlert.transaction_id)
    if is_personal:
        alerts_q = alerts_q.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))
    alerts = alerts_q.all()

    high_risk_alerts = sum(1 for a in alerts if a.risk_level in ("High", "Critical") and a.alert_status in ("New", "Investigating"))
    confirmed_fraud = sum(1 for a in alerts if a.disposition == "Confirmed Fraud")
    false_positives = sum(1 for a in alerts if a.disposition == "False Positive")

    case_q = db.query(Investigation).join(AnomalyAlert, AnomalyAlert.id == Investigation.alert_id).join(
        Transaction, Transaction.id == AnomalyAlert.transaction_id
    )
    if is_personal:
        case_q = case_q.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))
    open_cases = case_q.filter(Investigation.status.in_(["New", "Under Review", "Escalated"])).count()

    scores = {}
    if tx_ids:
        for s in db.query(TransactionScore).filter(TransactionScore.transaction_id.in_(tx_ids[:500])).all():
            scores[s.transaction_id] = s

    # Build real date-grouped activity & risk trend
    by_day: Dict[str, Dict[str, Any]] = {}
    for t in txs:
        d = t.transaction_date.strftime("%Y-%m-%d")
        bucket = by_day.setdefault(d, {"date": d, "label": t.transaction_date.strftime("%b %d"), "transactions": 0, "flagged": 0, "avg_risk": 0.0, "_risk_sum": 0.0})
        bucket["transactions"] += 1
        if t.validation_status == "Flagged":
            bucket["flagged"] += 1
        sc = scores.get(t.id)
        bucket["_risk_sum"] += sc.combined_risk if sc else (70.0 if t.validation_status == "Flagged" else 12.0)

    trend = []
    for k in sorted(by_day.keys())[-10:]:
        b = by_day[k]
        b["avg_risk"] = round(b["_risk_sum"] / max(1, b["transactions"]), 1)
        del b["_risk_sum"]
        trend.append(b)

    latest_activity = []
    for t in txs[:6]:
        sc = scores.get(t.id)
        band = sc.risk_band if sc else ("High priority" if t.validation_status == "Flagged" else "Low priority")
        latest_activity.append({
            "id": t.id,
            "reference": t.invoice_number,
            "customer": t.business.display_name if t.business else "Customer",
            "amount": float(t.total_amount),
            "currency": t.currency,
            "status": "Review" if t.validation_status == "Flagged" else "Normal",
            "risk_band": band,
            "combined_risk": sc.combined_risk if sc else (75.0 if t.validation_status == "Flagged" else 10.0),
            "channel": getattr(t, "channel", "mobile"),
            "timestamp": t.transaction_date.isoformat(),
        })

    work_queue = []
    for t in txs[:12]:
        sc = scores.get(t.id)
        work_queue.append({
            "id": t.id,
            "reference": t.invoice_number,
            "customer": t.business.display_name if t.business else "Customer",
            "customer_ref": t.business.business_reference if t.business else "",
            "account_id": getattr(t, "account_id", None) or "ACC-****-0001",
            "amount": float(t.total_amount),
            "currency": t.currency,
            "channel": getattr(t, "channel", "mobile"),
            "transaction_type": getattr(t, "transaction_type", "transfer"),
            "combined_risk": sc.combined_risk if sc else (75.0 if t.validation_status == "Flagged" else 10.0),
            "risk_band": sc.risk_band if sc else ("High priority" if t.validation_status == "Flagged" else "Low priority"),
            "status": t.validation_status,
            "is_synthetic": bool(getattr(t, "is_synthetic", 0)),
        })

    active_models = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).count()
    return {
        "kpis": {
            "total_records": len(txs),
            "high_risk": high_risk_alerts,
            "open_cases": open_cases,
            "confirmed_fraud": confirmed_fraud,
            "false_positives": false_positives,
            "model_health": "Good" if active_models > 0 else "Degraded",
            "total_volume_mwk": round(sum(float(t.total_amount) for t in txs), 2),
        },
        "activity_trend": trend,
        "latest_activity": latest_activity,
        "work_queue": work_queue,
        "scope": "personal" if is_personal else "all",
    }


# ---------------------------------------------------------------------------
# 4.4 Unsupervised Anomaly Detection
# ---------------------------------------------------------------------------
@router.get("/anomaly-detection")
def get_anomaly_detection_view(
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = (
        db.query(TransactionScore, Transaction, Business)
        .join(Transaction, Transaction.id == TransactionScore.transaction_id)
        .join(Business, Business.id == Transaction.business_id)
    )
    if _scope_filter(current_user, scope):
        q = q.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))
    rows = q.order_by(TransactionScore.anomaly_score.desc()).limit(100).all()

    records = []
    for sc, tx, biz in rows:
        feats = json.loads(sc.features_json) if sc.features_json else {}
        reasons = json.loads(sc.reasons_json) if sc.reasons_json else []
        records.append({
            "transaction_id": tx.id,
            "reference": tx.invoice_number,
            "customer_ref": biz.business_reference,
            "customer_name": biz.display_name,
            "amount": float(tx.total_amount),
            "expected_median": feats.get("customer_median", 0.0),
            "anomaly_score": sc.anomaly_score,
            "anomaly_raw": sc.anomaly_raw,
            "model_version": sc.model_version,
            "outlier_features": {
                "amount_vs_median": feats.get("amount_vs_customer_median", 1.0),
                "transactions_1h": feats.get("transactions_1h", 0),
                "hour_of_day": feats.get("hour_of_day", 12),
                "new_recipient": bool(feats.get("new_recipient", 0)),
                "channel_change": bool(feats.get("channel_change", 0)),
            },
            "reasons": reasons,
            "timestamp": tx.transaction_date.isoformat(),
        })

    outliers = [r for r in records if r["anomaly_score"] >= 60.0]
    return {
        "notice": "An anomaly score measures statistical unusualness only. Anomaly does not equal confirmed fraud.",
        "total_scored": len(records),
        "outliers_count": len(outliers),
        "avg_anomaly_score": round(sum(r["anomaly_score"] for r in records) / max(1, len(records)), 1),
        "records": records,
    }


# ---------------------------------------------------------------------------
# 4.5 Customer Behaviour Analytics (Module 4.5)
# ---------------------------------------------------------------------------
@router.get("/behaviour-analytics")
def get_behaviour_analytics(
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    txs = _scoped_tx_query(db, current_user, scope).order_by(Transaction.transaction_date.asc()).all()
    by_cust: Dict[str, List[Transaction]] = defaultdict(list)
    for t in txs:
        by_cust[t.business_id].append(t)

    tx_ids = [t.id for t in txs]
    score_map = {
        s.transaction_id: s
        for s in db.query(TransactionScore).filter(TransactionScore.transaction_id.in_(tx_ids or ["__none__"])).all()
    }

    profiles = []
    for bid, clist in by_cust.items():
        biz = clist[0].business
        amts = sorted(float(t.total_amount) for t in clist)
        hours = [t.transaction_date.hour for t in clist]
        channels = Counter(getattr(t, "channel", "mobile") for t in clist)
        recipients = {getattr(t, "recipient_id", None) or t.payment_reference for t in clist if (getattr(t, "recipient_id", None) or t.payment_reference)}
        latest = clist[-1]
        latest_score = score_map.get(latest.id)
        sufficient = len(clist) >= 3
        profiles.append({
            "customer_id": biz.id,
            "customer_ref": biz.business_reference,
            "customer_name": biz.display_name,
            "sample_count": len(clist),
            "profile_status": "AVAILABLE" if sufficient else "INSUFFICIENT_HISTORY",
            "history_window": f"{clist[0].transaction_date.strftime('%Y-%m-%d')} to {clist[-1].transaction_date.strftime('%Y-%m-%d')}",
            "min_amount": round(amts[0], 2),
            "median_amount": round(amts[len(amts) // 2], 2),
            "max_amount": round(amts[-1], 2),
            "typical_hours": f"{min(hours):02d}:00–{max(hours):02d}:59" if hours else "N/A",
            "usual_channel": channels.most_common(1)[0][0] if channels else "N/A",
            "known_recipients_count": len(recipients),
            "latest_behaviour_score": latest_score.behaviour_score if latest_score else None,
            "latest_risk_band": latest_score.risk_band if latest_score else "Low priority",
        })

    profiles.sort(key=lambda p: (p["latest_behaviour_score"] or -1, p["sample_count"]), reverse=True)
    return {
        "total_profiles": len(profiles),
        "sufficient_history_profiles": sum(1 for p in profiles if p["profile_status"] == "AVAILABLE"),
        "profiles": profiles,
    }


# ---------------------------------------------------------------------------
# 4.6 Risk Analytics (Module 4.6)
# ---------------------------------------------------------------------------
@router.get("/risk-analytics")
def get_risk_analytics(
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    is_personal = _scope_filter(current_user, scope)
    txs = _scoped_tx_query(db, current_user, scope).all()
    tx_ids = [t.id for t in txs]

    scores = db.query(TransactionScore).filter(TransactionScore.transaction_id.in_(tx_ids or ["__none__"])).all()
    score_map = {s.transaction_id: s for s in scores}

    alerts_q = db.query(AnomalyAlert).join(Transaction, Transaction.id == AnomalyAlert.transaction_id)
    if is_personal:
        alerts_q = alerts_q.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))
    alerts = alerts_q.all()

    by_channel: Dict[str, Dict[str, Any]] = {}
    by_type: Dict[str, Dict[str, Any]] = {}
    by_band = Counter()

    for t in txs:
        ch = getattr(t, "channel", "mobile") or "mobile"
        ttype = getattr(t, "transaction_type", "transfer") or "transfer"
        sc = score_map.get(t.id)
        risk_val = sc.combined_risk if sc else (70.0 if t.validation_status == "Flagged" else 12.0)
        band = sc.risk_band if sc else ("High priority" if t.validation_status == "Flagged" else "Low priority")
        by_band[band] += 1

        c_ent = by_channel.setdefault(ch, {"channel": ch, "count": 0, "flagged": 0, "_risk": 0.0})
        c_ent["count"] += 1
        c_ent["flagged"] += 1 if t.validation_status == "Flagged" else 0
        c_ent["_risk"] += risk_val

        t_ent = by_type.setdefault(ttype, {"transaction_type": ttype, "count": 0, "flagged": 0, "_risk": 0.0})
        t_ent["count"] += 1
        t_ent["flagged"] += 1 if t.validation_status == "Flagged" else 0
        t_ent["_risk"] += risk_val

    for d in list(by_channel.values()) + list(by_type.values()):
        d["avg_risk"] = round(d["_risk"] / max(1, d["count"]), 1)
        del d["_risk"]

    fp_by_day: Dict[str, Dict[str, Any]] = {}
    for a in alerts:
        day = a.created_at.strftime("%Y-%m-%d")
        ent = fp_by_day.setdefault(day, {"date": day, "total_alerts": 0, "confirmed_fraud": 0, "false_positives": 0})
        ent["total_alerts"] += 1
        if a.disposition == "Confirmed Fraud":
            ent["confirmed_fraud"] += 1
        elif a.disposition == "False Positive":
            ent["false_positives"] += 1

    return {
        "predictions_vs_confirmed": {
            "total_transactions": len(txs),
            "predicted_flagged": sum(1 for t in txs if t.validation_status == "Flagged"),
            "confirmed_fraud": sum(1 for a in alerts if a.disposition == "Confirmed Fraud"),
            "false_positives": sum(1 for a in alerts if a.disposition == "False Positive"),
            "unreviewed_alerts": sum(1 for a in alerts if not a.disposition),
        },
        "by_risk_band": [{"band": k, "count": v} for k, v in by_band.items()],
        "by_channel": list(by_channel.values()),
        "by_transaction_type": list(by_type.values()),
        "false_positive_trend": [fp_by_day[k] for k in sorted(fp_by_day.keys())[-14:]],
    }


# ---------------------------------------------------------------------------
# 4.7 AI Fraud Prediction (Detailed component breakdown & on-demand scoring)
# ---------------------------------------------------------------------------
@router.get("/predictions")
def list_ai_predictions(
    scope: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = (
        db.query(TransactionScore, Transaction, Business)
        .join(Transaction, Transaction.id == TransactionScore.transaction_id)
        .join(Business, Business.id == Transaction.business_id)
    )
    if _scope_filter(current_user, scope):
        q = q.filter(or_(Transaction.user_id == current_user.id, Transaction.user_id.is_(None)))
    rows = q.order_by(TransactionScore.combined_risk.desc()).limit(limit).all()

    return {
        "weights": {"supervised_rf": 0.35, "isolation_forest": 0.25, "behavioural": 0.20, "rules": 0.20},
        "risk_bands": [
            {"range": "0–29", "band": "Low priority"},
            {"range": "30–59", "band": "Review"},
            {"range": "60–79", "band": "High priority"},
            {"range": "80–100", "band": "Urgent review"},
        ],
        "predictions": [
            {
                "transaction_id": tx.id,
                "reference": tx.invoice_number,
                "customer_name": biz.display_name,
                "amount": float(tx.total_amount),
                "currency": tx.currency,
                "fraud_probability": sc.fraud_probability,
                "fraud_score": sc.fraud_score,
                "anomaly_score": sc.anomaly_score,
                "behaviour_score": sc.behaviour_score,
                "behaviour_status": sc.behaviour_status,
                "rule_score": sc.rule_score,
                "combined_risk": sc.combined_risk,
                "risk_band": sc.risk_band,
                "model_version": sc.model_version,
                "reasons": json.loads(sc.reasons_json) if sc.reasons_json else [],
                "features": json.loads(sc.features_json) if sc.features_json else {},
                "timestamp": tx.transaction_date.isoformat(),
            }
            for sc, tx, biz in rows
        ],
    }


class LiveScoreRequest(BaseModel):
    customer_reference: str = Field(..., min_length=2)
    amount: float = Field(..., gt=0)
    channel: str = Field("mobile")
    transaction_type: str = Field("transfer")
    recipient_id: Optional[str] = None
    timestamp: Optional[str] = None


@router.post("/score-transaction")
def score_hypothetical_transaction(
    payload: LiveScoreRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Evaluate a single transaction through the 7-step pipeline without persisting it."""
    biz = db.query(Business).filter(Business.business_reference == payload.customer_reference.strip()).first()
    past_recs: List[Dict[str, Any]] = []
    if biz:
        hist = (
            db.query(Transaction)
            .filter(Transaction.business_id == biz.id)
            .order_by(Transaction.transaction_date.asc())
            .all()
        )
        for h in hist:
            past_recs.append({
                "amount": float(h.total_amount),
                "timestamp": h.transaction_date,
                "channel": getattr(h, "channel", "mobile"),
                "recipient_id": getattr(h, "recipient_id", None) or h.payment_reference,
            })

    ts = datetime.now(timezone.utc)
    if payload.timestamp:
        try:
            ts = datetime.fromisoformat(payload.timestamp.replace("Z", "+00:00"))
        except ValueError:
            pass

    feats, beh_score, beh_status, beh_reasons = compute_transaction_features(
        amount=payload.amount,
        timestamp=ts,
        channel=payload.channel,
        recipient_id=payload.recipient_id,
        past_records=past_recs,
    )
    bundle_res = hybrid_bundle.score_feature_vector(feats)
    combined_risk = combine_calibrated_risk(
        fraud_score=bundle_res["fraud_score"],
        anomaly_score=bundle_res["anomaly_score"],
        behaviour_score=beh_score,
        rule_score=0.0,
    )
    return {
        "estimate_disclaimer": "Calibrated prototype risk score for prioritising review — not a confirmed fraud determination.",
        "fraud_probability": bundle_res["fraud_probability"],
        "fraud_score": bundle_res["fraud_score"],
        "baseline_lr_probability": bundle_res["baseline_lr_probability"],
        "anomaly_score": bundle_res["anomaly_score"],
        "behaviour_score": beh_score,
        "behaviour_status": beh_status,
        "combined_risk": combined_risk,
        "risk_band": risk_band_for_score(combined_risk),
        "threshold": bundle_res["rf_threshold"],
        "model_version": bundle_res["model_version"],
        "reasons": beh_reasons,
        "features": feats,
    }


# ---------------------------------------------------------------------------
# 4.8 Customer Management & 4.9 Account Monitoring
# ---------------------------------------------------------------------------
@router.get("/customers")
def get_pseudonymous_customers(
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    txs = _scoped_tx_query(db, current_user, scope).all()
    by_cust: Dict[str, List[Transaction]] = defaultdict(list)
    for t in txs:
        by_cust[t.business_id].append(t)

    customers = []
    for bid, clist in by_cust.items():
        biz = clist[0].business
        accounts = sorted({getattr(t, "account_id", None) or f"ACC-****-{biz.business_reference[-4:]}" for t in clist})
        channels = sorted({getattr(t, "channel", "mobile") for t in clist})
        flagged = sum(1 for t in clist if t.validation_status == "Flagged")
        customers.append({
            "id": biz.id,
            "customer_ref": biz.business_reference,
            "display_label": biz.display_name,
            "category": biz.business_category,
            "linked_accounts": accounts,
            "known_channels": channels,
            "privacy_consent_status": "Pseudonymised / Prototype Consent",
            "transaction_count": len(clist),
            "flagged_count": flagged,
            "total_volume_mwk": round(sum(float(t.total_amount) for t in clist), 2),
        })
    customers.sort(key=lambda c: c["flagged_count"], reverse=True)
    return {"customers": customers}


@router.get("/accounts")
def get_monitored_accounts(
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    txs = _scoped_tx_query(db, current_user, scope).order_by(Transaction.transaction_date.desc()).all()
    by_acc: Dict[str, List[Transaction]] = defaultdict(list)
    for t in txs:
        acc = getattr(t, "account_id", None) or f"ACC-****-{t.business.business_reference[-4:]}"
        by_acc[acc].append(t)

    now = datetime.now(timezone.utc)
    accounts = []
    for acc_id, alist in by_acc.items():
        beneficiaries = sorted({getattr(t, "recipient_id", None) or t.payment_reference for t in alist if (getattr(t, "recipient_id", None) or t.payment_reference)})
        flagged = sum(1 for t in alist if t.validation_status == "Flagged")
        recent_24h = [t for t in alist if (now - (t.transaction_date if t.transaction_date.tzinfo else t.transaction_date.replace(tzinfo=timezone.utc))).total_seconds() <= 86400]
        accounts.append({
            "account_id": acc_id,
            "customer_ref": alist[0].business.business_reference,
            "customer_name": alist[0].business.display_name,
            "transaction_count": len(alist),
            "velocity_24h_count": len(recent_24h),
            "volume_24h_mwk": round(sum(float(t.total_amount) for t in recent_24h), 2),
            "linked_beneficiaries": beneficiaries[:6],
            "flagged_count": flagged,
            "risk_status": "Elevated" if flagged > 0 else "Normal",
            "last_activity": alist[0].transaction_date.isoformat(),
        })
    accounts.sort(key=lambda a: (a["flagged_count"], a["velocity_24h_count"]), reverse=True)
    return {"accounts": accounts}


# ---------------------------------------------------------------------------
# 4.11 AI Model Management & Genuine Experimental Comparison (Sec 7.3)
# ---------------------------------------------------------------------------
@router.get("/models")
def list_model_versions(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    sync_rule_definitions_and_models(db)
    rows = db.query(ModelVersion).order_by(ModelVersion.created_at.desc()).all()
    bundle = hybrid_bundle.ensure_loaded()
    return {
        "models": [
            {
                "id": m.id,
                "version": m.version,
                "algorithm": m.algorithm,
                "training_dataset": m.training_dataset,
                "split_strategy": m.split_strategy,
                "parameters": json.loads(m.parameters_json) if m.parameters_json else {},
                "metrics": json.loads(m.metrics_json) if m.metrics_json else {},
                "threshold": m.threshold,
                "approval_status": m.approval_status,
                "is_active": m.is_active,
                "created_at": m.created_at.isoformat(),
            }
            for m in rows
        ],
        "feature_importances": bundle.get("evaluation", {}).get("feature_importances", {}),
    }


@router.post("/models/train-benchmark")
def run_chronological_benchmark_training(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["Administrator"])),
):
    """Run fresh 60/20/20 chronological split training & held-out test evaluation."""
    res = train_and_evaluate_hybrid_suite()
    hybrid_bundle.reload(res)

    # Update persisted ModelVersion metrics
    mapping = {
        "lr-baseline-v2.0": res["logistic_regression"],
        "rf-supervised-v2.0": res["random_forest"],
        "iforest-unsupervised-v2.0": res["isolation_forest"],
        "hybrid-calibrated-v2.0": res["hybrid_combined"],
    }
    for ver, metrics in mapping.items():
        mv = db.query(ModelVersion).filter(ModelVersion.version == ver).first()
        if mv:
            mv.metrics_json = json.dumps(metrics)
            mv.split_strategy = res["split_strategy"]
            mv.threshold = float(metrics.get("threshold", mv.threshold))

    db.add(AuditLog(
        actor_id=admin.id,
        action="MODEL_BENCHMARK_RETRAIN",
        entity_type="ModelVersion",
        entity_id="hybrid-calibrated-v2.0",
        metadata_json=json.dumps({"split": res["split_strategy"], "rf_f1": res["random_forest"]["f1_score"]}),
    ))
    db.commit()
    return {"status": "completed", "evaluation": res}


class ModelApprovalPayload(BaseModel):
    approval_status: str = Field(..., pattern="^(Approved|Candidate|Archived)$")
    is_active: bool = True


@router.patch("/models/{model_id}/approve")
def update_model_approval(
    model_id: str,
    payload: ModelApprovalPayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["Administrator"])),
):
    mv = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if not mv:
        raise HTTPException(status_code=404, detail="Model version not found")
    mv.approval_status = payload.approval_status
    mv.is_active = payload.is_active
    db.add(AuditLog(
        actor_id=admin.id,
        action="MODEL_APPROVAL_UPDATE",
        entity_type="ModelVersion",
        entity_id=mv.id,
        metadata_json=json.dumps({"version": mv.version, "approval_status": mv.approval_status, "is_active": mv.is_active}),
    ))
    db.commit()
    return {"status": "updated", "version": mv.version, "approval_status": mv.approval_status, "is_active": mv.is_active}


# ---------------------------------------------------------------------------
# 4.13 Rules Engine Governance
# ---------------------------------------------------------------------------
@router.get("/rules")
def list_configurable_rules(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    sync_rule_definitions_and_models(db)
    rows = db.query(RuleDefinition).order_by(RuleDefinition.rule_id.asc()).all()
    return {
        "rules": [
            {
                "id": r.id,
                "rule_id": r.rule_id,
                "name": r.name,
                "condition_summary": r.condition_summary,
                "threshold_value": r.threshold_value,
                "severity": r.severity,
                "version": r.version,
                "enabled": r.enabled,
                "updated_by": r.updated_by,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


class RuleUpdatePayload(BaseModel):
    enabled: Optional[bool] = None
    threshold_value: Optional[float] = None
    severity: Optional[str] = None
    reason: str = Field(..., min_length=3, description="Governance reason required for rule modifications")


@router.patch("/rules/{rule_id}")
def update_configurable_rule(
    rule_id: str,
    payload: RuleUpdatePayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["Administrator"])),
):
    sync_rule_definitions_and_models(db)
    r = db.query(RuleDefinition).filter(RuleDefinition.rule_id == rule_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Rule not found")

    if payload.enabled is not None:
        r.enabled = payload.enabled
    if payload.threshold_value is not None:
        r.threshold_value = payload.threshold_value
    if payload.severity is not None:
        r.severity = payload.severity
    r.updated_by = admin.full_name or admin.email

    # Synchronize with live rule_engine and persisted SystemSetting
    if not r.enabled:
        rule_engine.disabled_rules.add(r.rule_id)
    else:
        rule_engine.disabled_rules.discard(r.rule_id)

    cfg = db.query(SystemSetting).filter(SystemSetting.key == "global").first()
    if cfg:
        cfg.disabled_rules_json = json.dumps(sorted(rule_engine.disabled_rules))
        if r.rule_id == "RULE-PAY-005" and payload.threshold_value is not None:
            cfg.high_value_threshold_mwk = payload.threshold_value
            rule_engine.high_value_threshold_mwk = payload.threshold_value

    db.add(AuditLog(
        actor_id=admin.id,
        action="RULE_CONFIG_UPDATE",
        entity_type="RuleDefinition",
        entity_id=r.rule_id,
        metadata_json=json.dumps({
            "enabled": r.enabled,
            "threshold_value": r.threshold_value,
            "severity": r.severity,
            "reason": payload.reason,
        }),
    ))
    db.commit()
    return {"status": "updated", "rule_id": r.rule_id, "enabled": r.enabled, "threshold_value": r.threshold_value}


# ---------------------------------------------------------------------------
# 4.15 Notifications Delivery & Acknowledgement
# ---------------------------------------------------------------------------
@router.get("/notifications")
def list_notifications(
    scope: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(NotificationRecord)
    if _scope_filter(current_user, scope):
        q = q.filter(or_(NotificationRecord.user_id == current_user.id, NotificationRecord.user_id.is_(None)))
    rows = q.order_by(NotificationRecord.created_at.desc()).limit(60).all()
    return {
        "notifications": [
            {
                "id": n.id,
                "alert_id": n.alert_id,
                "target_role": n.target_role,
                "channel": n.channel,
                "delivery_status": n.delivery_status,
                "title": n.title,
                "message": n.message,
                "risk_band": n.risk_band,
                "acknowledged_by": n.acknowledged_by,
                "acknowledged_at": n.acknowledged_at.isoformat() if n.acknowledged_at else None,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ]
    }


@router.post("/notifications/{notif_id}/acknowledge")
def acknowledge_notification(
    notif_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_write_access),
):
    n = db.query(NotificationRecord).filter(NotificationRecord.id == notif_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.delivery_status = "Acknowledged"
    n.acknowledged_by = current_user.full_name or current_user.email
    n.acknowledged_at = datetime.now(timezone.utc)
    db.add(AuditLog(
        actor_id=current_user.id,
        action="NOTIFICATION_ACKNOWLEDGED",
        entity_type="NotificationRecord",
        entity_id=n.id,
        metadata_json=json.dumps({"alert_id": n.alert_id, "title": n.title}),
    ))
    db.commit()
    return {"status": "Acknowledged", "id": n.id, "acknowledged_by": n.acknowledged_by}
