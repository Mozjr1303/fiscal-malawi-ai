"""
Customer-level feature engineering and behavioural profile builder (FinGuard AI Section 3.3 & 3.6).

Strictly enforces temporal ordering: every historical feature (`transactions_1h`,
`amount_sum_24h`, `amount_vs_customer_median`, `new_recipient`, `channel_change`,
and `behaviour_score`) is computed using *only* transactions strictly earlier than
the current transaction's timestamp. When fewer than MIN_HISTORY_RECORDS prior
transactions exist for a customer, `behaviour_status` is explicitly marked
`NOT_AVAILABLE` rather than inventing a false confidence score.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
import math


MIN_HISTORY_RECORDS = 3

MODEL_FEATURE_COLS = [
    "amount_log",
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "transactions_1h",
    "amount_sum_24h_log",
    "amount_vs_customer_median",
    "new_recipient",
    "channel_change",
    "is_round_amount",
]


def as_utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if isinstance(dt, str):
        try:
            parsed = datetime.fromisoformat(dt.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return datetime.now(timezone.utc)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def compute_transaction_features(
    amount: float,
    timestamp: datetime,
    channel: str,
    recipient_id: Optional[str],
    past_records: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], Optional[float], str, List[str]]:
    """
    Compute engineered features and behavioural deviation score from `past_records` only.
    Returns `(features_dict, behaviour_score_or_none, behaviour_status, deviation_reasons)`.
    """
    ts = as_utc(timestamp)
    amt = max(0.0, float(amount))
    amount_log = round(math.log1p(amt), 4)
    hour_of_day = ts.hour
    day_of_week = ts.weekday()
    is_weekend = 1 if day_of_week >= 5 else 0
    is_round = 1 if (amt >= 50000.0 and amt % 50000.0 == 0.0) else 0

    # Strictly keep prior transactions only (prevents future leakage)
    prior = [r for r in past_records if as_utc(r["timestamp"]) < ts]
    history_count = len(prior)
    one_hour_ago = ts - timedelta(hours=1)
    day_ago = ts - timedelta(hours=24)

    tx_1h = 0
    sum_24h = 0.0
    prior_amounts: List[float] = []
    prior_recipients = set()
    prior_channels: List[str] = []
    prior_hours: List[int] = []

    for r in prior:
        rts = as_utc(r["timestamp"])
        ramt = float(r.get("amount", 0.0))
        prior_amounts.append(ramt)
        if rts >= one_hour_ago:
            tx_1h += 1
        if rts >= day_ago:
            sum_24h += ramt
        if r.get("recipient_id"):
            prior_recipients.add(str(r["recipient_id"]).strip())
        if r.get("channel"):
            prior_channels.append(str(r["channel"]).strip().lower())
        prior_hours.append(rts.hour)

    usual_channel = Counter(prior_channels).most_common(1)[0][0] if prior_channels else None
    cur_channel = (channel or "mobile").strip().lower()

    if history_count >= MIN_HISTORY_RECORDS:
        sorted_amts = sorted(prior_amounts)
        mid = len(sorted_amts) // 2
        cust_median = sorted_amts[mid] if len(sorted_amts) % 2 == 1 else (sorted_amts[mid - 1] + sorted_amts[mid]) / 2.0
        cust_median = max(1.0, cust_median)
        ratio_vs_median = round(min(amt / cust_median, 50.0), 3)
        new_recipient = 1 if (recipient_id and str(recipient_id).strip() not in prior_recipients) else 0
        channel_change = 1 if (usual_channel and cur_channel != usual_channel) else 0
        mean_hour = sum(prior_hours) / len(prior_hours)
        hour_diff = min(abs(hour_of_day - mean_hour), 24.0 - abs(hour_of_day - mean_hour))
    else:
        cust_median = 0.0
        ratio_vs_median = 1.0
        new_recipient = 0
        channel_change = 0
        hour_diff = 0.0

    # Behavioural deviation score (0..100) only when history is sufficient
    reasons: List[str] = []
    if history_count >= MIN_HISTORY_RECORDS:
        behaviour_status = "AVAILABLE"
        b_score = 0.0
        if ratio_vs_median >= 5.0:
            b_score += 42.0
            reasons.append(f"Amount (MWK {amt:,.2f}) is {ratio_vs_median:.1f}x customer historical median (MWK {cust_median:,.2f}).")
        elif ratio_vs_median >= 2.5:
            b_score += 24.0
            reasons.append(f"Amount is {ratio_vs_median:.1f}x above customer median (MWK {cust_median:,.2f}).")

        if tx_1h >= 3:
            b_score += min(30.0, tx_1h * 8.0)
            reasons.append(f"Velocity burst: {tx_1h} prior transactions within the last hour.")

        if new_recipient == 1:
            b_score += 18.0
            reasons.append(f"New recipient '{recipient_id}' not previously seen in customer history.")

        if channel_change == 1:
            b_score += 12.0
            reasons.append(f"Channel shift from usual '{usual_channel}' to '{cur_channel}'.")

        if hour_diff >= 6.0 or (hour_of_day < 5):
            b_score += 12.0
            reasons.append(f"Unusual transaction hour ({hour_of_day:02d}:00 UTC vs usual ~{int(round(sum(prior_hours)/len(prior_hours))):02d}:00).")

        behaviour_score: Optional[float] = round(min(100.0, b_score), 1)
    else:
        behaviour_status = "NOT_AVAILABLE"
        behaviour_score = None

    features = {
        "amount_log": amount_log,
        "hour_of_day": hour_of_day,
        "day_of_week": day_of_week,
        "is_weekend": is_weekend,
        "transactions_1h": tx_1h,
        "amount_sum_24h": round(sum_24h, 2),
        "amount_sum_24h_log": round(math.log1p(max(0.0, sum_24h)), 4),
        "customer_median": round(cust_median, 2),
        "amount_vs_customer_median": ratio_vs_median,
        "new_recipient": new_recipient,
        "channel_change": channel_change,
        "is_round_amount": is_round,
        "history_count": history_count,
        "usual_channel": usual_channel,
        "behaviour_available": history_count >= MIN_HISTORY_RECORDS,
    }
    return features, behaviour_score, behaviour_status, reasons


def vectorize_features(features: Dict[str, Any]) -> List[float]:
    return [float(features.get(col, 0.0)) for col in MODEL_FEATURE_COLS]
