import os
import csv
import io
import json
import hashlib
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.import_batch import ImportBatch, ImportRowError
from app.models.transaction import Transaction
from app.models.business import Business
from app.models.alert import AnomalyAlert
from app.models.finguard import TransactionScore
from app.models.audit_log import AuditLog
from app.schemas.import_batch import ImportBatchOut, ImportRowErrorOut, ImportSummaryOut
from app.api.deps import get_current_user, require_write_access
from app.detection.engine import detection_engine
from app.ai.ollama_service import ollama_service

router = APIRouter(prefix="/imports", tags=["Imports"])

REQUIRED_COLUMNS = {"business_reference", "invoice_number", "transaction_date", "total_amount"}

DATE_ALIASES = ("date", "transaction_date", "tx_date", "posting_date", "value_date", "timestamp", "datetime")
AMOUNT_ALIASES = ("amount", "total_amount", "transaction_amount", "value", "amount_mwk")
DEBIT_ALIASES = ("debit", "withdrawal", "debit_mwk", "dr")
CREDIT_ALIASES = ("credit", "deposit", "credit_mwk", "cr")
ENTITY_ALIASES = ("customer_id", "account_id", "account", "account_number", "business_reference", "merchant", "counterparty", "payee", "description", "narration", "narrative", "particulars")
REF_ALIASES = ("reference", "ref", "transaction_id", "tx_id", "invoice_number", "cheque_no", "doc_ref", "id")
CHANNEL_ALIASES = ("channel", "payment_channel", "method", "payment_method", "mode")
TYPE_ALIASES = ("transaction_type", "tx_type", "type", "category")
RECIPIENT_ALIASES = ("recipient_id", "recipient", "beneficiary", "payee", "to_account")


def _first_present(header_map: Dict[str, str], aliases: tuple) -> Optional[str]:
    for key in aliases:
        if key in header_map:
            return header_map[key]
    return None


