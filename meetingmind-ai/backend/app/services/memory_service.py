"""Memory orchestration service: coordinates Hindsight storage, sync audit logs, and recall."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Contact, MemoryAuditLog
from .hindsight_service import HindsightService


def ensure_contact_bank_id(db: Session, contact: Contact) -> str:
    settings = get_settings()
    if not contact.hindsight_bank_id:
        contact.hindsight_bank_id = settings.contact_bank_id(contact.id)
        db.commit()
        db.refresh(contact)
    return contact.hindsight_bank_id


def retain_and_log(
    db: Session,
    *,
    bank_id: str,
    content: str,
    memory_category: str = "interaction",
    context: str = "meeting interaction",
    contact: Optional[Contact] = None,
    meeting_id: Optional[int] = None,
    document_id: Optional[str] = None,
    event_timestamp: Optional[datetime] = None,
    tags: Optional[List[str]] = None,
    metadata: Optional[Dict[str, str]] = None,
) -> tuple[MemoryAuditLog, Dict[str, Any]]:
    """Push a memory to Hindsight and truthfully record the sync result in MemoryAuditLog."""
    hs = HindsightService()
    ts = event_timestamp or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    bank_name = f"MeetingMind — {contact.name}" if contact else "MeetingMind — User Preferences"
    result = hs.retain(
        bank_id=bank_id,
        content=content,
        context=context,
        timestamp=ts,
        document_id=document_id,
        metadata=metadata,
        tags=tags,
        bank_name=bank_name,
    )

    log = MemoryAuditLog(
        contact_id=contact.id if contact else None,
        meeting_id=meeting_id,
        bank_id=bank_id,
        document_id=document_id,
        memory_category=memory_category,
        content=content,
        context=context,
        event_timestamp=ts,
        sync_status=result["sync_status"],
        hindsight_error=result.get("error"),
        synced_at=datetime.now(timezone.utc) if result["synced"] else None,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log, result


def sync_pending_logs(db: Session, contact_id: Optional[int] = None) -> Dict[str, Any]:
    """Retry syncing all pending_sync or failed memory audit logs to Hindsight."""
    hs = HindsightService()
    if not hs.is_configured:
        return {
            "ok": False,
            "status": "not_configured",
            "message": "Hindsight is not configured. Add HINDSIGHT_API_KEY or run a local Hindsight server first.",
            "synced": 0,
            "failed": 0,
            "total": 0,
        }

    q = db.query(MemoryAuditLog).filter(MemoryAuditLog.sync_status.in_(["pending_sync", "failed"]))
    if contact_id is not None:
        q = q.filter(MemoryAuditLog.contact_id == contact_id)
    pending = q.order_by(MemoryAuditLog.created_at.asc()).all()

    synced_count = 0
    failed_count = 0
    errors: List[str] = []

    for log in pending:
        contact = db.get(Contact, log.contact_id) if log.contact_id else None
        bank_name = f"MeetingMind — {contact.name}" if contact else "MeetingMind — User Preferences"
        result = hs.retain(
            bank_id=log.bank_id,
            content=log.content,
            context=log.context or log.memory_category,
            timestamp=log.event_timestamp or log.created_at,
            document_id=log.document_id,
            tags=[log.memory_category],
            bank_name=bank_name,
        )
        log.sync_status = result["sync_status"]
        log.hindsight_error = result.get("error")
        if result["synced"]:
            log.synced_at = datetime.now(timezone.utc)
            synced_count += 1
        else:
            failed_count += 1
            if result.get("error"):
                errors.append(result["error"])

    db.commit()
    return {
        "ok": failed_count == 0,
        "status": "connected" if synced_count > 0 or len(pending) == 0 else "failed",
        "message": (
            f"Synced {synced_count} of {len(pending)} queued memory entries to Hindsight."
            if pending
            else "No pending memories to sync."
        ),
        "synced": synced_count,
        "failed": failed_count,
        "total": len(pending),
        "errors": errors[:5],
    }


def serialize_audit_log(log: MemoryAuditLog, contact_map: Optional[Dict[int, Contact]] = None) -> Dict[str, Any]:
    contact = None
    if log.contact_id is not None:
        if contact_map and log.contact_id in contact_map:
            contact = contact_map[log.contact_id]
        else:
            contact = log.contact
    return {
        "id": log.id,
        "contact_id": log.contact_id,
        "contact_name": contact.name if contact else "User Preferences",
        "meeting_id": log.meeting_id,
        "bank_id": log.bank_id,
        "document_id": log.document_id,
        "memory_category": log.memory_category,
        "content": log.content,
        "context": log.context,
        "event_timestamp": log.event_timestamp.isoformat() if log.event_timestamp else None,
        "sync_status": log.sync_status,
        "hindsight_error": log.hindsight_error,
        "synced_at": log.synced_at.isoformat() if log.synced_at else None,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


def get_contact_timeline(db: Session, contact_id: Optional[int] = None, limit: int = 100) -> List[Dict[str, Any]]:
    q = db.query(MemoryAuditLog)
    if contact_id is not None:
        q = q.filter(MemoryAuditLog.contact_id == contact_id)
    logs = q.order_by(desc(MemoryAuditLog.event_timestamp), desc(MemoryAuditLog.created_at)).limit(limit).all()
    contacts = {c.id: c for c in db.query(Contact).all()}
    return [serialize_audit_log(log, contacts) for log in logs]
