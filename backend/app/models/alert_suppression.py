from datetime import datetime, timezone
import uuid
from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey, Text, Index
from app.db.base import Base


def generate_uuid():
    return str(uuid.uuid4())


def get_utc_now():
    return datetime.now(timezone.utc)


class AlertSuppression(Base):
    """
    Analyst feedback: "don't raise <anomaly_type> for <vendor> again" (optionally until expires_at).
    The detection engine skips matching alerts but counts every skipped hit so nothing silently disappears.
    """
    __tablename__ = "alert_suppressions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True, index=True)  # Ledger owner the suppression applies to
    business_id = Column(String(36), ForeignKey("businesses.id"), nullable=False, index=True)
    anomaly_type = Column(String(100), nullable=False)
    reason = Column(Text, nullable=False)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=True)
    source_alert_id = Column(String(36), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    suppressed_hits = Column(Integer, default=0, nullable=False)
    last_hit_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now, nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_suppression_lookup", "user_id", "business_id", "anomaly_type", "is_active"),
    )

    def is_effective(self, now: datetime) -> bool:
        if not self.is_active:
            return False
        if self.expires_at is None:
            return True
        exp = self.expires_at if self.expires_at.tzinfo else self.expires_at.replace(tzinfo=timezone.utc)
        return exp > now
