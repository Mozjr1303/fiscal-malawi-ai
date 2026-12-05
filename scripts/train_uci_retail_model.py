"""
Model Training on User UCI Online Retail II Dataset
Trains both the Supervised Random Forest Classifier and the Unsupervised Isolation Forest
using the user-provided 120-row UCI Online Retail II fiscal dataset.
Outputs model performance benchmarks and saves trained model artifacts to ml/models/.
"""

import sys
import os
import csv
import json
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from typing import Optional, Dict, Any, List

# Add root and backend to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(ROOT_DIR))

from app.detection.random_forest_detector import InvoiceFraudClassifier, random_forest_detector
from app.detection.isolation_forest import IsolationForestDetector, ml_detector
from app.detection.rules import FiscalRuleEngine
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score, f1_score, precision_score, recall_score, accuracy_score

def train_from_uci_dataset(csv_path: Optional[str] = None):
    if not csv_path:
        path = ROOT_DIR / "ml" / "data" / "user_uci_upload.csv"
    else:
        path = Path(csv_path)
        if not path.is_absolute():
            path = ROOT_DIR / path

    if not path.exists():
        raise FileNotFoundError(f"UCI dataset not found at {path}")

    print("===================================================================")
    print("  MALAWI FISCALGUARD — MACHINE LEARNING MODEL TRAINING PIPELINE")
    print(f"  Input Dataset: {csv_path}")
    print("  Currencies: GBP -> Normalized to Malawi Kwacha (1 GBP = 2,250 MWK)")
    print("  Statutory Schedule: Malawi Taxation Act (16.5% Standard VAT)")
    print("===================================================================\n")

    # 1. Load raw UCI data
    df = pd.read_csv(path)
    print(f"[*] Ingested {len(df)} records with columns: {df.columns.tolist()}")

    # 2. Extract Customer Statistics (Vendor Baselines)
    # Calculate order values in MWK
    exchange_rate = 2250.0
    records = []
    
    for idx, row in df.iterrows():
        inv_no = str(row["Invoice"]).strip()
        stock_code = str(row["StockCode"]).strip()
        desc = str(row["Description"]).strip()
        qty = float(row["Quantity"])
        price = float(row["Price"])
        cust_id = str(row["Customer ID"]).strip() if pd.notna(row["Customer ID"]) else "10001"
        country = str(row["Country"]).strip() if pd.notna(row["Country"]) else "Malawi"
        date_str = str(row["InvoiceDate"]).strip()

        is_cancellation = inv_no.upper().startswith("C") or qty < 0
        line_val_mwk = abs(qty * price * exchange_rate)

        if is_cancellation:
            taxable = 0.0
            vat = 0.0
            total = 0.0
            payment_amount = line_val_mwk
            payment_ref = f"CR-NOTE-{inv_no}"
            label = 1 # Anomaly / Ghost Invoicing or unearned credit release
            anomaly_type = "Phantom Refund / Credit Note Without Sales Tax"
        else:
            taxable = line_val_mwk
            vat = round(taxable * 0.165, 2)
            total = round(taxable + vat, 2)
            payment_amount = total
            payment_ref = f"SETTLE-{inv_no}"
            # Flag extreme price items (e.g., MANUAL with unit price 55, or high quantity bank charges)
            if price >= 50.0 or (desc == "Bank Charges" and qty >= 30):
                label = 1
                anomaly_type = "Extreme Unit Price / High-Value Bank Adjustment"
            else:
                label = 0
                anomaly_type = "Normal Commercial Supply"

        records.append({
            "invoice_number": inv_no,
            "stock_code": stock_code,
            "description": desc,
            "quantity": qty,
            "unit_price": price,
            "customer_id": cust_id,
            "country": country,
            "date": date_str,
            "line_val_mwk": line_val_mwk,
            "taxable_amount": taxable,
            "vat_amount": vat,
            "total_amount": total,
            "payment_amount": payment_amount,
            "payment_reference": payment_ref,
            "label": label,
            "anomaly_type": anomaly_type
        })

    rec_df = pd.DataFrame(records)

    # Compute Customer ID baselines (mean, std, count)
    cust_groups = rec_df.groupby("customer_id")["line_val_mwk"]
    cust_means = cust_groups.mean().to_dict()
    cust_stds = cust_groups.std(ddof=0).fillna(1.0).to_dict()
    cust_counts = rec_df["customer_id"].value_counts().to_dict()

    print(f"[*] Parsed {len(rec_df)} transactions across {len(cust_counts)} customer accounts.")
    print(f"    - Cancellations / Credit Notes: {len(rec_df[rec_df['label'] == 1])}")
    print(f"    - Genuine Sales Invoices: {len(rec_df[rec_df['label'] == 0])}")

    # 3. Extract Supervised Random Forest Features
    X_rf = []
    y_rf = []
    for r in records:
        cid = r["customer_id"]
        amt = r["total_amount"] if r["total_amount"] > 0 else r["line_val_mwk"]
        is_round = 1.0 if (amt >= 50000.0 and amt % 50000.0 == 0.0) else 0.0
        num_digits = float(len(str(int(max(1.0, amt)))))
        v_freq = float(cust_counts.get(cid, 10))
        mean_val = cust_means.get(cid, 150000.0)
        std_val = cust_stds.get(cid, 75000.0)
        z_score = float((amt - mean_val) / std_val) if std_val > 0 else 0.0

        X_rf.append([amt, is_round, num_digits, v_freq, z_score])
        y_rf.append(r["label"])

    X_rf = np.array(X_rf, dtype=np.float64)
    y_rf = np.array(y_rf, dtype=np.int32)

    # 4. Train Supervised Random Forest Classifier
    print("\n-------------------------------------------------------------------")
    print("  1. TRAINING SUPERVISED RANDOM FOREST CLASSIFIER")
    print("-------------------------------------------------------------------")
    rf_detector = InvoiceFraudClassifier(model_version="rf-uci-retail-v2.0")
    
    # 5-fold Stratified Cross-Validation evaluation
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = []
    cv_f1 = []
    for train_idx, val_idx in skf.split(X_rf, y_rf):
        X_tr, X_val = X_rf[train_idx], X_rf[val_idx]
        y_tr, y_val = y_rf[train_idx], y_rf[val_idx]
        
        clf = InvoiceFraudClassifier(model_version="rf-cv-temp")
        clf.fit_features(X_tr, y_tr)
        
        X_val_scaled = clf.scaler.transform(X_val)
        preds = clf.model.predict(X_val_scaled)
        cv_scores.append(accuracy_score(y_val, preds))
        cv_f1.append(f1_score(y_val, preds, zero_division=0))

    print(f"[+] 5-Fold Stratified Cross-Validation:")
    print(f"    - Mean Accuracy: {np.mean(cv_scores)*100:.2f}% (std: {np.std(cv_scores)*100:.2f}%)")
    print(f"    - Mean F1-Score: {np.mean(cv_f1)*100:.2f}% (std: {np.std(cv_f1)*100:.2f}%)")

    # Fit final model on the full UCI dataset
    rf_detector.fit_features(X_rf, y_rf, metadata={
        "training_source": "UCI Online Retail II",
        "sample_count": len(y_rf),
        "fraud_count": int(np.sum(y_rf)),
        "normal_count": int(len(y_rf) - np.sum(y_rf)),
        "accuracy_cv": float(np.mean(cv_scores)),
        "f1_cv": float(np.mean(cv_f1)),
        "trained_at": datetime.now().isoformat()
    })

    # Save to disk
    rf_model_path = ROOT_DIR / "ml" / "models" / "random_forest_detector.joblib"
    rf_detector.save(str(rf_model_path))
    print(f"[+] Saved Random Forest checkpoint -> {rf_model_path}")

    # Update active singleton
    random_forest_detector.load(str(rf_model_path))

    # 5. Train Unsupervised Isolation Forest Detector
    print("\n-------------------------------------------------------------------")
    print("  2. TRAINING UNSUPERVISED ISOLATION FOREST DETECTOR")
    print("-------------------------------------------------------------------")
    if_detector = IsolationForestDetector(
        contamination=0.10,
        model_version="iforest-v2.0-retail-benchmark"
    )

    # Format transactions for Isolation Forest feature extractor
    if_inputs = []
    for r in records:
        cid = r["customer_id"]
        if_inputs.append({
            "total_amount": r["total_amount"],
            "taxable_amount": r["taxable_amount"],
            "vat_amount": r["vat_amount"],
            "payment_amount": r["payment_amount"],
            "payment_reference": r["payment_reference"],
            "taxpayer_median": cust_means.get(cid, 50000.0)
        })

    if_detector.fit(if_inputs)
    
    # Save Isolation Forest checkpoints
    if_model_path = ROOT_DIR / "ml" / "models" / "iforest-v1.0-synthetic.joblib"
    if_detector.save(str(if_model_path))
    if_custom_path = ROOT_DIR / "ml" / "models" / "iforest-uci-retail.joblib"
    if_detector.save(str(if_custom_path))
    print(f"[+] Saved Isolation Forest checkpoint -> {if_model_path}")
    print(f"[+] Saved Isolation Forest custom checkpoint -> {if_custom_path}")

    # Update active singleton
    ml_detector.load(str(if_model_path))

    # 6. Overall Ensemble Benchmark Evaluation
    print("\n-------------------------------------------------------------------")
    print("  3. EVALUATING HYBRID ENSEMBLE (RULES + ISOLATION FOREST + RANDOM FOREST)")
    print("-------------------------------------------------------------------")
    rule_engine = FiscalRuleEngine()
    
    class MockTransaction:
        def __init__(self, item):
            self.taxable_amount = Decimal(str(item["taxable_amount"]))
            self.vat_amount = Decimal(str(item["vat_amount"]))
            self.total_amount = Decimal(str(item["total_amount"]))
            self.invoice_number = item["invoice_number"]
            self.business_reference = f"TPIN-RET-{item['customer_id']}"
            self.payment_reference = item["payment_reference"]
            self.payment_amount = Decimal(str(item["payment_amount"])) if item["payment_amount"] else None
            self.transaction_date = item["date"]

    rule_flags = []
    rf_flags = []
    if_flags = []
    ensemble_flags = []

    for i, r in enumerate(records):
        # A. Rule Engine
        tx_obj = MockTransaction(r)
        history = {
            "mean": cust_means.get(r["customer_id"], 150000.0),
            "std": cust_stds.get(r["customer_id"], 75000.0),
            "median": cust_means.get(r["customer_id"], 150000.0),
            "count": cust_counts.get(r["customer_id"], 10)
        }
        violations = rule_engine.evaluate_transaction(tx_obj, business_history=history)
        has_rule = len(violations) > 0
        rule_flags.append(1 if has_rule else 0)

        # B. Random Forest
        rf_pred = rf_detector.model.predict(rf_detector.scaler.transform([X_rf[i]]))[0]
        rf_flags.append(rf_pred)

        # C. Isolation Forest
        if_res = if_detector.predict([if_inputs[i]])[0]
        if_flags.append(1 if if_res.is_anomaly else 0)

        # Ensemble Decision: Flagged if either RF, IF, or Rule violation triggers
        is_ens = (has_rule or rf_pred == 1 or if_res.is_anomaly)
        ensemble_flags.append(1 if is_ens else 0)

    # Print Confusion Matrix and Metrics
    y_true = y_rf
    print(f"\nModel Performance on Ingested UCI Records ({len(y_true)} items):")
    print(f"  • Ground Truth Anomalies: {int(np.sum(y_true))} (Cancellations, credit releases, extreme outliers)")
    print(f"  • Ground Truth Normal:    {int(len(y_true) - np.sum(y_true))}")
    print(f"")
    print(f"  • Random Forest Accuracy: {accuracy_score(y_true, rf_flags)*100:.2f}% | F1: {f1_score(y_true, rf_flags):.4f}")
    print(f"  • Isolation Forest Recog: {accuracy_score(y_true, if_flags)*100:.2f}% | Outliers Flagged: {int(np.sum(if_flags))}")
    print(f"  • Rule Engine Hits:       {int(np.sum(rule_flags))} records flagged")
    print(f"  • Hybrid Ensemble F1:     {f1_score(y_true, ensemble_flags):.4f} | Recall: {recall_score(y_true, ensemble_flags)*100:.2f}%")

    print("\n===================================================================")
    print("  MODEL TRAINING COMPLETE AND ACTIVE IN MALAWIFISCALGUARD")
    print("===================================================================")

    return {
        "status": "success",
        "sample_count": len(records),
        "rf_accuracy": float(accuracy_score(y_true, rf_flags)),
        "rf_f1": float(f1_score(y_true, rf_flags)),
        "ensemble_recall": float(recall_score(y_true, ensemble_flags)),
        "ensemble_f1": float(f1_score(y_true, ensemble_flags))
    }

if __name__ == "__main__":
    train_from_uci_dataset()
