from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class AuditLogOut(BaseModel):
    id: str
    actor_id: Optional[str] = None
    actor_name: Optional[str] = "System"
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    timestamp: datetime
    request_reference: Optional[str] = None
    metadata_json: Optional[str] = None

    class Config:
        from_attributes = True
