from typing import List, Optional, Dict, Any
from pydantic import BaseModel

class OllamaStatusResponse(BaseModel):
    status: str
    base_url: str
    default_model: str
    active_model: Optional[str] = None
    models: List[str] = []
    is_ready: bool
    message: str

class TransactionAnalysisRequest(BaseModel):
    transaction_id: Optional[str] = None
    model: Optional[str] = None
    custom_notes: Optional[str] = None

class TransactionAnalysisResponse(BaseModel):
    model_config = {"protected_namespaces": ()}
    transaction_id: Optional[str] = None
    risk_score: float
    risk_level: str # "LOW", "MEDIUM", "HIGH", "CRITICAL"
    is_anomaly: bool
    primary_concern: str
    evasion_indicators: List[str]
    tax_exposure_mwk: float
    statutory_reference: str
    recommended_action: str
    model_used: str
    inference_time_ms: float
    llm_raw_analysis: Optional[str] = None

class CopilotChatRequest(BaseModel):
    message: str
    context_transaction_id: Optional[str] = None
    model: Optional[str] = None
    conversation_history: Optional[List[Dict[str, str]]] = None

class CopilotChatResponse(BaseModel):
    model_config = {"protected_namespaces": ()}
    reply: str
    model_used: str
    suggested_followups: List[str] = []

class CaseNarrativeRequest(BaseModel):
    investigation_id: str
    model: Optional[str] = None

class CaseNarrativeResponse(BaseModel):
    model_config = {"protected_namespaces": ()}
    investigation_id: str
    executive_summary: str
    statutory_findings: str
    recommended_disposition: str
    dossier_text: str
    model_used: str

class PullModelRequest(BaseModel):
    model_config = {"protected_namespaces": ()}
    model_name: str

class PullModelResponse(BaseModel):
    status: str
    message: str
