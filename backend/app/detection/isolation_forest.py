from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import joblib
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from app.core.config import settings

@dataclass
class MLAnomalyResult:
    is_anomaly: bool
    raw_score: float # Isolation forest decision function value (<0 is anomalous)
    ml_risk_score: float # Mapped 0 to 100
    features_used: Dict[str, float]
    model_version: str
    explanation: str

class IsolationForestDetector:
    """
    Unsupervised fiscal anomaly detection using Isolation Forest.
    Features are strictly numerical and scaled; identifiers, names,
    and ground-truth labels are excluded to avoid target leakage.
    """

    FEATURE_NAMES = [
        "log_total_amount",
        "vat_to_taxable_ratio",
        "payment_discrepancy_ratio",
        "has_payment_ref",
        "is_round_magnitude",
        "amount_deviation_ratio"
    ]

    def __init__(
        self,
        contamination: float = settings.ISOLATION_FOREST_CONTAMINATION,
        model_version: str = settings.CURRENT_MODEL_VERSION,
        random_state: int = 42
    ):
        self.contamination = contamination
        self.model_version = model_version
        self.random_state = random_state
        self.model: Optional[IsolationForest] = None
        self.scaler: Optional[StandardScaler] = None
        self.is_fitted: bool = False
        self.load()

    def extract_features(self, transactions: List[Dict[str, Any]]) -> np.ndarray:
        """Extract purely mathematical/fiscal features from transactions."""
        rows = []
        for t in transactions:
            total = float(t.get("total_amount", 0.0))
            taxable = float(t.get("taxable_amount", 0.0))
            vat = float(t.get("vat_amount", 0.0))
            payment_amt = t.get("payment_amount")
            payment_ref = t.get("payment_reference")
            taxpayer_median = float(t.get("taxpayer_median", 0.0))

            log_total = np.log1p(max(0.0, total))
            # Arithmetic subtotal-vs-total discrepancy ratio (0.0 for balanced invoices regardless of tax structure)
            vat_ratio = abs(total - (taxable + vat)) / max(1.0, total) if total > 0 else 0.0
            
            # Payment difference ratio
            if payment_amt is not None and payment_amt != "":
                pay_val = float(payment_amt)
                pay_ratio = abs(total - pay_val) / max(1.0, total)
            else:
                pay_ratio = 0.0

            has_payment = 1.0 if (payment_ref and str(payment_ref).strip() != "") else 0.0
            is_round = 1.0 if (total > 0 and total % 10000 == 0) else 0.0

            # Taxpayer deviation ratio
            if taxpayer_median > 0:
                amount_dev = abs(total - taxpayer_median) / taxpayer_median
            else:
                amount_dev = 0.0

            rows.append([
                log_total,
                vat_ratio,
                pay_ratio,
                has_payment,
                is_round,
                min(amount_dev, 20.0) # Clip extreme deviations to avoid skewing standard scaler
            ])

        return np.array(rows, dtype=np.float64)

    def fit(self, transactions: List[Dict[str, Any]]):
        """Fit scaler and Isolation Forest model."""
        X = self.extract_features(transactions)
        if len(X) < 10:
            raise ValueError("Insufficient data points to fit Isolation Forest detector (minimum 10 required).")

        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)

        self.model = IsolationForest(
            contamination=self.contamination,
            random_state=self.random_state,
            n_estimators=100,
            n_jobs=1
        )
        self.model.fit(X_scaled)
        self.is_fitted = True

    def predict(self, transactions: List[Dict[str, Any]]) -> List[MLAnomalyResult]:
        """Generate anomaly classifications and continuous risk scores."""
        if not self.is_fitted or self.model is None or self.scaler is None:
            # Fallback initialization on provided data if not pre-fitted
            self.fit(transactions)

        X = self.extract_features(transactions)
        X_scaled = self.scaler.transform(X)

        raw_scores = self.model.decision_function(X_scaled) # Positive = normal, Negative = outlier
        preds = self.model.predict(X_scaled) # 1 = normal, -1 = anomaly

        results = []
        for i, score in enumerate(raw_scores):
            is_outlier = bool(preds[i] == -1)
            # Map continuous decision function (-0.5 to 0.5) to a normalized risk score (0 to 100)
            # score < 0 indicates anomalous region
            normalized_score = float(np.clip(50.0 - (score * 100.0), 5.0, 99.0))
            
            features_dict = {
                self.FEATURE_NAMES[j]: float(X[i][j])
                for j in range(len(self.FEATURE_NAMES))
            }

            # Generate descriptive explanation based on primary contributing features
            top_factors = []
            if features_dict["vat_to_taxable_ratio"] > 0.01:
                top_factors.append(f"invoice arithmetic discrepancy ({features_dict['vat_to_taxable_ratio']*100:.1f}%)")
            if features_dict["payment_discrepancy_ratio"] > 0.1:
                top_factors.append(f"settlement variance ({features_dict['payment_discrepancy_ratio']*100:.1f}%)")
            if features_dict["amount_deviation_ratio"] > 3.0:
                top_factors.append(f"significant magnitude deviation ({features_dict['amount_deviation_ratio']:.1f}x taxpayer norm)")
            if features_dict["has_payment_ref"] == 0.0 and features_dict["log_total_amount"] > 11.5:
                top_factors.append("missing payment trace for high-value record")

            factor_desc = ", ".join(top_factors) if top_factors else "multivariate outlier profile in Isolation Forest space"
            explanation = (
                f"Isolation Forest identified transaction as a statistical outlier (score: {score:.4f}). "
                f"Key contributing factors: {factor_desc}."
            )

            results.append(MLAnomalyResult(
                is_anomaly=is_outlier,
                raw_score=float(score),
                ml_risk_score=round(normalized_score, 1),
                features_used=features_dict,
                model_version=self.model_version,
                explanation=explanation
            ))

        return results

    def save(self, filepath: Optional[str] = None):
        """Save fitted model and scaler to disk."""
        if not filepath:
            dir_path = Path(settings.MODEL_ARTIFACTS_DIR)
            dir_path.mkdir(parents=True, exist_ok=True)
            filepath = str(dir_path / f"{self.model_version}.joblib")
        
        joblib.dump({
            "model": self.model,
            "scaler": self.scaler,
            "contamination": self.contamination,
            "model_version": self.model_version
        }, filepath)

    def load(self, filepath: Optional[str] = None) -> bool:
        """Load fitted model and scaler from disk."""
        if not filepath:
            filepath = str(Path(settings.MODEL_ARTIFACTS_DIR) / f"{self.model_version}.joblib")
        
        if Path(filepath).exists():
            data = joblib.load(filepath)
            self.model = data["model"]
            self.scaler = data["scaler"]
            self.contamination = data.get("contamination", self.contamination)
            self.model_version = data.get("model_version", self.model_version)
            self.is_fitted = True
            return True
        return False

