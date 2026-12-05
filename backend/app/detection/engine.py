import json
from typing import List, Dict, Any, Optional, Set, Tuple
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.transaction import Transaction
from app.models.business import Business
from app.models.alert import AnomalyAlert
from app.models.alert_suppression import AlertSuppression
from app.models.finguard import TransactionScore, NotificationRecord
from app.detection.rules import rule_engine, RuleViolation
from app.detection.isolation_forest import ml_detector, get_detector_for_user
from app.detection.features import compute_transaction_features, as_utc
from app.detection.trainer import hybrid_bundle
from app.core.events import event_broker


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def risk_band_for_score(score: float) -> str:
    if score >= 80.0:
        return "Urgent review"
    if score >= 60.0:
        return "High priority"
    if score >= 30.0:
        return "Review"
    return "Low priority"


def combine_calibrated_risk(
    fraud_score: float,
    anomaly_score: float,
    behaviour_score: Optional[float],
    rule_score: float,
) -> float:
    """
    Documented calibrated risk formula (FinGuard AI Section 3.8):
    combined_risk = w1 * fraud_score + w2 * anomaly_score + w3 * behaviour_score + w4 * rule_score.
    When customer history is insufficient (`behaviour_score is None`), weights re-normalise over
    available signals without inventing a fake behavioural score.
    """
    if behaviour_score is not None:
        w1, w2, w3, w4 = 0.35, 0.25, 0.20, 0.20
        comb = (w1 * fraud_score) + (w2 * anomaly_score) + (w3 * behaviour_score) + (w4 * rule_score)
    else:
        w1, w2, w4 = 0.44, 0.31, 0.25
        comb = (w1 * fraud_score) + (w2 * anomaly_score) + (w4 * rule_score)

    # Strong single deterministic violation should still surface for review
    if rule_score >= 80.0:
        comb = max(comb, 65.0)
    return round(min(100.0, max(0.0, comb)), 1)


class SuppressionIndex:
    """Active analyst suppressions, keyed by (ledger owner, business, anomaly type)."""

    def __init__(self, db: Session, user_ids: Set[Optional[str]], business_ids: Set[str]):
        self.now = datetime.now(timezone.utc)
        self._by_key: Dict[Tuple[Optional[str], str, str], AlertSuppression] = {}
        if not business_ids:
            return
        rows = (
            db.query(AlertSuppression)
            .filter(AlertSuppression.is_active.is_(True))
            .filter(AlertSuppression.business_id.in_(list(business_ids)))
            .all()
        )
        for s in rows:
            if s.user_id in user_ids and s.is_effective(self.now):
                self._by_key[(s.user_id, s.business_id, s.anomaly_type)] = s

    def check(self, user_id: Optional[str], business_id: str, anomaly_type: str) -> bool:
        s = self._by_key.get((user_id, business_id, anomaly_type))
        if s is None:
            return False
        s.suppressed_hits = (s.suppressed_hits or 0) + 1
        s.last_hit_at = self.now
        return True


def build_prior_invoice_index(db: Session, transactions: List[Transaction]) -> Dict[str, Dict[str, Any]]:
    if not transactions:
        return {}
    batch_ids = {t.id for t in transactions}
    user_ids = {t.user_id for t in transactions}
    inv_numbers = list({str(t.invoice_number).strip() for t in transactions if t.invoice_number})
    index: Dict[str, Dict[str, Any]] = {}

    for i in range(0, len(inv_numbers), 500):
        chunk = inv_numbers[i:i + 500]
        q = (
            db.query(Transaction, Business.business_reference)
            .join(Business, Business.id == Transaction.business_id)
            .filter(Transaction.invoice_number.in_(chunk))
        )
        non_null_users = [u for u in user_ids if u is not None]
        if None in user_ids and non_null_users:
            from sqlalchemy import or_
            q = q.filter(or_(Transaction.user_id.in_(non_null_users), Transaction.user_id.is_(None)))
        elif non_null_users:
            q = q.filter(Transaction.user_id.in_(non_null_users))
        else:
            q = q.filter(Transaction.user_id.is_(None))

        for tx, biz_ref in q.all():
            if tx.id in batch_ids:
                continue
            key = f"{tx.user_id}::{biz_ref}::{str(tx.invoice_number).strip()}"
            existing = index.get(key)
            if existing is None or _as_utc(tx.created_at) < existing["_created_at"]:
                index[key] = {
                    "id": tx.id,
                    "transaction_date": tx.transaction_date.strftime("%Y-%m-%d") if tx.transaction_date else None,
                    "total_amount": float(tx.total_amount),
                    "payment_reference": tx.payment_reference,
                    "_created_at": _as_utc(tx.created_at),
                }
    return index