def _parse_date_flexible(raw: str) -> Optional[datetime]:
    raw_clean = raw.strip()
    if not raw_clean:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y",
        "%d/%m/%Y %H:%M", "%m/%d/%Y %H:%M", "%d/%m/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ",
        "%d %b %Y", "%d %B %Y", "%Y/%m/%d"
    ):
        try:
            return datetime.strptime(raw_clean[:19] if "T" in raw_clean and len(raw_clean) > 19 else raw_clean, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(raw_clean.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _clean_decimal(raw: str) -> Optional[Decimal]:
    val = raw.strip().replace(",", "").replace("MWK", "").replace("MK", "").replace("$", "").replace("£", "").strip()
    if not val or val in ("-", "--", "N/A", "null", "None"):
        return None
    return Decimal(val)


async def _compute_batch_analysis(
    db: Session,
    batch: ImportBatch,
    schema_detected: str = "Standard Fiscal CSV",
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Build a thorough forensic analysis of an uploaded import batch, combining
    exact hybrid-engine scores, triggered rules, and silent backend LLM synthesis.
    """
    if batch.analysis_json and not force_refresh:
        try:
            return json.loads(batch.analysis_json)
        except Exception:
            pass

    txs = (
        db.query(Transaction)
        .filter(Transaction.import_id == batch.id)
        .order_by(Transaction.transaction_date.asc())
        .all()
    )
    tx_ids = [t.id for t in txs]

    biz_ids = {t.business_id for t in txs if t.business_id}
    biz_map = {
        b.id: b for b in db.query(Business).filter(Business.id.in_(biz_ids)).all()
    } if biz_ids else {}

    scores_map: Dict[str, TransactionScore] = {}
    if tx_ids:
        for sc in db.query(TransactionScore).filter(TransactionScore.transaction_id.in_(tx_ids)).all():
            scores_map[sc.transaction_id] = sc

    alerts_by_tx: Dict[str, List[AnomalyAlert]] = {}
    all_alerts: List[AnomalyAlert] = []
    if tx_ids:
        all_alerts = db.query(AnomalyAlert).filter(AnomalyAlert.transaction_id.in_(tx_ids)).all()
        for a in all_alerts:
            alerts_by_tx.setdefault(a.transaction_id, []).append(a)

    amounts = [float(t.total_amount or 0.0) for t in txs]
    total_volume = round(sum(amounts), 2)
    avg_amount = round(total_volume / len(amounts), 2) if amounts else 0.0
    max_amount = round(max(amounts), 2) if amounts else 0.0

    dates = [t.transaction_date for t in txs if t.transaction_date]
    date_min = min(dates).strftime("%Y-%m-%d") if dates else "N/A"
    date_max = max(dates).strftime("%Y-%m-%d") if dates else "N/A"

    risk_bands = Counter()
    channel_counts = Counter()
    rule_counts = Counter()
    severity_counts = Counter()
    risk_values: List[float] = []
    flagged_items: List[Dict[str, Any]] = []

    for a in all_alerts:
        rule_counts[a.anomaly_type or a.detection_method or "Hybrid Risk"] += 1
        severity_counts[(a.risk_level or "Medium").capitalize()] += 1

    for t in txs:
        channel_counts[(t.channel or "mobile").lower()] += 1
        sc = scores_map.get(t.id)
        tx_alerts = alerts_by_tx.get(t.id, [])

        if sc is not None:
            raw_cr = float(sc.combined_risk or 0.0)
            r_val = (raw_cr / 100.0) if raw_cr > 1.0 else raw_cr
            band = sc.risk_band or ("High" if r_val >= 0.70 else "Medium" if r_val >= 0.45 else "Low")
        elif tx_alerts:
            r_val = min(1.0, max(float(a.risk_score or 50.0) for a in tx_alerts) / 100.0)
            band = "High" if r_val >= 0.70 else "Medium"
        else:
            r_val = 0.10
            band = "Low"

        risk_values.append(r_val)
        risk_bands[band] += 1

        if tx_alerts or r_val >= 0.45:
            biz = biz_map.get(t.business_id)
            entity_label = biz.display_name if biz else (t.account_id or "Unknown Account")
            triggered = list({a.anomaly_type for a in tx_alerts if a.anomaly_type})
            sc_reason = ""
            if sc and sc.reasons_json:
                try:
                    r_list = json.loads(sc.reasons_json)
                    if isinstance(r_list, list) and r_list:
                        sc_reason = "; ".join(str(x) for x in r_list[:2])
                except Exception:
                    sc_reason = ""
            reason = (
                tx_alerts[0].explanation
                if tx_alerts and tx_alerts[0].explanation
                else (sc_reason or "Elevated hybrid risk score")
            )
            flagged_items.append({
                "transaction_id": t.id,
                "reference": t.invoice_number,
                "entity": entity_label,
                "date": t.transaction_date.strftime("%Y-%m-%d %H:%M") if t.transaction_date else "N/A",
                "amount_mwk": round(float(t.total_amount or 0.0), 2),
                "channel": t.channel or "mobile",
                "risk_pct": round(r_val * 100, 1),
                "risk_band": band,
                "rules": triggered[:3],
                "reason": reason,
            })

    flagged_items.sort(key=lambda x: (-x["risk_pct"], -x["amount_mwk"]))
    top_rules = [{"rule": k, "count": v} for k, v in rule_counts.most_common(8)]
    avg_risk = round(sum(risk_values) / len(risk_values), 4) if risk_values else 0.0
    max_risk = round(max(risk_values), 4) if risk_values else 0.0
    high_crit = severity_counts.get("High", 0) + severity_counts.get("Critical", 0)

    stats_payload = {
        "batch_id": batch.id,
        "filename": batch.original_filename,
        "schema_detected": schema_detected,
        "total_rows": batch.total_rows,
        "accepted_rows": batch.accepted_rows,
        "rejected_rows": batch.rejected_rows,
        "unique_entities": len(biz_ids),
        "total_volume_mwk": total_volume,
        "avg_amount_mwk": avg_amount,
        "max_amount_mwk": max_amount,
        "date_min": date_min,
        "date_max": date_max,
        "flagged_transactions": len(flagged_items),
        "total_alerts": len(all_alerts),
        "high_critical_alerts": high_crit,
        "avg_risk_score": avg_risk,
        "max_risk_score": max_risk,
        "risk_bands": dict(risk_bands),
        "severity_breakdown": dict(severity_counts),
        "channel_breakdown": dict(channel_counts),
        "top_rules": top_rules,
        "top_flagged": flagged_items[:10],
    }

    # Silent backend LLM forensic synthesis (never exposed as Ollama/LLM on frontend)
    narrative = await ollama_service.analyze_import_batch(stats_payload)

    analysis_report = {
        **stats_payload,
        "risk_verdict": narrative.get("risk_verdict", "Low Risk"),
        "executive_summary": narrative.get("executive_summary", ""),
        "key_findings": narrative.get("key_findings", []),
        "recommended_actions": narrative.get("recommended_actions", []),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }

    batch.analysis_json = json.dumps(analysis_report)
    db.commit()
    return analysis_report


@router.post("", response_model=ImportSummaryOut)
async def upload_import_file(
    file: UploadFile = File(...),
    auto_detect: bool = Query(True, description="Run detection engine automatically on imported records"),
    db: Session = Depends(get_db),
    current_user = Depends(require_write_access)
):
    """
    Upload, validate, score, and perform automated forensic analysis on CSV files
    (Standard Fiscal CSV, UCI Online Retail II, or Bank Statement / Transaction CSV).
    """
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only CSV files are accepted."
        )

    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds maximum permitted threshold (50MB)."
        )

    file_checksum = hashlib.sha256(content).hexdigest()

    existing_batch = db.query(ImportBatch).filter(
        ImportBatch.file_checksum == file_checksum,
        ImportBatch.uploaded_by == current_user.id
    ).first()
    if existing_batch:
        errors = db.query(ImportRowError).filter(ImportRowError.import_id == existing_batch.id).limit(10).all()
        analysis = await _compute_batch_analysis(db, existing_batch)
        return ImportSummaryOut(batch=existing_batch, recent_errors=errors, analysis=analysis)

    batch = ImportBatch(
        original_filename=file.filename,
        file_checksum=file_checksum,
        uploaded_by=current_user.id,
        processing_status="Processing"
    )
    db.add(batch)
    db.flush()

    businesses = {b.business_reference: b for b in db.query(Business).all()}

    text_stream = io.StringIO(content.decode("utf-8-sig", errors="replace"))
    reader = csv.DictReader(text_stream)

    if not reader.fieldnames:
        batch.processing_status = "Failed"
        batch.error_summary = "CSV file is empty or headers are missing."
        db.commit()
        raise HTTPException(status_code=400, detail="CSV file has no headers.")

    header_map = {col.strip().lower(): col.strip() for col in reader.fieldnames if col}
    is_uci_retail = (
        ("invoice" in header_map or "invoiceno" in header_map)
        and "quantity" in header_map
        and ("price" in header_map or "unitprice" in header_map)
        and "invoicedate" in header_map
    )
    is_standard_fiscal = REQUIRED_COLUMNS.issubset(set(header_map.keys()))

    bank_date_col = _first_present(header_map, DATE_ALIASES)
    bank_amt_col = _first_present(header_map, AMOUNT_ALIASES)
    bank_dr_col = _first_present(header_map, DEBIT_ALIASES)
    bank_cr_col = _first_present(header_map, CREDIT_ALIASES)
    is_bank_statement = (not is_uci_retail and not is_standard_fiscal and bank_date_col is not None and (bank_amt_col is not None or bank_dr_col is not None or bank_cr_col is not None))

    if is_uci_retail:
        schema_detected = "UCI Online Retail II CSV"
    elif is_standard_fiscal:
        schema_detected = "Standard Fiscal CSV"
    elif is_bank_statement:
        schema_detected = "Bank Statement / Transaction CSV"
    else:
        missing_cols = REQUIRED_COLUMNS - set(header_map.keys())
        batch.processing_status = "Failed"
        batch.error_summary = f"Unrecognized CSV schema. Missing required columns: {', '.join(sorted(missing_cols))} (or provide Date + Amount/Debit/Credit bank statement columns)."
        db.commit()
        raise HTTPException(status_code=400, detail=batch.error_summary)

    accepted_records = []
    quarantined_errors = []
    row_num = 1

    for row in reader:
        row_num += 1
        channel = "mobile"
        tx_type = "transfer"
        recipient_id = None
        account_id = None

        if is_uci_retail:
            inv_col = header_map.get("invoice", header_map.get("invoiceno", ""))
            date_col = header_map.get("invoicedate", "")
            qty_col = header_map.get("quantity", "")
            price_col = header_map.get("price", header_map.get("unitprice", ""))
            cust_col = header_map.get("customer id", header_map.get("customerid", ""))
            country_col = header_map.get("country", "")

            raw_inv_num = str(row.get(inv_col, "")).strip()
            raw_date = str(row.get(date_col, "")).strip()
            raw_qty = str(row.get(qty_col, "1")).strip()
            raw_price = str(row.get(price_col, "0")).strip()
            raw_cust = str(row.get(cust_col, "")).strip() or "10001"
            raw_country = str(row.get(country_col, "Malawi")).strip() or "Malawi"

            raw_biz_ref = f"TPIN-RET-{raw_cust}"
            raw_currency = "MWK"
            channel = "pos"
            tx_type = "payment"
            account_id = f"ACC-RET-{raw_cust}"

            if not raw_biz_ref or not raw_inv_num or not raw_date:
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num or "UNKNOWN",
                    error_type="MissingRequiredField",
                    error_message="UCI Online Retail record requires Invoice and InvoiceDate."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

            if raw_biz_ref not in businesses:
                new_biz = Business(
                    business_reference=raw_biz_ref,
                    display_name=f"Retail Trader {raw_cust} ({raw_country})",
                    business_category="Retail & Consumer Goods"
                )
                db.add(new_biz)
                db.flush()
                businesses[raw_biz_ref] = new_biz

            dt = _parse_date_flexible(raw_date)
            if not dt:
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num,
                    error_type="InvalidDateFormat",
                    error_message=f"Unable to parse date string '{raw_date}'."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

            try:
                qty_dec = Decimal(raw_qty.replace(",", ""))
                unit_price_dec = Decimal(raw_price.replace(",", ""))
                line_val_mwk = abs(qty_dec * unit_price_dec * Decimal("2250.0"))
            except (InvalidOperation, ValueError):
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num,
                    error_type="InvalidNumericFormat",
                    error_message=f"Invalid quantity '{raw_qty}' or unit price '{raw_price}'."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

            is_cancellation = raw_inv_num.upper().startswith("C") or qty_dec < 0
            if is_cancellation:
                taxable = Decimal("0.00")
                vat = Decimal("0.00")
                total = Decimal("0.00")
                raw_pay_ref = f"CR-NOTE-{raw_inv_num}"
                payment_amount = round(line_val_mwk, 2)
            else:
                taxable = round(line_val_mwk, 2)
                vat = Decimal("0.00")
                total = taxable
                raw_pay_ref = f"SETTLE-{raw_inv_num}"
                payment_amount = total

        elif is_bank_statement:
            ent_col = _first_present(header_map, ENTITY_ALIASES)
            ref_col = _first_present(header_map, REF_ALIASES)
            ch_col = _first_present(header_map, CHANNEL_ALIASES)
            type_col = _first_present(header_map, TYPE_ALIASES)
            rec_col = _first_present(header_map, RECIPIENT_ALIASES)

            raw_date = str(row.get(bank_date_col, "")).strip()
            raw_inv_num = (str(row.get(ref_col, "")).strip() if ref_col else "") or f"STMT-{batch.id[:6].upper()}-{row_num:04d}"
            raw_entity = (str(row.get(ent_col, "")).strip() if ent_col else "") or "BANK-ACCOUNT-PRIMARY"
            raw_biz_ref = raw_entity[:60]
            raw_currency = str(row.get(header_map.get("currency", ""), "MWK")).strip() or "MWK"
            channel = (str(row.get(ch_col, "mobile")).strip().lower() if ch_col else "mobile") or "mobile"
            tx_type = (str(row.get(type_col, "transfer")).strip().lower() if type_col else "transfer") or "transfer"
            recipient_id = (str(row.get(rec_col, "")).strip() if rec_col else None) or None
            account_id = str(row.get(header_map.get("account_id", header_map.get("account", "")), "")).strip() or raw_biz_ref

            dt = _parse_date_flexible(raw_date)
            if not dt:
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num,
                    error_type="InvalidDateFormat",
                    error_message=f"Unable to parse statement date '{raw_date}'."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

            try:
                amt_dec = None
                if bank_amt_col:
                    amt_dec = _clean_decimal(str(row.get(bank_amt_col, "")))
                if amt_dec is None:
                    dr_val = _clean_decimal(str(row.get(bank_dr_col, ""))) if bank_dr_col else None
                    cr_val = _clean_decimal(str(row.get(bank_cr_col, ""))) if bank_cr_col else None
                    if dr_val is not None and dr_val != 0:
                        amt_dec = abs(dr_val)
                        tx_type = tx_type if type_col else "withdrawal"
                    elif cr_val is not None and cr_val != 0:
                        amt_dec = abs(cr_val)
                        tx_type = tx_type if type_col else "deposit"
                if amt_dec is None or amt_dec < 0:
                    raise InvalidOperation("Missing monetary value")
                total = round(abs(amt_dec), 2)
                taxable = total
                vat = Decimal("0.00")
                raw_pay_ref = raw_inv_num
                payment_amount = total
            except (InvalidOperation, ValueError):
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num,
                    error_type="InvalidNumericAmount",
                    error_message="Bank statement row has missing or non-numeric amount/debit/credit value."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

        else:
            raw_biz_ref = str(row.get(header_map.get("business_reference", ""), "")).strip()
            raw_inv_num = str(row.get(header_map.get("invoice_number", ""), "")).strip()
            raw_date = str(row.get(header_map.get("transaction_date", ""), "")).strip()
            raw_taxable = str(row.get(header_map.get("taxable_amount", ""), "")).strip()
            raw_vat = str(row.get(header_map.get("vat_amount", ""), "")).strip()
            raw_total = str(row.get(header_map.get("total_amount", ""), "")).strip()
            raw_currency = str(row.get(header_map.get("currency", ""), "MWK")).strip() or "MWK"
            raw_pay_ref = str(row.get(header_map.get("payment_reference", ""), "")).strip() or None
            raw_pay_amt = str(row.get(header_map.get("payment_amount", ""), "")).strip()
            channel = str(row.get(header_map.get("channel", ""), "mobile")).strip().lower() or "mobile"
            tx_type = str(row.get(header_map.get("transaction_type", ""), "transfer")).strip().lower() or "transfer"
            recipient_id = str(row.get(header_map.get("recipient_id", ""), "")).strip() or None
            account_id = str(row.get(header_map.get("account_id", ""), "")).strip() or raw_biz_ref

            if not raw_biz_ref or not raw_inv_num or not raw_date:
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num or "UNKNOWN",
                    error_type="MissingRequiredField",
                    error_message="Business reference, invoice number, and transaction date are strictly required."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

            dt = _parse_date_flexible(raw_date)
            if not dt:
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num,
                    error_type="InvalidDateFormat",
                    error_message=f"Unable to parse date string '{raw_date}'."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

            try:
                total = _clean_decimal(raw_total)
                if total is None:
                    raise InvalidOperation("Missing total_amount")
                taxable = _clean_decimal(raw_taxable) if raw_taxable else total
                vat = _clean_decimal(raw_vat) if raw_vat else Decimal("0.00")
                payment_amount = _clean_decimal(raw_pay_amt) if raw_pay_amt else None
            except (InvalidOperation, ValueError):
                err = ImportRowError(
                    import_id=batch.id, row_number=row_num, invoice_number=raw_inv_num,
                    error_type="InvalidNumericAmount",
                    error_message="Monetary amounts must be valid numeric values."
                )
                db.add(err)
                quarantined_errors.append(err)
                continue

        biz = businesses.get(raw_biz_ref)
        if not biz:
            raw_biz_name = str(row.get(header_map.get("business_name", ""), "")).strip()
            biz = Business(
                business_reference=raw_biz_ref,
                display_name=raw_biz_name or raw_biz_ref,
                business_category="Banking & Commercial" if is_bank_statement else "General Commercial",
                registration_reference=f"REG-MW-{raw_biz_ref[-6:]}"
            )
            db.add(biz)
            db.flush()
            businesses[raw_biz_ref] = biz

        tx = Transaction(
            user_id=current_user.id,
            import_id=batch.id,
            business_id=biz.id,
            account_id=account_id or raw_biz_ref,
            transaction_type=tx_type,
            channel=channel,
            recipient_id=recipient_id,
            invoice_number=raw_inv_num,
            transaction_date=dt,
            taxable_amount=taxable,
            vat_amount=vat,
            total_amount=total,
            currency=raw_currency,
            payment_reference=raw_pay_ref,
            payment_amount=payment_amount,
            validation_status="Valid",
            source_row_number=row_num
        )
        db.add(tx)
        accepted_records.append(tx)

    batch.total_rows = len(accepted_records) + len(quarantined_errors)
    batch.accepted_rows = len(accepted_records)
    batch.rejected_rows = len(quarantined_errors)
    batch.processing_status = "Completed"
    batch.completed_at = datetime.now(timezone.utc)

    audit = AuditLog(
        actor_id=current_user.id,
        action="IMPORT_UPLOAD",
        entity_type="ImportBatch",
        entity_id=batch.id,
        metadata_json=json.dumps({
            "filename": batch.original_filename,
            "schema": schema_detected,
            "accepted": len(accepted_records),
            "quarantined": len(quarantined_errors),
        })
    )
    db.add(audit)
    db.commit()

    if auto_detect and accepted_records:
        detection_engine.run_detection_for_transactions(db, accepted_records)

    analysis = await _compute_batch_analysis(db, batch, schema_detected=schema_detected, force_refresh=True)

    recent_errors = quarantined_errors[:10]
    return ImportSummaryOut(batch=batch, recent_errors=recent_errors, analysis=analysis)


@router.get("", response_model=List[ImportBatchOut])
def list_import_batches(
    scope: Optional[str] = Query(None, description="'personal' or 'all'"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Retrieve history of uploaded import batches for the signed-in user's dedicated account."""
    from sqlalchemy import or_
    q = db.query(ImportBatch)
    is_personal = (scope != "all") or (current_user.role not in ("Administrator", "Auditor"))
    if is_personal:
        q = q.filter(or_(ImportBatch.uploaded_by == current_user.id, ImportBatch.uploaded_by.is_(None)))
    return q.order_by(ImportBatch.created_at.desc()).offset(skip).limit(limit).all()


@router.get("/{import_id}/analysis")
async def get_import_analysis(
    import_id: str,
    refresh: bool = Query(False, description="Force re-computation of batch forensic analysis"),
    db: Session = Depends(get_db),
    _user = Depends(get_current_user)
):
    """Return the complete forensic analysis report for an uploaded import batch."""
    batch = db.query(ImportBatch).filter(ImportBatch.id == import_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")
    return await _compute_batch_analysis(db, batch, force_refresh=refresh)


@router.get("/{import_id}", response_model=ImportBatchOut)
def get_import_batch(import_id: str, db: Session = Depends(get_db), _user = Depends(get_current_user)):
    """Retrieve metadata for a specific import batch."""
    batch = db.query(ImportBatch).filter(ImportBatch.id == import_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")
    return batch


@router.get("/{import_id}/errors", response_model=List[ImportRowErrorOut])
def get_import_errors(
    import_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user = Depends(get_current_user)
):
    """Retrieve quarantined row-level validation errors for an import batch."""
    return db.query(ImportRowError).filter(ImportRowError.import_id == import_id).order_by(ImportRowError.row_number.asc()).offset(skip).limit(limit).all()


@router.get("/benchmark/uci-retail-sample")
def download_uci_retail_sample(_user = Depends(get_current_user)):
    """Download the benchmark CSV conforming to the UCI Online Retail II schema."""
    sample_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "ml", "data", "uci_online_retail_ii_sample.csv"))
    if not os.path.exists(sample_path):
        sample_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml", "data", "uci_online_retail_ii_sample.csv"))
    if not os.path.exists(sample_path):
        raise HTTPException(status_code=404, detail="UCI Online Retail II benchmark file not generated yet")
    return FileResponse(
        path=sample_path,
        filename="uci_online_retail_ii_benchmark.csv",
        media_type="text/csv"
    )
