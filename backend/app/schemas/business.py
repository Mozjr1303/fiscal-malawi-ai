from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class BusinessBase(BaseModel):
    business_reference: str
    display_name: str
    business_category: str
    registration_reference: Optional[str] = None

class BusinessCreate(BusinessBase):
    pass

class BusinessOut(BusinessBase):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True
