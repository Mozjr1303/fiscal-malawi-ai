from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

class ImportRowErrorOut(BaseModel):
    id: str
    row_number: int
    invoice_number: Optional[str] = None
    error_type: str
    error_message: str
    raw_data: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ImportBatchOut(BaseModel):
    id: str
    original_filename: str
    file_checksum: str
    uploaded_by: Optional[str] = None
    total_rows: int
    accepted_rows: int
    rejected_rows: int
    processing_status: str
    error_summary: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ImportSummaryOut(BaseModel):
    batch: ImportBatchOut
    recent_errors: List[ImportRowErrorOut] = []
    analysis: Optional[Dict[str, Any]] = None
