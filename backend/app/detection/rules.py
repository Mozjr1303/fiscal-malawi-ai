from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, Dict, Any
import json
from app.core.config import settings

@dataclass
class RuleViolation:
    rule_id: str
    rule_name: str
    risk_score: float # 0 to 100
    risk_level: str # Low, Medium, High, Critical
    explanation: str
    evidence: Dict[str, Any]
    suggested_action: str

class FiscalRuleEngine:
    """
    Deterministic rule engine for invoice, payment-settlement and vendor-baseline validation.
    All thresholds are tunable at runtime from System Settings (see api/v1/settings.py).
    """

    def __init__(
        self,
        standard_vat_rate: float = settings.STANDARD_VAT_RATE,
        vat_tolerance_mwk: float = settings.VAT_TOLERANCE_ABSOLUTE,
        vat_tolerance_rel: float = settings.VAT_TOLERANCE_RELATIVE,
        high_value_threshold_mwk: float = 100000.0,
    ):
        self.vat_rate = standard_vat_rate
        self.vat_tolerance_mwk = vat_tolerance_mwk
        self.vat_tolerance_rel = vat_tolerance_rel
        self.high_value_threshold_mwk = high_value_threshold_mwk
        # Tunable thresholds
        self.payment_tolerance_pct = 0.01
        self.round_amount_multiple = 50000.0
        self.round_amount_min = 250000.0
        self.zscore_threshold = 3.0
        self.credit_ratio_multiple = 2.0
        self.large_invoice_multiplier = 6.0
        self.disabled_rules: set = set()

    def evaluate_transaction(
        self,
        transaction: Any, # Transaction OR dict
        business_history: Optional[Dict[str, Any]] = None,
        seen_invoices_in_batch: Optional[set] = None,
        prior_invoice_index: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> List[RuleViolation]:
        violations = self._evaluate(transaction, business_history, seen_invoices_in_batch, prior_invoice_index)
        if self.disabled_rules:
            violations = [v for v in violations if v.rule_id not in self.disabled_rules]
        return violations

    def _evaluate(
        self,
        transaction: Any,
        business_history: Optional[Dict[str, Any]],
        seen_invoices_in_batch: Optional[set],
        prior_invoice_index: Optional[Dict[str, Dict[str, Any]]]
    ) -> List[RuleViolation]:
        violations: List[RuleViolation] = []

        # Extract values
        taxable = float(transaction.taxable_amount)
        vat = float(transaction.vat_amount)
        total = float(transaction.total_amount)
        invoice_num = str(transaction.invoice_number or "").strip()
        biz_ref = getattr(transaction, "business_reference", None) or getattr(transaction.business, "business_reference", "")
        payment_ref = transaction.payment_reference
        payment_amt = float(transaction.payment_amount) if transaction.payment_amount is not None else None

        # 1. RULE: Arithmetic total inconsistency
        # total must equal taxable + vat within tolerance
        expected_total = taxable + vat
        diff_total = abs(total - expected_total)
        if diff_total > max(self.vat_tolerance_mwk, total * 0.005):
            violations.append(RuleViolation(
                rule_id="RULE-ARITH-001",
                rule_name="Invoice Arithmetic Mismatch",
                risk_score=85.0,
                risk_level="High",
                explanation=(
                    f"Invoice total (MWK {total:,.2f}) does not equal taxable amount "
                    f"(MWK {taxable:,.2f}) plus VAT (MWK {vat:,.2f}). Discrepancy: MWK {diff_total:,.2f}."
                ),
                evidence={
                    "total_stated": total,
                    "taxable_stated": taxable,
                    "vat_stated": vat,
                    "expected_total": expected_total,
                    "discrepancy": diff_total
                },
                suggested_action="Review vendor invoice line items for computational error or deliberate total inflation."
            ))

        # 2. RULE: Duplicate Invoice Reference (within this batch OR against the existing ledger)
        composite_key = f"{biz_ref}::{invoice_num}"
        prior = prior_invoice_index.get(composite_key) if prior_invoice_index else None
        in_batch = seen_invoices_in_batch is not None and composite_key in seen_invoices_in_batch
        if prior or in_batch:
            evidence: Dict[str, Any] = {
                "invoice_number": invoice_num,
                "business_reference": biz_ref,
                "detected_against": "existing_ledger" if prior else "same_upload",
            }
            location = "in the same upload"
            if prior:
                evidence.update({
                    "original_transaction_id": prior.get("id"),
                    "original_transaction_date": prior.get("transaction_date"),
                    "original_total_amount": prior.get("total_amount"),
                    "original_payment_reference": prior.get("payment_reference"),
                })
                location = f"already in the ledger (first recorded {prior.get('transaction_date', 'earlier')})"
            violations.append(RuleViolation(
                rule_id="RULE-DUP-003",
                rule_name="Duplicate Invoice Number Detected",
                risk_score=92.0,
                risk_level="Critical",
                explanation=(
                    f"Invoice reference '{invoice_num}' for vendor '{biz_ref}' is {location}. "
                    "Duplicate invoices are a primary indicator of double-billing or duplicate payment."
                ),
                evidence=evidence,
                suggested_action="Hold payment and compare both payment vouchers to confirm whether the invoice was paid twice."
            ))

        # 4. RULE: Invoice vs Payment Discrepancy
        if payment_amt is not None and payment_amt > 0:
            diff_payment = abs(total - payment_amt)
            if diff_payment > max(5.0, total * self.payment_tolerance_pct):
                violations.append(RuleViolation(
                    rule_id="RULE-PAY-004",
                    rule_name="Invoice and Payment Amount Discrepancy",
                    risk_score=78.0,
                    risk_level="High",
                    explanation=(
                        f"Invoice total of MWK {total:,.2f} does not match settled payment amount "
                        f"of MWK {payment_amt:,.2f} (variance of MWK {diff_payment:,.2f})."
                    ),
                    evidence={
                        "invoice_total": total,
                        "payment_amount": payment_amt,
                        "variance": diff_payment,
                        "payment_reference": payment_ref
                    },
                    suggested_action="Cross-reference bank settlement reconciliation to check for partial payment, credit note, or cash diversion."
                ))
        elif total > self.high_value_threshold_mwk and (not payment_ref or str(payment_ref).strip() == ""):
            # Significant invoice without payment trace
            violations.append(RuleViolation(
                rule_id="RULE-PAY-005",
                rule_name="High-Value Invoice Missing Payment Reference",
                risk_score=62.0,
                risk_level="Medium",
                explanation=(
                    f"Invoice total MWK {total:,.2f} exceeds high-value threshold (MWK {self.high_value_threshold_mwk:,.2f}) "
                    "but has no associated payment voucher or bank settlement reference."
                ),
                evidence={
                    "invoice_total": total,
                    "payment_reference": None
                },
                suggested_action="Request proof of banking or receipt from supplier/customer."
            ))

        # 5. RULE: Negative or Suspicious Refund Claim
        if total < 0 or taxable < 0:
            violations.append(RuleViolation(
                rule_id="RULE-REF-006",
                rule_name="Negative Value or Credit Note Claim",
                risk_score=68.0,
                risk_level="Medium",
                explanation=(
                    f"Transaction reflects a negative fiscal amount (MWK {total:,.2f}). "
                    "Credit notes and refund adjustments require validated debit note linkage under MRA rules."
                ),
                evidence={
                    "taxable_amount": taxable,
                    "total_amount": total
                },
                suggested_action="Verify original parent invoice reference and commercial justification for credit note issuance."
            ))

        # 6. RULE: Extreme Outlier Relative to Business History
        if business_history and ("median_total" in business_history or "median" in business_history):
            median_val = business_history.get("median_total") or business_history.get("median") or 0.0
            if median_val > 0 and total > median_val * self.large_invoice_multiplier and total > 500000.0:
                violations.append(RuleViolation(
                    rule_id="RULE-STAT-007",
                    rule_name="Unusually Large Invoice for Taxpayer",
                    risk_score=80.0,
                    risk_level="High",
                    explanation=(
                        f"Invoice total of MWK {total:,.2f} is {total/median_val:.1f}x higher than this business's "
                        f"median invoice amount (MWK {median_val:,.2f})."
                    ),
                    evidence={
                        "invoice_total": total,
                        "taxpayer_median": median_val,
                        "multiplier": total / median_val
                    },
                    suggested_action="Perform taxpayer profile audit to confirm whether a major capital transaction occurred."
                ))

        # 7. RULE (Opoku Methodology): Zero Invoice Amount with Released Credit / Payment
        if (total == 0 or taxable == 0) and (payment_amt is not None and payment_amt > 0):
            violations.append(RuleViolation(
                rule_id="RULE-ZERO-ORD-CREDIT-008",
                rule_name="Zero Invoice Value with Active Payment/Credit",
                risk_score=94.0,
                risk_level="Critical",
                explanation=(
                    f"Transaction indicates zero invoice face value (MWK {total:,.2f}) but records an active "
                    f"settled payment or credit release of MWK {payment_amt:,.2f}. This is a primary indicator "
                    "of ghost invoicing or off-the-books funds diversion."
                ),
                evidence={
                    "total_amount": total,
                    "payment_amount": payment_amt,
                    "payment_reference": payment_ref
                },
                suggested_action="Freeze transaction settlement and audit customer credit approval authorization."
            ))

        # 8. RULE (Opoku Methodology): Excessive Credit-to-Order Ratio (> 2.0x)
        if total > 0 and payment_amt is not None:
            credit_ratio = payment_amt / total
            if credit_ratio > self.credit_ratio_multiple and payment_amt > 100000.0:
                violations.append(RuleViolation(
                    rule_id="RULE-HIGH-CREDIT-RATIO-009",
                    rule_name="Excessive Payment/Credit vs Invoice Ratio",
                    risk_score=82.0,
                    risk_level="High",
                    explanation=(
                        f"Settled payment (MWK {payment_amt:,.2f}) is {credit_ratio:.1f}x higher than the invoice face value "
                        f"(MWK {total:,.2f}). Credit ratios exceeding 2.0 indicate overpayment diversion or unauthorized credit."
                    ),
                    evidence={
                        "invoice_total": total,
                        "payment_amount": payment_amt,
                        "credit_ratio": credit_ratio
                    },
                    suggested_action="Audit credit release ledger to reconcile surplus funds returned or transferred."
                ))

        # 9. RULE (Opoku Methodology): High-Value Weekend Invoice Creation
        tx_date = getattr(transaction, "transaction_date", None)
        if tx_date:
            if isinstance(tx_date, str):
                try:
                    tx_date = datetime.fromisoformat(tx_date.replace("Z", "+00:00"))
                except Exception:
                    tx_date = None
            if tx_date and hasattr(tx_date, "weekday"):
                if tx_date.weekday() >= 5 and total > 2000000.0:
                    violations.append(RuleViolation(
                        rule_id="RULE-WEEKEND-ORDER-010",
                        rule_name="High-Value Weekend Fiscal Invoice Creation",
                        risk_score=64.0,
                        risk_level="Medium",
                        explanation=(
                            f"High-value fiscal invoice (MWK {total:,.2f}) was created on a weekend "
                            f"({tx_date.strftime('%A')}) outside of standard MRA tax clearing windows."
                        ),
                        evidence={
                            "invoice_total": total,
                            "day_of_week": tx_date.strftime('%A'),
                            "transaction_date": str(tx_date)
                        },
                        suggested_action="Verify authorized weekend shift operations or point-of-sale terminal location."
                    ))

        # 10. RULE (Dhanyaa Methodology): Suspicious Round-Amount Billing
        # Itemised commercial invoices rarely produce exact round multiples.
        round_mult = self.round_amount_multiple if self.round_amount_multiple > 0 else 50000.0
        if total >= self.round_amount_min and (total % round_mult == 0.0):
            violations.append(RuleViolation(
                rule_id="RULE-ROUND-AMOUNT-011",
                rule_name="Unitemized Round-Amount Invoice Manipulation",
                risk_score=58.0,
                risk_level="Medium",
                explanation=(
                    f"Invoice face value of MWK {total:,.2f} is an exact multiple of MWK {round_mult:,.0f}. "
                    "Itemised commercial invoices rarely produce exact round amounts unless estimated or fabricated."
                ),
                evidence={
                    "total_amount": total,
                    "round_multiple": round_mult,
                },
                suggested_action="Request itemized bill of materials or physical till receipt to verify line items."
            ))

        # 11. RULE (Dhanyaa Methodology): Vendor Baseline Z-Score Spike
        if business_history and "mean" in business_history and "std" in business_history:
            v_mean = float(business_history["mean"])
            v_std = float(business_history["std"])
            if v_std > 0 and total > 500000.0:
                z_score = (total - v_mean) / v_std
                if z_score >= self.zscore_threshold:
                    violations.append(RuleViolation(
                        rule_id="RULE-VENDOR-ZSCORE-012",
                        rule_name="Taxpayer Historical Baseline Z-Score Spike",
                        risk_score=78.0,
                        risk_level="High",
                        explanation=(
                            f"Invoice amount (MWK {total:,.2f}) exceeds the taxpayer's historical baseline by {z_score:.2f} standard "
                            f"deviations (Mean: MWK {v_mean:,.2f}, Std: MWK {v_std:,.2f})."
                        ),
                        evidence={
                            "invoice_amount": total,
                            "vendor_mean": v_mean,
                            "vendor_std": v_std,
                            "z_score": round(z_score, 2)
                        },
                        suggested_action="Cross-reference taxpayer bank deposit records and compare with prior 12-month average."
                    ))

        return violations

rule_engine = FiscalRuleEngine()
