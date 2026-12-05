"""
Chronological Train / Validation / Untouched-Test ML Training & Calibration Pipeline
(FinGuard AI Sections 3.4, 3.5, 3.8, 7.1, 7.3).

Follows every experimental safeguard from the design specification:
1. Clearly labels synthetic benchmark datasets as synthetic.
2. Uses chronological 60% train / 20% validation / 20% untouched test split (zero leakage).
3. Fits StandardScaler ONLY on training features.
4. Trains Logistic Regression (baseline), Random Forest (primary supervised model), and
   Isolation Forest (unsupervised anomaly detector fit on legitimate training rows).
5. Tunes supervised threshold and Isolation Forest score quantiles on Validation data ONLY.
6. Evaluates once on the untouched Test set: Precision, Recall, F1, PR-AUC, FPR,
   Confusion Matrix, and inference latency — including Hybrid Combined Risk comparison.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional, Tuple
import joblib
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.preprocessing import StandardScaler

from app.core.config import settings
from app.detection.features import MODEL_FEATURE_COLS, compute_transaction_features, vectorize_features

ARTIFACT_PATH = Path(settings.MODEL_ARTIFACTS_DIR) / "finguard_hybrid_bundle.joblib"


def generate_chronological_synthetic_dataset(n_records: int = 2400, seed: int = 42) -> List[Dict[str, Any]]:
    """
    Generate a documented chronological synthetic banking transaction dataset (~5.8% fraud rate)
    across 60 pseudonymous customers so behavioural, velocity, and channel-shift features are meaningful.
    """
    rng = np.random.RandomState(seed)
    base_time = datetime(2026, 9, 1, 8, 0, tzinfo=timezone.utc)
    channels = ["mobile", "pos", "web", "atm"]
    tx_types = ["transfer", "payment", "withdrawal"]

    customers = []
    for c_idx in range(60):
        customers.append({
            "customer_id": f"CUST-{1000 + c_idx}",
            "usual_channel": channels[c_idx % len(channels)],
            "median_amt": float(rng.uniform(25000.0, 220000.0)),
            "usual_hour": int(rng.randint(8, 18)),
            "known_recipients": [f"REC-{c_idx}-{r}" for r in range(1, 5)],
        })

    rows: List[Dict[str, Any]] = []
    cur_time = base_time
    for i in range(n_records):
        cur_time = cur_time + timedelta(minutes=int(rng.randint(4, 28)))
        cust = customers[int(rng.randint(0, len(customers)))]

        # After initial warm-up history, inject ~6% realistic multi-pattern fraud scenarios
        is_fraud = 1 if (i > 240 and rng.rand() < 0.06) else 0
        if is_fraud:
            scenario = rng.choice(["unusual_amount", "rapid_burst", "new_recipient", "combined"])
            if scenario == "unusual_amount":
                amt = round(cust["median_amt"] * float(rng.uniform(6.0, 14.0)), 2)
                ch = cust["usual_channel"]
                rec = cust["known_recipients"][0]
                ts = cur_time.replace(hour=cust["usual_hour"])
            elif scenario == "rapid_burst":
                amt = round(cust["median_amt"] * float(rng.uniform(2.0, 4.5)), 2)
                ch = "mobile"
                rec = f"REC-NEW-{rng.randint(500, 999)}"
                ts = cur_time
                # Inject 3 rapid preceding transfers within 15 minutes for velocity burst
                for b in range(2):
                    rows.append({
                        "transaction_id": f"SYN-{i}-B{b}",
                        "customer_id": cust["customer_id"],
                        "amount": round(amt * 0.65, 2),
                        "timestamp": ts - timedelta(minutes=(2 - b) * 4),
                        "channel": ch,
                        "transaction_type": "transfer",
                        "recipient_id": rec,
                        "label": 1,
                    })
            elif scenario == "new_recipient":
                amt = round(cust["median_amt"] * float(rng.uniform(3.0, 6.0)), 2)
                ch = "web" if cust["usual_channel"] != "web" else "atm"
                rec = f"REC-NEW-{rng.randint(500, 999)}"
                ts = cur_time.replace(hour=int(rng.choice([1, 2, 3, 23])))
            else:
                amt = float(rng.choice([750000.0, 1250000.0, 2500000.0]))
                ch = "web" if cust["usual_channel"] != "web" else "mobile"
                rec = f"REC-NEW-{rng.randint(500, 999)}"
                ts = cur_time.replace(hour=2)
        else:
            amt = round(max(1500.0, cust["median_amt"] * float(rng.lognormal(0.0, 0.35))) + float(rng.choice([0.0, 250.0, 75.0])), 2)
            ch = cust["usual_channel"] if rng.rand() < 0.90 else str(rng.choice(channels))
            rec = str(rng.choice(cust["known_recipients"])) if rng.rand() < 0.92 else f"REC-NEW-{rng.randint(100, 200)}"
            hr = int(np.clip(cust["usual_hour"] + int(rng.randint(-3, 4)), 6, 21))
            ts = cur_time.replace(hour=hr)

        rows.append({
            "transaction_id": f"SYN-{i:05d}",
            "customer_id": cust["customer_id"],
            "amount": amt,
            "timestamp": ts,
            "channel": ch,
            "transaction_type": str(rng.choice(tx_types)),
            "recipient_id": rec,
            "label": is_fraud,
        })

    rows.sort(key=lambda r: r["timestamp"])
    return rows


def _compute_metrics(y_true: np.ndarray, probs: np.ndarray, threshold: float, latency_ms: float) -> Dict[str, Any]:
    preds = (probs >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, preds, labels=[0, 1]).ravel()
    pr_auc = float(average_precision_score(y_true, probs)) if len(np.unique(y_true)) > 1 else 0.0
    return {
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, preds, zero_division=0)), 4),
        "pr_auc": round(pr_auc, 4),
        "false_positive_rate": round(float(fp / max(1, fp + tn)), 4),
        "confusion_matrix": {"tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn)},
        "threshold": round(float(threshold), 3),
        "test_samples": int(len(y_true)),
        "positive_samples": int(np.sum(y_true)),
        "latency_ms_per_batch": round(latency_ms, 2),
    }


def train_and_evaluate_hybrid_suite(records: Optional[List[Dict[str, Any]]] = None, dataset_name: str = "Synthetic Banking Stream (3-Scenario Chronological)") -> Dict[str, Any]:
    """
    Runs chronological 60/20/20 split, fits preprocessing ONLY on train, trains
    LogisticRegression + RandomForest + IsolationForest, tunes thresholds on validation,
    and reports honest held-out test metrics for each model and the calibrated combined score.
    """
    raw_rows = records if records is not None else generate_chronological_synthetic_dataset()
    raw_rows = sorted(raw_rows, key=lambda r: r["timestamp"])

    history_by_cust: Dict[str, List[Dict[str, Any]]] = {}
    X_list: List[List[float]] = []
    y_list: List[int] = []
    beh_scores: List[Optional[float]] = []

    for r in raw_rows:
        cid = r["customer_id"]
        past = history_by_cust.get(cid, [])
        feats, b_score, _, _ = compute_transaction_features(
            amount=r["amount"],
            timestamp=r["timestamp"],
            channel=r.get("channel", "mobile"),
            recipient_id=r.get("recipient_id"),
            past_records=past,
        )
        X_list.append(vectorize_features(feats))
        y_list.append(int(r.get("label", 0)))
        beh_scores.append(b_score)
        history_by_cust.setdefault(cid, []).append(r)

    X = np.array(X_list, dtype=np.float64)
    y = np.array(y_list, dtype=np.int32)
    n = len(X)
    n_train = int(n * 0.60)
    n_val = int(n * 0.80)

    X_train, y_train = X[:n_train], y[:n_train]
    X_val, y_val = X[n_train:n_val], y[n_train:n_val]
    X_test, y_test = X[n_val:], y[n_val:]
    beh_test = beh_scores[n_val:]

    # Fit scaler strictly on training split
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_val_s = scaler.transform(X_val)
    X_test_s = scaler.transform(X_test)

    # 1. Baseline: Logistic Regression
    lr = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)
    lr.fit(X_train_s, y_train)
    lr_val_probs = lr.predict_proba(X_val_s)[:, 1]
    best_lr_th = max(np.linspace(0.25, 0.85, 13), key=lambda th: f1_score(y_val, (lr_val_probs >= th).astype(int), zero_division=0))

    # 2. Primary Supervised: Random Forest
    rf = RandomForestClassifier(n_estimators=120, max_depth=10, class_weight="balanced", random_state=42, n_jobs=1)
    rf.fit(X_train_s, y_train)
    rf_val_probs = rf.predict_proba(X_val_s)[:, 1]
    best_rf_th = max(np.linspace(0.25, 0.85, 13), key=lambda th: f1_score(y_val, (rf_val_probs >= th).astype(int), zero_division=0))

    # 3. Unsupervised: Isolation Forest fit on legitimate training subset
    X_train_legit = X_train_s[y_train == 0] if np.sum(y_train == 0) >= 20 else X_train_s
    iso = IsolationForest(contamination=0.06, n_estimators=120, random_state=42, n_jobs=1)
    iso.fit(X_train_legit)
    val_raw_iso = -iso.score_samples(X_val_s)  # higher = more anomalous
    iso_low = float(np.percentile(val_raw_iso, 5))
    iso_high = float(np.percentile(val_raw_iso, 99))

    def _map_iso(raw_neg_scores: np.ndarray) -> np.ndarray:
        span = max(1e-6, iso_high - iso_low)
        return np.clip(((raw_neg_scores - iso_low) / span) * 100.0, 0.0, 100.0)

    # Evaluate once on untouched test set
    t0 = time.perf_counter()
    lr_test_probs = lr.predict_proba(X_test_s)[:, 1]
    lr_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    rf_test_probs = rf.predict_proba(X_test_s)[:, 1]
    rf_ms = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    iso_test_scores_100 = _map_iso(-iso.score_samples(X_test_s))
    iso_ms = (time.perf_counter() - t0) * 1000.0

    # Combined calibrated risk (w1=0.45 supervised, w2=0.25 anomaly, w3=0.30 behaviour when available)
    combined_test_probs = []
    for i in range(len(X_test)):
        f_s = float(rf_test_probs[i])
        a_s = float(iso_test_scores_100[i]) / 100.0
        b_val = beh_test[i]
        if b_val is not None:
            comb = (0.45 * f_s + 0.25 * a_s + 0.30 * (b_val / 100.0))
        else:
            comb = (0.64 * f_s + 0.36 * a_s)
        combined_test_probs.append(comb)
    combined_arr = np.array(combined_test_probs)

    results = {
        "dataset": dataset_name,
        "split_strategy": f"Chronological 60/20/20 (Train={len(X_train)}, Val={len(X_val)}, Test={len(X_test)})",
        "logistic_regression": _compute_metrics(y_test, lr_test_probs, float(best_lr_th), lr_ms),
        "random_forest": _compute_metrics(y_test, rf_test_probs, float(best_rf_th), rf_ms),
        "isolation_forest": _compute_metrics(y_test, iso_test_scores_100 / 100.0, 0.60, iso_ms),
        "hybrid_combined": _compute_metrics(y_test, combined_arr, 0.45, rf_ms + iso_ms),
        "feature_importances": {
            MODEL_FEATURE_COLS[i]: round(float(imp), 4)
            for i, imp in enumerate(rf.feature_importances_)
        },
    }

    ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "scaler": scaler,
        "logistic_regression": lr,
        "random_forest": rf,
        "isolation_forest": iso,
        "lr_threshold": float(best_lr_th),
        "rf_threshold": float(best_rf_th),
        "iso_low": iso_low,
        "iso_high": iso_high,
        "evaluation": results,
        "version": "hybrid-rf-iso-v2.0",
    }, str(ARTIFACT_PATH))

    return results


class HybridModelBundle:
    """Loaded runtime bundle providing calibrated supervised probability + Isolation Forest anomaly score."""

    def __init__(self):
        self.bundle: Optional[Dict[str, Any]] = None
        self.ensure_loaded()

    def ensure_loaded(self) -> Dict[str, Any]:
        if self.bundle is not None:
            return self.bundle
        if ARTIFACT_PATH.exists():
            try:
                self.bundle = joblib.load(str(ARTIFACT_PATH))
                return self.bundle
            except Exception:
                pass
        train_and_evaluate_hybrid_suite()
        self.bundle = joblib.load(str(ARTIFACT_PATH))
        return self.bundle

    def reload(self, results: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self.bundle = joblib.load(str(ARTIFACT_PATH))
        return self.bundle

    def score_feature_vector(self, features: Dict[str, Any]) -> Dict[str, Any]:
        b = self.ensure_loaded()
        vec = np.array([vectorize_features(features)], dtype=np.float64)
        vec_s = b["scaler"].transform(vec)
        fraud_prob = float(b["random_forest"].predict_proba(vec_s)[0, 1])
        lr_prob = float(b["logistic_regression"].predict_proba(vec_s)[0, 1])
        raw_neg = float(-b["isolation_forest"].score_samples(vec_s)[0])
        span = max(1e-6, float(b["iso_high"]) - float(b["iso_low"]))
        anomaly_score = float(np.clip(((raw_neg - float(b["iso_low"])) / span) * 100.0, 0.0, 100.0))
        return {
            "fraud_probability": round(fraud_prob, 4),
            "fraud_score": round(fraud_prob * 100.0, 1),
            "baseline_lr_probability": round(lr_prob, 4),
            "anomaly_score": round(anomaly_score, 1),
            "anomaly_raw": round(raw_neg, 4),
            "rf_threshold": float(b.get("rf_threshold", 0.5)),
            "model_version": str(b.get("version", "hybrid-rf-iso-v2.0")),
        }


hybrid_bundle = HybridModelBundle()
