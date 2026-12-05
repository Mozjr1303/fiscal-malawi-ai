"""
Bank & mobile-money CSV statement parser with automatic header detection.
Supports separate Debit/Credit columns or a single signed Amount column,
plus standard accounting number formats such as `1,234.56`, `MWK 1,234.56`, and `(1,234.56)`.
"""
import csv
import io
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

HEADER_ALIASES: Dict[str, List[str]] = {
    "date": ["date", "value date", "txn date", "transaction date", "posting date", "trans date", "book date"],
    "narrative": ["narrative", "description", "details", "particulars", "memo", "payee", "beneficiary", "remarks", "narration"],
    "reference": ["reference", "ref", "cheque no", "cheque number", "check no", "trans ref", "txn ref", "receipt no", "document no", "voucher"],
    "debit": ["debit", "withdrawal", "withdrawals", "money out", "paid out", "dr", "debit amount", "outflow"],
    "credit": ["credit", "deposit", "deposits", "money in", "paid in", "cr", "credit amount", "inflow"],
    "amount": ["amount", "transaction amount", "txn amount", "value", "net amount"],
    "direction": ["type", "dr/cr", "drcr", "direction", "cr/dr"],
}

DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%d.%m.%Y",
)


def _norm(h: str) -> str:
    return re.sub(r"\s+", " ", (h or "").strip().lower().replace("_", " "))


def detect_columns(headers: List[str], manual_map: Optional[Dict[str, str]] = None) -> Dict[str, Optional[str]]:
    """Map canonical roles (`date`, `narrative`, `reference`, `debit`, `credit`, `amount`, `direction`) to CSV header names."""
    mapping: Dict[str, Optional[str]] = {k: None for k in HEADER_ALIASES}
    norm_to_orig = {_norm(h): h for h in headers if h is not None}

    for role, aliases in HEADER_ALIASES.items():
        # Exact normalized alias match first
        for alias in aliases:
            if alias in norm_to_orig:
                mapping[role] = norm_to_orig[alias]
                break
        if mapping[role]:
            continue
        # Substring fallback (e.g. "Debit (MWK)" -> debit)
        for norm_h, orig_h in norm_to_orig.items():
            if any(alias in norm_h for alias in aliases):
                if orig_h not in mapping.values():
                    mapping[role] = orig_h
                    break

    if manual_map:
        for role, col_name in manual_map.items():
            if role in mapping and col_name:
                mapping[role] = col_name

    return mapping


def parse_money(raw: Any) -> Optional[Decimal]:
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or s in ("-", "--", "N/A", "null", "None"):
        return None
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1].strip()
    # Strip currency prefixes/suffixes like MWK, MK, USD, ZAR
    s = re.sub(r"(?i)\b(mwk|mk|usd|zar|gbp|eur)\b", "", s).strip()
    s = s.replace(",", "").replace(" ", "")
    if not s:
        return None
    try:
        val = Decimal(s)
        return -abs(val) if negative else val
    except InvalidOperation:
        return None


def parse_date(raw: Any) -> Optional[datetime]:
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    # Strip trailing time or timezone if ISO
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None


def parse_statement_csv(
    raw_bytes: bytes,
    manual_map: Optional[Dict[str, str]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Optional[str]], int]:
    """
    Parse bank statement CSV bytes.
    Returns `(parsed_lines, detected_columns, rejected_count)`.
    Raises `ValueError` if required columns (`date`, and either `debit`/`credit` or `amount`) cannot be found.
    """
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []
    if not headers:
        raise ValueError("CSV file has no header row.")

    col_map = detect_columns(headers, manual_map=manual_map)
    if not col_map["date"]:
        raise ValueError(f"Could not detect a Date column from headers: {headers}. Supply a manual column mapping.")
    if not (col_map["debit"] or col_map["credit"] or col_map["amount"]):
        raise ValueError(f"Could not detect Debit/Credit or Amount column from headers: {headers}. Supply a manual column mapping.")

    lines: List[Dict[str, Any]] = []
    rejected = 0

    for row_num, row in enumerate(reader, start=2):
        dt = parse_date(row.get(col_map["date"]))
        if not dt:
            rejected += 1
            continue

        direction = "debit"
        amount: Optional[Decimal] = None

        debit_val = parse_money(row.get(col_map["debit"])) if col_map["debit"] else None
        credit_val = parse_money(row.get(col_map["credit"])) if col_map["credit"] else None

        if debit_val is not None and abs(debit_val) > 0:
            direction = "debit"
            amount = abs(debit_val)
        elif credit_val is not None and abs(credit_val) > 0:
            direction = "credit"
            amount = abs(credit_val)
        elif col_map["amount"]:
            amt_val = parse_money(row.get(col_map["amount"]))
            if amt_val is None or amt_val == 0:
                rejected += 1
                continue
            dir_raw = str(row.get(col_map["direction"], "")).strip().lower() if col_map["direction"] else ""
            if dir_raw in ("cr", "credit", "deposit", "in"):
                direction = "credit"
                amount = abs(amt_val)
            elif dir_raw in ("dr", "debit", "withdrawal", "out"):
                direction = "debit"
                amount = abs(amt_val)
            else:
                # Convention: negative amount = money out (debit), positive = money in (credit)
                direction = "debit" if amt_val < 0 else "credit"
                amount = abs(amt_val)
        else:
            rejected += 1
            continue

        ref = str(row.get(col_map["reference"], "")).strip() if col_map["reference"] else ""
        narrative = str(row.get(col_map["narrative"], "")).strip() if col_map["narrative"] else ""

        lines.append({
            "source_row_number": row_num,
            "line_date": dt,
            "amount": amount.quantize(Decimal("0.01")),
            "direction": direction,
            "reference": ref or None,
            "narrative": narrative or None,
        })

    return lines, col_map, rejected
