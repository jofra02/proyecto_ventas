from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import Base
from datetime import datetime
import json


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    entity_type = Column(String, nullable=False, index=True)  # e.g. "Document", "Sale", "User"
    entity_id = Column(Integer, nullable=False, index=True)
    action = Column(String, nullable=False)  # CREATE, UPDATE, DELETE, VOID, CONFIRM, CANCEL
    actor_id = Column(Integer, nullable=True, index=True)  # User who performed the action
    old_values = Column(Text, nullable=True)  # JSON
    new_values = Column(Text, nullable=True)  # JSON
    trace_id = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


async def log_audit(
    db: AsyncSession,
    entity_type: str,
    entity_id: int,
    action: str,
    actor_id: int | None = None,
    old_values: dict | None = None,
    new_values: dict | None = None,
    trace_id: str | None = None,
):
    """Helper to create an audit log entry."""
    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor_id=actor_id,
        old_values=json.dumps(old_values, default=str) if old_values else None,
        new_values=json.dumps(new_values, default=str) if new_values else None,
        trace_id=trace_id,
    )
    db.add(entry)
    await db.flush()
    return entry