def live_event_payload(tx: Transaction, tx_alerts: List[AnomalyAlert], score_rec: Optional[TransactionScore] = None) -> Dict[str, Any]:
    top = sorted(tx_alerts, key=lambda a: a.risk_score, reverse=True)[0] if tx_alerts else None
    return {
        "type": "transaction",
        "id": tx.id,
        "invoice_number": tx.invoice_number,
        "business_name": tx.business.display_name if tx.business else "Customer",
        "business_reference": tx.business.business_reference if tx.business else "N/A",
        "total_amount": float(tx.total_amount),
        "currency": tx.currency,
        "channel": getattr(tx, "channel", "mobile"),
        "transaction_type": getattr(tx, "transaction_type", "transfer"),
        "payment_reference": tx.payment_reference,
        "validation_status": tx.validation_status,
        "combined_risk": score_rec.combined_risk if score_rec else (top.risk_score if top else 0.0),
        "risk_band": score_rec.risk_band if score_rec else "Low priority",
        "source_system": getattr(tx, "source_system", None),
        "created_at": tx.created_at.isoformat() if tx.created_at else None,
        "transaction_date": tx.transaction_date.isoformat() if tx.transaction_date else None,
        "alert_count": len(tx_alerts),
        "top_anomaly_type": top.anomaly_type if top else None,
        "top_risk_level": top.risk_level if top else "Low",
        "top_risk_score": top.risk_score if top else 0.0,
        "top_explanation": top.explanation if top else "Passed rules, Isolation Forest, and behavioural checks.",
    }


