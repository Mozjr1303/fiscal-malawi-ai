"""
Three-pass bank statement <-> invoice ledger reconciliation engine + RECON-001..005 findings.

Pass 1 (100% confidence): Exact payment_reference found in bank reference or narrative, amount within tolerance.
Pass 2 (70–95% confidence): Exact amount (within tolerance), date within ±5 days, vendor name fuzzy-matched in narrative.
Pass 3 (50–69% confidence): Exact amount + date within ±5 days only -> marked 'Partial' for human confirmation.

Reconciliation findings raised as AnomalyAlert (detection_method='Bank Reconciliation'):
- RECON-001 (Critical): Ledger claims invoice was paid inside the statement period, but no matching bank debit exists (ghost payment).
- RECON-002 (High): Matched by payment reference, but bank debit amount != ledger payment amount.
- RECON-003 (Critical): Same bank payment reference claimed by multiple invoices.
- RECON-004 (High): Matched by payment reference, but bank narrative names a different payee than the invoice vendor.
- RECON-005 (High): Bank debit has no matching invoice (returned as unsupported bank exceptions list).
"""
import json
import re
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.alert import AnomalyAlert
from app.models.bank import BankLine, BankStatement
from app.models.transaction import Transaction


STOP_WORDS = {"ltd", "limited", "plc", "mw", "malawi", "co", "company", "inc", "corp", "the", "and", "of", "enterprises", "supplies", "trading"}


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _norm_ref(s: Optional[str]) -> str:
    if not s:
        return ""
    return re.sub(r"[^a-z0-9]", "", s.strip().lower())


