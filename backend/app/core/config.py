import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    PROJECT_NAME: str = "FISCAL MALAWI"
    PROJECT_SUBTITLE: str = "AI-Powered Hybrid Banking Transaction Fraud Detection Platform"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "malawi-fiscalguard-prototype-super-secret-key-change-in-production-2026")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 # 24 hours
    
    # Database
    # Default to local sqlite database for seamless out-of-the-box local running, or postgresql if configured
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        f"sqlite:///{BASE_DIR.as_posix()}/fiscalguard.db"
    )
    
    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ]
    
    # Fiscal & Tax Configuration (Malawi Tax Framework)
    # Standard VAT rate is 16.5% according to Malawi Taxation Act / MRA
    STANDARD_VAT_RATE: float = 0.165
    VAT_TOLERANCE_ABSOLUTE: float = 1.00 # MWK tolerance for rounding difference
    VAT_TOLERANCE_RELATIVE: float = 0.015 # 1.5% margin for tiered/mixed basket items
    
    # Model & ML settings
    MODEL_ARTIFACTS_DIR: str = str(BASE_DIR / "ml" / "models")
    ISOLATION_FOREST_CONTAMINATION: float = 0.05
    CURRENT_MODEL_VERSION: str = "iforest-v1.0-synthetic"

    # Ollama Local Machine Learning & LLM Configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_DEFAULT_MODEL: str = os.getenv("OLLAMA_DEFAULT_MODEL", "llama3.2:1b")
    OLLAMA_TIMEOUT_SECONDS: int = 45
    
    # MRA EIS (Electronic Invoicing System) API Configuration
    MRA_EIS_BASE_URL: str = os.getenv("MRA_EIS_BASE_URL", "https://eis-api.mra.mw")
    MRA_EIS_SWAGGER_URL: str = "https://eis-api.mra.mw/swagger/v1/swagger.json"
    MRA_EIS_SIMULATION_MODE: bool = True # Local prototype simulation when official MRA private keys are pending
    MRA_EIS_TERMINAL_ID: str = os.getenv("MRA_EIS_TERMINAL_ID", "FG-MW-TERM-001")
    MRA_EIS_TAX_OFFICE_CODE: str = "LLW-01"

    # Upload limits
    MAX_UPLOAD_SIZE_MB: int = 50
    MAX_ROWS_PER_IMPORT: int = 50000

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