class FiscalAnomalyEngine:
    """
    7-Step FinGuard AI Hybrid Detection Engine:
    Receive -> Validate -> Enrich (past-only profile) -> Score (Rules + RF + IsoForest + Behaviour)
    -> Combine (calibrated weights) -> Explain -> Create Alert & Role Notification.
    """

    def __init__(self):
        self.rules = rule_engine
        self.ml = ml_detector

    def run_detection_for_transactions(
        self,
        db: Session,
        transactions: List[Transaction],
        force_rerun: bool = False,
        publish_events: bool = True
    ) -> List[AnomalyAlert]:
        if not transactions:
            return []

        # Preload full customer/business history (sorted chronologically) for past-only features
        biz_ids = list({t.business_id for t in transactions})
        tx_ids_set = {t.id for t in transactions}
        biz_stats: Dict[str, Dict[str, float]] = {}
        past_by_biz: Dict[str, List[Dict[str, Any]]] = {bid: [] for bid in biz_ids}

        if biz_ids:
            hist_rows = (
                db.query(Transaction)
                .filter(Transaction.business_id.in_(biz_ids))
                .order_by(Transaction.transaction_date.asc())
                .all()
            )
            for h in hist_rows:
                if h.id in tx_ids_set:
                    continue
                past_by_biz[h.business_id].append({
                    "id": h.id,
                    "amount": float(h.total_amount),
                    "timestamp": h.transaction_date,
                    "channel": getattr(h, "channel", "mobile"),
                    "recipient_id": getattr(h, "recipient_id", None) or h.payment_reference,
                })

        for bid in biz_ids:
            all_amounts = sorted(r["amount"] for r in past_by_biz.get(bid, []))
            if all_amounts:
                mid = len(all_amounts) // 2
                median_val = all_amounts[mid]
                mean_val = sum(all_amounts) / len(all_amounts)
                variance = sum((x - mean_val) ** 2 for x in all_amounts) / len(all_amounts)
                biz_stats[bid] = {
                    "median": median_val,
                    "median_total": median_val,
                    "mean": mean_val,
                    "std": variance ** 0.5,
                    "count": float(len(all_amounts)),
                }
            else:
                biz_stats[bid] = {"median": 50000.0, "median_total": 50000.0, "mean": 50000.0, "std": 10000.0, "count": 1.0}

        # Existing personal Isolation Forest fallback compatibility
        ml_inputs = []
        for t in transactions:
            b_info = biz_stats.get(t.business_id, {"median": 50000.0})
            ml_inputs.append({
                "total_amount": float(t.total_amount),
                "taxable_amount": float(t.taxable_amount),
                "vat_amount": float(t.vat_amount),
                "payment_amount": float(t.payment_amount) if t.payment_amount is not None else None,
                "payment_reference": t.payment_reference,
                "taxpayer_median": b_info.get("median", 50000.0),
            })

        try:
            owner_ids = {t.user_id for t in transactions}
            detector = get_detector_for_user(next(iter(owner_ids))) if len(owner_ids) == 1 else self.ml
            ml_results = detector.predict(ml_inputs)
        except Exception:
            ml_results = [None] * len(transactions)

        tx_ids = [t.id for t in transactions]
        existing_alerts_by_tx: Dict[str, List[AnomalyAlert]] = {}
        if not force_rerun:
            existing = db.query(AnomalyAlert).filter(AnomalyAlert.transaction_id.in_(tx_ids)).all()
            for a in existing:
                existing_alerts_by_tx.setdefault(a.transaction_id, []).append(a)

        existing_scores = {
            s.transaction_id: s
            for s in db.query(TransactionScore).filter(TransactionScore.transaction_id.in_(tx_ids)).all()
        }

        prior_index_raw = build_prior_invoice_index(db, transactions)
        suppressions = SuppressionIndex(db, {t.user_id for t in transactions}, set(biz_ids))

        # Sort batch chronologically so in-batch history accumulates accurately
        ordered_pairs = sorted(enumerate(transactions), key=lambda pair: as_utc(pair[1].transaction_date))
        new_alerts: List[AnomalyAlert] = []
        alerts_by_tx: Dict[str, List[AnomalyAlert]] = {}
        scores_by_tx: Dict[str, TransactionScore] = {}
        seen_invoices = set()

        for orig_idx, tx in ordered_pairs:
            curr_existing = existing_alerts_by_tx.get(tx.id, [])
            existing_types = {a.anomaly_type for a in curr_existing}

            # Step 3: Enrich using past records ONLY
            past_recs = past_by_biz.setdefault(tx.business_id, [])
            feats, behaviour_score, behaviour_status, beh_reasons = compute_transaction_features(
                amount=float(tx.total_amount),
                timestamp=tx.transaction_date,
                channel=getattr(tx, "channel", "mobile"),
                recipient_id=getattr(tx, "recipient_id", None) or tx.payment_reference,
                past_records=past_recs,
            )

            # Append current record after computing its features for subsequent records in batch
            past_recs.append({
                "id": tx.id,
                "amount": float(tx.total_amount),
                "timestamp": tx.transaction_date,
                "channel": getattr(tx, "channel", "mobile"),
                "recipient_id": getattr(tx, "recipient_id", None) or tx.payment_reference,
            })

            # Step 4a: Deterministic Rules
            biz_ref = getattr(tx.business, "business_reference", "") if tx.business else ""
            inv_key = f"{biz_ref}::{str(tx.invoice_number).strip()}"
            owner_key = f"{tx.user_id}::{inv_key}"
            prior = prior_index_raw.get(owner_key)
            if prior and tx.created_at and prior.get("_created_at") and _as_utc(tx.created_at) < prior["_created_at"]:
                prior = None
            prior_index = {inv_key: prior} if prior else None

            rule_violations = self.rules.evaluate_transaction(
                transaction=tx,
                business_history=biz_stats.get(tx.business_id, {}),
                seen_invoices_in_batch=seen_invoices,
                prior_invoice_index=prior_index,
            )
            seen_invoices.add(inv_key)

            # Additional velocity burst rule when customer history is available
            if feats["transactions_1h"] >= 3 and "RULE-VEL-013" not in self.rules.disabled_rules:
                rule_violations.append(RuleViolation(
                    rule_id="RULE-VEL-013",
                    rule_name="High-Frequency Velocity Burst (1h)",
                    risk_score=78.0,
                    risk_level="High",
                    explanation=f"Customer initiated {feats['transactions_1h']} prior transactions within 1 hour (24h volume MWK {feats['amount_sum_24h']:,.2f}).",
                    evidence={"transactions_1h": feats["transactions_1h"], "amount_sum_24h": feats["amount_sum_24h"]},
                    suggested_action="Verify customer device/channel and confirm rapid transfers were authorised.",
                ))

            # Step 4b: Calibrated Hybrid Supervised + Isolation Forest bundle
            bundle_res = hybrid_bundle.score_feature_vector(feats)
            ml_res = ml_results[orig_idx]
            anomaly_score = bundle_res["anomaly_score"]
            if ml_res and ml_res.is_anomaly:
                anomaly_score = max(anomaly_score, ml_res.ml_risk_score)

            rule_score = max((v.risk_score for v in rule_violations), default=0.0)
            combined_risk = combine_calibrated_risk(
                fraud_score=bundle_res["fraud_score"],
                anomaly_score=anomaly_score,
                behaviour_score=behaviour_score,
                rule_score=rule_score,
            )
            risk_band = risk_band_for_score(combined_risk)

            # Step 6: Build data-supported explanations
            reasons: List[str] = []
            for v in rule_violations:
                reasons.append(f"[{v.rule_id}] {v.explanation}")
            for br in beh_reasons:
                reasons.append(f"[Behaviour] {br}")
            if bundle_res["fraud_probability"] >= bundle_res["rf_threshold"]:
                reasons.append(f"[Random Forest] Supervised fraud probability {bundle_res['fraud_score']:.1f}% exceeds threshold ({bundle_res['rf_threshold']*100:.0f}%).")
            if anomaly_score >= 60.0:
                reasons.append(f"[Isolation Forest] Statistical outlier score {anomaly_score:.1f}/100 (anomaly signal, not proof of fraud).")

            # Persist TransactionScore
            score_rec = existing_scores.get(tx.id)
            if score_rec is None:
                score_rec = TransactionScore(transaction_id=tx.id)
                db.add(score_rec)
            score_rec.model_version = bundle_res["model_version"]
            score_rec.fraud_probability = bundle_res["fraud_probability"]
            score_rec.fraud_score = bundle_res["fraud_score"]
            score_rec.anomaly_score = anomaly_score
            score_rec.anomaly_raw = bundle_res["anomaly_raw"]
            score_rec.behaviour_score = behaviour_score
            score_rec.behaviour_status = behaviour_status
            score_rec.rule_score = rule_score
            score_rec.combined_risk = combined_risk
            score_rec.risk_band = risk_band
            score_rec.reasons_json = json.dumps(reasons)
            score_rec.features_json = json.dumps(feats)
            scores_by_tx[tx.id] = score_rec

            # Step 7: Create alerts for deterministic violations, significant ML/behaviour signals, or high combined risk
            raised_any = False
            created_tx_alerts: List[AnomalyAlert] = []

            for v in rule_violations:
                if v.rule_name in existing_types and not force_rerun:
                    raised_any = True
                    continue
                if suppressions.check(tx.user_id, tx.business_id, v.rule_name):
                    continue

                alert = AnomalyAlert(
                    transaction_id=tx.id,
                    detection_method="Deterministic Rule",
                    anomaly_type=v.rule_name,
                    risk_score=v.risk_score,
                    risk_level=v.risk_level,
                    explanation=v.explanation,
                    evidence_json=json.dumps({
                        "rule_id": v.rule_id,
                        "rule_name": v.rule_name,
                        "evidence": v.evidence,
                        "combined_risk": combined_risk,
                        "risk_band": risk_band,
                        "suggested_action": v.suggested_action,
                    }, default=str),
                    model_version="rule-engine-v2.0",
                    alert_status="New",
                )
                db.add(alert)
                new_alerts.append(alert)
                created_tx_alerts.append(alert)
                raised_any = True

            # Raise Hybrid / ML / Behaviour alert if combined_risk >= 60 or legacy ML outlier triggered and no rule already fired
            should_raise_ml = (ml_res and ml_res.is_anomaly) or (combined_risk >= 60.0 and not created_tx_alerts)
            if should_raise_ml:
                ml_anomaly_name = "Statistical Outlier (Isolation Forest)" if (ml_res and ml_res.is_anomaly) else "Hybrid Risk Signal (ML + Behaviour)"
                if ml_anomaly_name in existing_types and not force_rerun:
                    raised_any = True
                elif not suppressions.check(tx.user_id, tx.business_id, ml_anomaly_name):
                    eff_score = max(combined_risk, ml_res.ml_risk_score if ml_res else combined_risk)
                    level = "Critical" if eff_score >= 80 else ("High" if eff_score >= 60 else "Medium")
                    expl = " ".join(reasons[:3]) if reasons else (ml_res.explanation if ml_res else "Elevated hybrid fraud risk score.")
                    alert = AnomalyAlert(
                        transaction_id=tx.id,
                        detection_method="Hybrid Ensemble" if ml_anomaly_name.startswith("Hybrid") else "Machine Learning",
                        anomaly_type=ml_anomaly_name,
                        risk_score=round(eff_score, 1),
                        risk_level=level,
                        explanation=expl,
                        evidence_json=json.dumps({
                            "combined_risk": combined_risk,
                            "risk_band": risk_band,
                            "fraud_probability": bundle_res["fraud_probability"],
                            "anomaly_score": anomaly_score,
                            "behaviour_score": behaviour_score,
                            "behaviour_status": behaviour_status,
                            "features": feats,
                            "reasons": reasons,
                        }, default=str),
                        model_version=bundle_res["model_version"],
                        alert_status="New",
                    )
                    db.add(alert)
                    new_alerts.append(alert)
                    created_tx_alerts.append(alert)
                    raised_any = True

            if created_tx_alerts:
                alerts_by_tx[tx.id] = created_tx_alerts

            if raised_any:
                tx.validation_status = "Flagged"

        db.flush()

        # Persist NotificationRecords for newly flagged alerts (Module 4.15)
        for alert in new_alerts:
            tx_obj = next((t for t in transactions if t.id == alert.transaction_id), None)
            if not tx_obj:
                continue
            sc = scores_by_tx.get(tx_obj.id)
            band = sc.risk_band if sc else ("Urgent review" if alert.risk_level == "Critical" else "High priority")
            target_role = "Investigator" if alert.risk_level in ("Critical", "High") else "Analyst"
            db.add(NotificationRecord(
                user_id=tx_obj.user_id,
                alert_id=alert.id,
                target_role=target_role,
                channel="In-App SSE",
                delivery_status="Delivered",
                title=f"{alert.risk_level} Alert: {alert.anomaly_type}",
                message=f"{tx_obj.invoice_number} (MWK {float(tx_obj.total_amount):,.2f}) — {alert.explanation[:180]}",
                risk_band=band,
            ))

        db.commit()

        if publish_events:
            by_owner: Dict[str, List[Transaction]] = {}
            for tx in transactions:
                if tx.user_id:
                    by_owner.setdefault(tx.user_id, []).append(tx)
            for owner_id, owner_txs in by_owner.items():
                if event_broker.subscriber_count(owner_id) == 0:
                    continue
                if len(owner_txs) <= 25:
                    for tx in owner_txs:
                        event_broker.publish(owner_id, live_event_payload(tx, alerts_by_tx.get(tx.id, []), scores_by_tx.get(tx.id)))
                else:
                    flagged = sum(1 for t in owner_txs if alerts_by_tx.get(t.id))
                    event_broker.publish(owner_id, {
                        "type": "batch",
                        "transactions": len(owner_txs),
                        "flagged": flagged,
                        "alerts": sum(len(alerts_by_tx.get(t.id, [])) for t in owner_txs),
                    })

        return new_alerts


detection_engine = FiscalAnomalyEngine()
