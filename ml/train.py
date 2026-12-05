import os
import sys
import csv
from pathlib import Path
from datetime import datetime, timezone

# Add root and backend to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(ROOT_DIR))

from app.detection.isolation_forest import IsolationForestDetector
from scripts.generate_demo_data import generate_dataset

def train_model():
    data_path = Path("ml/data/malawi_fiscal_ground_truth.csv")
    if not data_path.exists():
        print("Dataset not found. Generating synthetic transactions...")
        generate_dataset(5000, anomaly_rate=0.08)

    print(f"Loading training data from {data_path}...")
    transactions = []
    with open(data_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            transactions.append(row)

    print(f"Loaded {len(transactions)} transaction records for ML training.")
    detector = IsolationForestDetector(contamination=0.05, model_version="iforest-v1.0-synthetic")
    detector.fit(transactions)

    model_dir = Path("ml/models")
    model_dir.mkdir(parents=True, exist_ok=True)
    out_model_path = model_dir / "iforest-v1.0-synthetic.joblib"
    detector.save(str(out_model_path))

    print(f"Model successfully trained and saved to {out_model_path}")
    print("Features trained on:")
    for fn in detector.FEATURE_NAMES:
        print(f"  - {fn}")

if __name__ == "__main__":
    train_model()
