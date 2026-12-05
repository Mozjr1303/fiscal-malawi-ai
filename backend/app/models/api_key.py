from datetime import datetime, timezone
import uuid
import secrets
import hashlib
from typing import Tuple, List
import json
from sqlalchemy import Column, String, Boolean, DateTime, Integer, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.base import Base

def generate_uuid():
    return str(uuid.uuid4())

def get_utc_now():
    return datetime.now(timezone.utc)

def generate_api_key_credentials(prefix: str = "fg_live_") -> Tuple[str, str, str]:
    """
    Generates a secure API key pair:
    Returns (raw_secret_key, display_prefix, sha256_hash)
    """
    token = secrets.token_urlsafe(32)
    raw_key = f"{prefix}{token}"
    display_prefix = f"{raw_key[:12]}...{raw_key[-4:]}"
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    return raw_key, display_prefix, key_hash

def hash_api_key(raw_key: str) -> str:
    """Computes SHA-256 hash of a raw API key for database lookup."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

class ApiKey(Base):
    __tablename__ = "api_keys"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False) # e.g. "ERP Invoicing Integration", "Mobile POS"
    key_prefix = Column(String(30), nullable=False) # Masked preview e.g. "fg_live_9a7x...3k91"
    key_hash = Column(String(64), unique=True, index=True, nullable=False) # SHA-256 hash
    scopes = Column(Text, default="[\"all\"]", nullable=False) # JSON array of permissions
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    requests_count = Column(Integer, default=0, nullable=False)

    # Relationships
    user = relationship("User", back_populates="api_keys")

    @property
    def scopes_list(self) -> List[str]:
        try:
            return json.loads(self.scopes)
        except Exception:
            return ["all"]