ml_detector = IsolationForestDetector()

# Per-user Isolation Forest models trained on each company's own ledger ("what is normal for us").
_user_detectors: Dict[str, IsolationForestDetector] = {}


def _user_model_path(user_id: str) -> Path:
    safe = "".join(ch for ch in str(user_id) if ch.isalnum() or ch == "-")
    return Path(settings.MODEL_ARTIFACTS_DIR) / f"isolation_forest_user_{safe}.joblib"


def get_detector_for_user(user_id: Optional[str]) -> IsolationForestDetector:
    """Return the user's personal model if one has been trained, otherwise the global baseline model."""
    if not user_id:
        return ml_detector
    if user_id in _user_detectors:
        return _user_detectors[user_id]
    path = _user_model_path(user_id)
    if path.exists():
        det = IsolationForestDetector.__new__(IsolationForestDetector)
        det.contamination = ml_detector.contamination
        det.model_version = f"{settings.CURRENT_MODEL_VERSION}-user"
        det.random_state = 42
        det.model = None
        det.scaler = None
        det.is_fitted = False
        if det.load(str(path)):
            _user_detectors[user_id] = det
            return det
    return ml_detector


def train_detector_for_user(user_id: str, transactions: List[Dict[str, Any]]) -> IsolationForestDetector:
    """Fit and persist a personal Isolation Forest for one ledger owner."""
    det = IsolationForestDetector.__new__(IsolationForestDetector)
    det.contamination = ml_detector.contamination
    det.model_version = f"{settings.CURRENT_MODEL_VERSION}-user-{len(transactions)}"
    det.random_state = 42
    det.model = None
    det.scaler = None
    det.is_fitted = False
    det.fit(transactions)
    path = _user_model_path(user_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    det.save(str(path))
    _user_detectors[user_id] = det
    return det
