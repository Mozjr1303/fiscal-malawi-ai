import os
import sys
import csv
from pathlib import Path
from decimal import Decimal

# Add root and backend to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(ROOT_DIR))

from app.detection.rules import FiscalRuleEngine
from app.detection.isolation_forest import IsolationForestDetector
from app.detection.evaluation import evaluate_detection_performance
from scripts.generate_demo_data import generate_dataset

class MockTx:
    def __init__(self, d):
        self.taxable_amount = Decimal(d["taxable_amount"])
        self.vat_amount = Decimal(d["vat_amount"])
        self.total_amount = Decimal(d["total_amount"])
        self.invoice_number = d["invoice_number"]
        self.business_reference = d["business_reference"]
        self.payment_reference = d.get("payment_reference")
        self.payment_amount = Decimal(d["payment_amount"]) if d.get("payment_amount") else None

def evaluate_models():
    data_path = Path("ml/data/malawi_fiscal_ground_truth.csv")
    if not data_path.exists():
        generate_dataset(5000, anomaly_rate=0.08)

    rows = []
    with open(data_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)

    print(f"\n=======================================================")
    print(f"  MALAWI FISCALGUARD - MODEL BENCHMARK EVALUATION")
    print(f"  Total Records: {len(rows)} | Ground Truth Source: Synthetic Audit Trail")
    print(f"=======================================================\n")

    ground_truth = [int(r["is_anomaly"]) for r in rows]
    categories = [r["anomaly_type"] for r in rows]

    # 1. Deterministic Rule Engine Evaluation
    rule_engine = FiscalRuleEngine()
    seen = set()
    rule_preds = []
    for r in rows:
        tx = MockTx(r)
        violations = rule_engine.evaluate_transaction(tx, seen_invoices_in_batch=seen)
        key = f"{r['business_reference']}::{r['invoice_number']}"
        seen.add(key)
        rule_preds.append(1 if len(violations) > 0 else 0)

    rule_eval = evaluate_detection_performance(ground_truth, rule_preds, categories)

    # 2. Machine Learning (Isolation Forest) Evaluation
    detector = IsolationForestDetector(model_version="iforest-v1.0-synthetic")
    detector.fit(rows)
    ml_results = detector.predict(rows)
    ml_preds = [1 if res.is_anomaly else 0 for res in ml_results]
    ml_eval = evaluate_detection_performance(ground_truth, ml_preds, categories)

    # 3. Hybrid Ensemble Evaluation (Rules OR ML)
    ensemble_preds = [1 if (rp == 1 or mp == 1) else 0 for rp, mp in zip(rule_preds, ml_preds)]
    ensemble_eval = evaluate_detection_performance(ground_truth, ensemble_preds, categories)

    print("--- 1. DETERMINISTIC STATUTORY RULES ---")
    for k, v in rule_eval["metrics"].items():
        print(f"  {k:25}: {v}")
    print(f"  Confusion Matrix: {rule_eval['confusion_matrix']}")

    print("\n--- 2. UNSUPERVISED ISOLATION FOREST (ML) ---")
    for k, v in ml_eval["metrics"].items():
        print(f"  {k:25}: {v}")
    print(f"  Confusion Matrix: {ml_eval['confusion_matrix']}")

    print("\n--- 3. HYBRID DETECTION ENSEMBLE (FISCALGUARD CORE) ---")
    for k, v in ensemble_eval["metrics"].items():
        print(f"  {k:25}: {v}")
    print(f"  Confusion Matrix: {ensemble_eval['confusion_matrix']}")

    print("\n--- DETECTION RATE BY ANOMALY CATEGORY ---")
    for cat, stats in ensemble_eval["category_breakdown"].items():
        rate_pct = stats["detection_rate"] * 100
        print(f"  {cat:35}: {stats['detected']}/{stats['total_planted']} ({rate_pct:.1f}%)")

    return ensemble_eval

if __name__ == "__main__":
    evaluate_models()
