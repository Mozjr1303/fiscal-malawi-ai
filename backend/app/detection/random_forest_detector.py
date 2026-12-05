"""
Random Forest Fraud Classifier & Feature Extractor
Synthesizes Dhanyaa24's supervised invoice fraud detection methodology:
- Features: amount, is_round_amount, amount_num_digits, vendor_freq, amount_zscore
- Random Forest probability scoring with calibrated risk tiers and explanation factors.
- Adapted for Malawi Kwacha (MWK) currency and statutory 16.5% VAT compliance.
"""

import os
import json
import numpy as np
import joblib
from pathlib import Path
from typing import Dict, Any, List, Optional
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

class InvoiceFraudClassifier:
    """
    Supervised Random Forest Classifier for single-invoice and batch risk scoring.
    Synthesizes Dhanyaa24's supervised invoice fraud detection methodology.
    """

    FEATURE_COLS = ["amount", "is_round_amount", "amount_num_digits", "vendor_freq", "amount_zscore"]

    def __init__(self, model_version: str = "rf-uci-retail-v1.0"):
        self.model_version = model_version
        self.model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight="balanced")
        self.scaler = StandardScaler()
        self.is_trained = False
        self.training_metadata: Dict[str, Any] = {}
        
        # Attempt to load saved artifact or fallback to bootstrap
        if not self.load():
            self._bootstrap_model()

    def _bootstrap_model(self):
        """Train classifier with representative fiscal invoice patterns."""
        rng = np.random.RandomState(42)
        n_samples = 1200
        
        amounts = []
        is_rounds = []
        num_digits = []
        vendor_freqs = []
        z_scores = []
        labels = []

        for _ in range(n_samples):
            # Normal commercial baseline
            is_fraud = rng.rand() < 0.12
            
            if is_fraud:
                # Fraudulent patterns: round numbers, extreme amounts, high z-scores, new vendors
                amt = float(rng.choice([500000.0, 1000000.0, 2500000.0, 5000000.0, 12000000.0]))
                is_round = 1.0 if rng.rand() < 0.85 else 0.0
                v_freq = float(rng.choice([1, 2, 3, 5]))
                z = float(rng.uniform(2.5, 6.0))
            else:
                base = rng.uniform(15000.0, 850000.0)
                cents = rng.choice([0.25, 0.50, 0.75, 0.90, 0.33])
                amt = float(round(base + cents, 2))
                is_round = 1.0 if (amt >= 100000 and amt % 50000 == 0) else 0.0
                v_freq = float(rng.randint(15, 250))
                z = float(rng.normal(0.0, 0.85))

            amounts.append(amt)
            is_rounds.append(is_round)
            num_digits.append(float(len(str(int(max(1.0, amt))))))
            vendor_freqs.append(v_freq)
            z_scores.append(z)
            labels.append(1 if is_fraud else 0)

        X = np.column_stack([amounts, is_rounds, num_digits, vendor_freqs, z_scores])
        y = np.array(labels)

        self.fit_features(X, y, metadata={"source": "bootstrap_synthetic", "sample_count": len(y)})

    def fit_features(self, X: np.ndarray, y: np.ndarray, metadata: Optional[Dict[str, Any]] = None):
        """Train Random Forest classifier on provided feature matrix and labels."""
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)
        self.is_trained = True
        self.training_metadata = metadata or {"sample_count": len(y)}

    def save(self, filepath: Optional[str] = None):
        """Save trained model and scaler to disk."""
        if not filepath:
            base_dir = Path(__file__).resolve().parent.parent.parent
            model_dir = base_dir / "ml" / "models"
            model_dir.mkdir(parents=True, exist_ok=True)
            filepath = str(model_dir / "random_forest_detector.joblib")
        
        joblib.dump({
            "model": self.model,
            "scaler": self.scaler,
            "model_version": self.model_version,
            "training_metadata": self.training_metadata
        }, filepath)

    def load(self, filepath: Optional[str] = None) -> bool:
        """Load trained model and scaler from disk."""
        if not filepath:
            base_dir = Path(__file__).resolve().parent.parent.parent
            filepath = str(base_dir / "ml" / "models" / "random_forest_detector.joblib")
        
        if Path(filepath).exists():
            try:
                data = joblib.load(filepath)
                self.model = data["model"]
                self.scaler = data["scaler"]
                self.model_version = data.get("model_version", self.model_version)
                self.training_metadata = data.get("training_metadata", {})
                self.is_trained = True
                return True
            except Exception:
                return False
        return False

    def extract_features(
        self,
        amount: float,
        vendor_freq: int = 15,
        vendor_mean: Optional[float] = None,
        vendor_std: Optional[float] = None
    ) -> List[float]:
        amt = float(amount)
        # Check round amount (divisible by 50,000 or 100,000 MWK without cents)
        is_round = 1.0 if (amt >= 50000.0 and amt % 50000.0 == 0.0) else 0.0
        num_digits = float(len(str(int(max(1.0, amt)))))

        # Compute Z-score
        mean = vendor_mean if vendor_mean is not None else 150000.0
        std = vendor_std if vendor_std is not None and vendor_std > 0 else 75000.0
        z_score = float((amt - mean) / std) if std > 0 else 0.0

        return [amt, is_round, num_digits, float(vendor_freq), z_score]

    def predict_invoice(
        self,
        amount: float,
        vendor_name: str = "Unknown Vendor",
        invoice_no: str = "INV-SAMPLE",
        date: str = "2026-05-15",
        taxable_amount: Optional[float] = None,
        vat_amount: Optional[float] = None,
        vendor_freq: int = 20,
        vendor_mean: Optional[float] = None,
        vendor_std: Optional[float] = None
    ) -> Dict[str, Any]:
        feats = self.extract_features(
            amount=amount,
            vendor_freq=vendor_freq,
            vendor_mean=vendor_mean,
            vendor_std=vendor_std
        )
        X = np.array([feats])
        X_scaled = self.scaler.transform(X)
        proba = float(self.model.predict_proba(X_scaled)[0, 1])

        # Risk level tiers
        if proba >= 0.70:
            level = "Critical"
            label = "🚨 HIGH RISK - Likely Fraudulent"
            color = "red"
        elif proba >= 0.40:
            level = "High"
            label = "⚠️ MEDIUM RISK - Suspicious"
            color = "orange"
        elif proba >= 0.20:
            level = "Medium"
            label = "🟡 LOW RISK - Review Recommended"
            color = "yellow"
        else:
            level = "Low"
            label = "✅ LOW RISK - Likely Genuine"
            color = "green"

        # Risk factor explanations
        risk_factors: List[str] = []
        if feats[1] == 1.0:
            risk_factors.append(f"Round Amount: Invoice amount (MWK {amount:,.2f}) is an exact round multiple, typical of fabricated billing.")
        if feats[0] >= 2000000.0:
            risk_factors.append(f"High Amount: Invoice value exceeds the high-scrutiny threshold (MWK 2,000,000).")
        if abs(feats[4]) >= 2.0:
            risk_factors.append(f"Vendor Baseline Outlier: Amount deviates from vendor historical average by {feats[4]:.2f} standard deviations.")
        if feats[3] < 5:
            risk_factors.append(f"Dormant/New Vendor: Taxpayer has minimal historical transaction frequency ({int(feats[3])} records).")

        # VAT statutory check
        tax_exposure = 0.0
        if taxable_amount is not None and vat_amount is not None:
            expected_vat = round(taxable_amount * 0.165, 2)
            vat_diff = abs(vat_amount - expected_vat)
            if vat_diff > 1.0:
                risk_factors.append(f"Malawi 16.5% VAT Variance: Claimed VAT (MWK {vat_amount:,.2f}) deviates from statutory benchmark (MWK {expected_vat:,.2f}) by MWK {vat_diff:,.2f}.")
                tax_exposure = float(vat_diff)

        return {
            "invoice_number": invoice_no,
            "vendor": vendor_name,
            "amount_mwk": amount,
            "fraud_probability": round(proba, 4),
            "fraud_score": round(proba * 100.0, 1),
            "risk_level": level,
            "risk_label": label,
            "risk_color": color,
            "features_extracted": {
                "amount": feats[0],
                "is_round_amount": bool(feats[1]),
                "num_digits": int(feats[2]),
                "vendor_frequency": int(feats[3]),
                "amount_zscore": round(feats[4], 3)
            },
            "key_risk_factors": risk_factors,
            "tax_exposure_mwk": tax_exposure,
            "recommendation": (
                "Subpoena EFD receipt and cross-reference with MRA EIS API gateway before payment approval."
                if proba >= 0.40 else "Approve for standard processing."
            )
        }

random_forest_detector = InvoiceFraudClassifier()