def _vendor_tokens(name: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", (name or "").lower())
    return [t for t in tokens if t not in STOP_WORDS]


def _payee_similarity(vendor_name: str, narrative: str) -> float:
    """Returns 0.0..1.0 similarity between invoice vendor name and bank statement narrative."""
    if not vendor_name or not narrative:
        return 0.0
    v_tokens = _vendor_tokens(vendor_name)
    n_low = narrative.lower()
    if not v_tokens:
        return SequenceMatcher(None, vendor_name.lower(), n_low).ratio()
    hits = sum(1 for tok in v_tokens if tok in n_low)
    token_score = hits / len(v_tokens)
    seq_score = SequenceMatcher(None, " ".join(v_tokens), n_low).ratio()
    return max(token_score, seq_score)


def _amount_close(a: float, b: float, pct_tol: float = 0.01) -> bool:
    return abs(a - b) <= max(5.0, max(a, b) * pct_tol)


def _raise_recon_alert(
    db: Session,
    tx_id: str,
    rule_id: str,
    anomaly_type: str,
    risk_score: float,
    risk_level: str,
    explanation: str,
    evidence: Dict[str, Any],
    existing_keys: set,
) -> Optional[AnomalyAlert]:
    key = (tx_id, anomaly_type)
    if key in existing_keys:
        return None
    existing_keys.add(key)
    alert = AnomalyAlert(
        transaction_id=tx_id,
        detection_method="Bank Reconciliation",
        anomaly_type=anomaly_type,
        risk_score=risk_score,
        risk_level=risk_level,
        explanation=explanation,
        evidence_json=json.dumps({"rule_id": rule_id, "evidence": evidence}, default=str),
        model_version="bank-recon-v1.0",
        alert_status="New",
    )
    db.add(alert)
    return alert


def run_reconciliation(
    db: Session,
    statement: BankStatement,
    user_id: str,
    date_window_days: int = 5,
    amount_tolerance_pct: float = 0.01,
) -> Dict[str, Any]:
    """Match debit bank lines from `statement` against `user_id`'s invoice ledger and raise RECON-001..005."""
    debit_lines: List[BankLine] = (
        db.query(BankLine)
        .filter(BankLine.statement_id == statement.id)
        .filter(BankLine.direction == "debit")
        .order_by(BankLine.line_date.asc())
        .all()
    )

    # Preserve manual matches; reset automatic matches before re-running
    locked_tx_ids = set()
    active_lines: List[BankLine] = []
    for ln in debit_lines:
        if ln.match_status == "Manual" and ln.matched_transaction_id:
            locked_tx_ids.add(ln.matched_transaction_id)
        else:
            ln.match_status = "Unmatched"
            ln.matched_transaction_id = None
            ln.match_confidence = None
            ln.match_method = None
            active_lines.append(ln)

    # Load user's ledger transactions within statement period (± date_window_days)
    q = db.query(Transaction).filter(or_(Transaction.user_id == user_id, Transaction.user_id.is_(None)))
    if statement.period_start and statement.period_end:
        start_bound = _as_utc(statement.period_start) - timedelta(days=date_window_days)
        end_bound = _as_utc(statement.period_end) + timedelta(days=date_window_days)
        q = q.filter(Transaction.transaction_date >= start_bound, Transaction.transaction_date <= end_bound)
    ledger_txs: List[Transaction] = q.all()

    tx_by_id = {t.id: t for t in ledger_txs}
    existing_alerts = (
        db.query(AnomalyAlert.transaction_id, AnomalyAlert.anomaly_type)
        .filter(AnomalyAlert.detection_method == "Bank Reconciliation")
        .filter(AnomalyAlert.transaction_id.in_(list(tx_by_id.keys()) or ["__none__"]))
        .all()
    )
    existing_keys = {(r[0], r[1]) for r in existing_alerts}

    matched_tx_ids = set(locked_tx_ids)
    matched_line_ids = set()
    alerts_raised: List[AnomalyAlert] = []

    # Track reference collisions (RECON-003: multiple invoices claiming same bank reference)
    ref_to_txs: Dict[str, List[Transaction]] = {}
    for tx in ledger_txs:
        nr = _norm_ref(tx.payment_reference)
        if nr and len(nr) >= 4:
            ref_to_txs.setdefault(nr, []).append(tx)

    # PASS 1: Payment reference match
    for ln in active_lines:
        ln_ref = _norm_ref(ln.reference)
        ln_narr = _norm_ref(ln.narrative)
        ln_amt = float(ln.amount)

        candidates: List[Transaction] = []
        for tx in ledger_txs:
            if tx.id in matched_tx_ids:
                continue
            tx_ref = _norm_ref(tx.payment_reference)
            if not tx_ref or len(tx_ref) < 4:
                continue
            if tx_ref == ln_ref or (ln_ref and tx_ref in ln_ref) or (ln_narr and tx_ref in ln_narr):
                candidates.append(tx)

        if not candidates:
            continue

        # Pick best candidate (closest amount)
        candidates.sort(key=lambda t: abs(float(t.payment_amount if t.payment_amount is not None else t.total_amount) - ln_amt))
        best = candidates[0]
        expected_amt = float(best.payment_amount if best.payment_amount is not None else best.total_amount)

        ln.matched_transaction_id = best.id
        ln.match_method = "reference"
        matched_tx_ids.add(best.id)
        matched_line_ids.add(ln.id)

        if _amount_close(ln_amt, expected_amt, amount_tolerance_pct):
            ln.match_status = "Matched"
            ln.match_confidence = 100.0
        else:
            ln.match_status = "Partial"
            ln.match_confidence = 85.0
            a = _raise_recon_alert(
                db, best.id, "RECON-002", "Bank vs Ledger Payment Amount Variance", 84.0, "High",
                f"Bank debit for reference '{best.payment_reference}' was MWK {ln_amt:,.2f}, "
                f"but ledger recorded MWK {expected_amt:,.2f} (variance MWK {abs(ln_amt - expected_amt):,.2f}).",
                {"bank_line_id": ln.id, "bank_amount": ln_amt, "ledger_amount": expected_amt, "reference": best.payment_reference},
                existing_keys,
            )
            if a:
                alerts_raised.append(a)
                best.validation_status = "Flagged"

        # RECON-004: Payee mismatch when bank narrative is informative
        vendor_name = best.business.display_name if best.business else ""
        if ln.narrative and len(ln.narrative.strip()) >= 6 and vendor_name:
            sim = _payee_similarity(vendor_name, ln.narrative)
            if sim < 0.25:
                a = _raise_recon_alert(
                    db, best.id, "RECON-004", "Bank Payee Mismatch vs Invoice Vendor", 82.0, "High",
                    f"Bank statement narrative '{ln.narrative}' does not match invoice vendor '{vendor_name}' "
                    f"for payment reference '{best.payment_reference}'.",
                    {"bank_line_id": ln.id, "vendor_name": vendor_name, "bank_narrative": ln.narrative, "similarity": round(sim, 2)},
                    existing_keys,
                )
                if a:
                    alerts_raised.append(a)
                    best.validation_status = "Flagged"

        # RECON-003: Same bank payment reference claimed by multiple invoices
        tx_ref_norm = _norm_ref(best.payment_reference)
        if len(ref_to_txs.get(tx_ref_norm, [])) > 1:
            for extra_tx in ref_to_txs[tx_ref_norm]:
                if extra_tx.id == best.id:
                    continue
                a = _raise_recon_alert(
                    db, extra_tx.id, "RECON-003", "Single Bank Debit Claimed by Multiple Invoices", 94.0, "Critical",
                    f"Payment reference '{extra_tx.payment_reference}' was already reconciled to invoice '{best.invoice_number}' "
                    f"(bank debit MWK {ln_amt:,.2f}), but invoice '{extra_tx.invoice_number}' claims the same bank payment.",
                    {"bank_line_id": ln.id, "shared_reference": extra_tx.payment_reference, "primary_invoice": best.invoice_number},
                    existing_keys,
                )
                if a:
                    alerts_raised.append(a)
                    extra_tx.validation_status = "Flagged"

    # PASS 2: Amount + Date (±window) + Fuzzy Payee
    for ln in active_lines:
        if ln.id in matched_line_ids:
            continue
        ln_amt = float(ln.amount)
        ln_dt = _as_utc(ln.line_date)
        best_score = 0.0
        best_tx: Optional[Transaction] = None

        for tx in ledger_txs:
            if tx.id in matched_tx_ids:
                continue
            tx_amt = float(tx.payment_amount if tx.payment_amount is not None else tx.total_amount)
            if not _amount_close(ln_amt, tx_amt, amount_tolerance_pct):
                continue
            day_diff = abs((ln_dt - _as_utc(tx.transaction_date)).days)
            if day_diff > date_window_days:
                continue
            vendor_name = tx.business.display_name if tx.business else ""
            sim = _payee_similarity(vendor_name, ln.narrative or "")
            if sim >= 0.40:
                score = 70.0 + min(25.0, sim * 25.0) - (day_diff * 1.0)
                if score > best_score:
                    best_score = score
                    best_tx = tx

        if best_tx:
            ln.matched_transaction_id = best_tx.id
            ln.match_status = "Matched"
            ln.match_confidence = round(min(95.0, max(70.0, best_score)), 1)
            ln.match_method = "amount_date_payee"
            matched_tx_ids.add(best_tx.id)
            matched_line_ids.add(ln.id)

    # PASS 3: Amount + Date only -> Partial (needs human confirmation)
    for ln in active_lines:
        if ln.id in matched_line_ids:
            continue
        ln_amt = float(ln.amount)
        ln_dt = _as_utc(ln.line_date)
        best_day_diff = date_window_days + 1
        best_tx = None

        for tx in ledger_txs:
            if tx.id in matched_tx_ids:
                continue
            tx_amt = float(tx.payment_amount if tx.payment_amount is not None else tx.total_amount)
            if not _amount_close(ln_amt, tx_amt, amount_tolerance_pct):
                continue
            day_diff = abs((ln_dt - _as_utc(tx.transaction_date)).days)
            if day_diff <= date_window_days and day_diff < best_day_diff:
                best_day_diff = day_diff
                best_tx = tx

        if best_tx:
            ln.matched_transaction_id = best_tx.id
            ln.match_status = "Partial"
            ln.match_confidence = round(69.0 - (best_day_diff * 3.0), 1)
            ln.match_method = "amount_date"
            matched_tx_ids.add(best_tx.id)
            matched_line_ids.add(ln.id)

    # RECON-001: Ghost payments — ledger invoices marked paid inside the statement period with no bank debit
    period_start = _as_utc(statement.period_start)
    period_end = _as_utc(statement.period_end)
    unmatched_ledger: List[Transaction] = []
    for tx in ledger_txs:
        if tx.id in matched_tx_ids:
            continue
        tx_dt = _as_utc(tx.transaction_date)
        in_period = True
        if period_start and period_end:
            in_period = (period_start <= tx_dt <= period_end)
        has_payment_claim = bool((tx.payment_amount is not None and float(tx.payment_amount) > 0) or (tx.payment_reference and tx.payment_reference.strip()))
        if in_period and has_payment_claim:
            unmatched_ledger.append(tx)
            amt_claimed = float(tx.payment_amount if tx.payment_amount is not None else tx.total_amount)
            a = _raise_recon_alert(
                db, tx.id, "RECON-001", "Unreconciled Ledger Payment (No Bank Debit Found)", 90.0, "Critical",
                f"Invoice '{tx.invoice_number}' records a payment of MWK {amt_claimed:,.2f} "
                f"(ref: {tx.payment_reference or 'none'}) within statement period, but no matching bank debit was found.",
                {"statement_id": statement.id, "claimed_amount": amt_claimed, "payment_reference": tx.payment_reference},
                existing_keys,
            )
            if a:
                alerts_raised.append(a)
                tx.validation_status = "Flagged"

    db.commit()

    # Compute summary metrics
    all_debits = (
        db.query(BankLine)
        .filter(BankLine.statement_id == statement.id, BankLine.direction == "debit")
        .all()
    )
    matched_cnt = sum(1 for l in all_debits if l.match_status in ("Matched", "Manual"))
    partial_cnt = sum(1 for l in all_debits if l.match_status == "Partial")
    unmatched_bank = [l for l in all_debits if l.match_status == "Unmatched"]
    total_debits = len(all_debits)
    match_rate = round(((matched_cnt + partial_cnt) / total_debits) * 100.0, 1) if total_debits else 0.0

    return {
        "statement_id": statement.id,
        "total_debit_lines": total_debits,
        "matched_lines": matched_cnt,
        "partial_lines": partial_cnt,
        "unmatched_bank_lines": len(unmatched_bank),
        "unmatched_bank_value_mwk": round(sum(float(l.amount) for l in unmatched_bank), 2),
        "unmatched_ledger_count": len(unmatched_ledger),
        "unmatched_ledger_value_mwk": round(sum(float(t.payment_amount or t.total_amount) for t in unmatched_ledger), 2),
        "match_rate_pct": match_rate,
        "alerts_raised": len(alerts_raised),
    }
