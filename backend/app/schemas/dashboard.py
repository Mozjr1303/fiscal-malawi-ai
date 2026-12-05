from typing import List, Dict, Any, Optional
from pydantic import BaseModel

class DashboardSummary(BaseModel):
    total_transactions: int
    total_import_batches: int
    total_anomalies_detected: int
    high_risk_awaiting_review: int
    open_investigations: int
    resolved_investigations: int
    rejected_records_count: int
    anomaly_rate_percentage: float
    total_transaction_amount_mwk: float = 0.0
    user_full_name: Optional[str] = None
    user_email: Optional[str] = None
    user_role: Optional[str] = None
    active_scope: str = "personal"

class TrendPoint(BaseModel):
    date: str
    transaction_count: int
    total_amount: float
    anomaly_count: int

class CategoryBreakdown(BaseModel):
    category: str
    count: int
    percentage: float

class AnomalyTypeCount(BaseModel):
    anomaly_type: str
    count: int
    average_risk_score: float

class DashboardTrends(BaseModel):
    trends: List[TrendPoint]
    risk_level_distribution: List[CategoryBreakdown]
    investigation_status_distribution: List[CategoryBreakdown]

class DashboardAnomalyBreakdown(BaseModel):
    by_type: List[AnomalyTypeCount]
    by_detection_method: List[CategoryBreakdown]
