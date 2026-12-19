"""Meeting processing service: extracts intelligence with Groq, persists structured records
in SQLite, and retains long-term memories in Hindsight.
"""
from __future__ import annotations

import json
from datetime import date, datetime, time, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from ..models import Commitment, Contact, Meeting
from .groq_service import GroqService
from .memory_service import ensure_contact_bank_id, retain_and_log


def _safe_loads(raw: Optional[str]) -> list:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def _parse_iso_date(value: Any) -> Optional[date]:
    if not value or not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def compute_commitment_status(commitment: Commitment) -> str:
    """Automatically detect overdue commitments based on date."""
    if commitment.status == "completed":
        return "completed"
    if commitment.deadline and commitment.deadline < date.today():
        return "overdue"
    return "pending"


def serialize_commitment(commitment: Commitment) -> Dict[str, Any]:
    computed = compute_commitment_status(commitment)
    return {
        "id": commitment.id,
        "contact_id": commitment.contact_id,
        "contact_name": commitment.contact.name if commitment.contact else "Unknown",
        "contact_company": commitment.contact.company if commitment.contact else None,
        "meeting_id": commitment.meeting_id,
        "meeting_title": commitment.meeting.title if commitment.meeting else None,
        "description": commitment.description,
        "owner_type": commitment.owner_type,
        "owner_name": commitment.owner_name,
        "deadline": commitment.deadline.isoformat() if commitment.deadline else None,
        "deadline_text": commitment.deadline_text,
        "status": commitment.status,
        "computed_status": computed,
        "completed_at": commitment.completed_at.isoformat() if commitment.completed_at else None,
        "is_demo": commitment.is_demo,
        "created_at": commitment.created_at.isoformat() if commitment.created_at else None,
    }


def serialize_meeting(meeting: Meeting) -> Dict[str, Any]:
    return {
        "id": meeting.id,
        "contact_id": meeting.contact_id,
        "contact_name": meeting.contact.name if meeting.contact else "Unknown",
        "contact_company": meeting.contact.company if meeting.contact else None,
        "title": meeting.title,
        "meeting_date": meeting.meeting_date.isoformat(),
        "raw_notes": meeting.raw_notes,
        "source_filename": meeting.source_filename,
        "summary": meeting.summary,
        "topics": _safe_loads(meeting.topics_json),
        "decisions": _safe_loads(meeting.decisions_json),
        "user_promises": _safe_loads(meeting.user_promises_json),
        "contact_promises": _safe_loads(meeting.contact_promises_json),
        "deadlines": _safe_loads(meeting.deadlines_json),
        "action_items": _safe_loads(meeting.action_items_json),
        "follow_ups": _safe_loads(meeting.follow_ups_json),
        "concerns": _safe_loads(meeting.concerns_json),
        "contact_preferences": _safe_loads(meeting.contact_preferences_json),
        "ai_status": meeting.ai_status,
        "ai_model": meeting.ai_model,
        "ai_error": meeting.ai_error,
        "hindsight_sync_status": meeting.hindsight_sync_status,
        "hindsight_document_id": meeting.hindsight_document_id,
        "hindsight_error": meeting.hindsight_error,
        "hindsight_synced_at": (
            meeting.hindsight_synced_at.isoformat() if meeting.hindsight_synced_at else None
        ),
        "is_demo": meeting.is_demo,
        "created_at": meeting.created_at.isoformat() if meeting.created_at else None,
        "updated_at": meeting.updated_at.isoformat() if meeting.updated_at else None,
    }


def build_meeting_memory_document(contact: Contact, meeting: Meeting) -> str:
    """Format a structured, rich memory document for Hindsight retention."""
    topics = _safe_loads(meeting.topics_json)
    decisions = _safe_loads(meeting.decisions_json)
    user_promises = _safe_loads(meeting.user_promises_json)
    contact_promises = _safe_loads(meeting.contact_promises_json)
    deadlines = _safe_loads(meeting.deadlines_json)
    action_items = _safe_loads(meeting.action_items_json)
    follow_ups = _safe_loads(meeting.follow_ups_json)
    concerns = _safe_loads(meeting.concerns_json)
    prefs = _safe_loads(meeting.contact_preferences_json)

    lines = [
        f"Meeting with {contact.name}"
        + (f" ({contact.designation}, {contact.company})" if contact.company else ""),
        f"Title: {meeting.title}",
        f"Date: {meeting.meeting_date.isoformat()}",
    ]
    if meeting.summary:
        lines.append(f"Summary: {meeting.summary}")
    if topics:
        lines.append("Topics discussed: " + "; ".join(str(t) for t in topics))
    if decisions:
        lines.append("Decisions made: " + "; ".join(str(d) for d in decisions))
    if user_promises:
        formatted = []
        for p in user_promises:
            if isinstance(p, dict):
                due = p.get("deadline_iso") or p.get("deadline_text")
                formatted.append(p.get("description", "") + (f" (Due: {due})" if due else ""))
            else:
                formatted.append(str(p))
        lines.append("Promises made by user (Me): " + "; ".join(formatted))
    if contact_promises:
        formatted = []
        for p in contact_promises:
            if isinstance(p, dict):
                due = p.get("deadline_iso") or p.get("deadline_text")
                formatted.append(p.get("description", "") + (f" (Due: {due})" if due else ""))
            else:
                formatted.append(str(p))
        lines.append(f"Promises made by {contact.name}: " + "; ".join(formatted))
    if deadlines:
        lines.append("Deadlines: " + "; ".join(str(d) for d in deadlines))
    if action_items:
        lines.append("Action items: " + "; ".join(str(a) for a in action_items))
    if follow_ups:
        lines.append("Follow-up requirements: " + "; ".join(str(f) for f in follow_ups))
    if concerns:
        lines.append("Concerns raised: " + "; ".join(str(c) for c in concerns))
    if prefs:
        lines.append(f"{contact.name}'s preferences & requirements: " + "; ".join(str(p) for p in prefs))

    lines.append(f"Raw meeting notes:\n{meeting.raw_notes.strip()}")
    return "\n".join(lines)


def process_and_retain_meeting(db: Session, meeting: Meeting, force_ai: bool = True) -> Dict[str, Any]:
    """Run Groq extraction on meeting notes, sync commitments to SQLite, and retain in Hindsight."""
    contact = db.get(Contact, meeting.contact_id)
    if not contact:
        raise ValueError("Associated contact not found.")

    groq = GroqService()
    extraction_result: Dict[str, Any] = {}

    if force_ai and groq.is_configured:
        try:
            extraction = groq.extract_meeting_intelligence(
                contact_name=contact.name,
                contact_company=contact.company,
                meeting_title=meeting.title,
                meeting_date=meeting.meeting_date.isoformat(),
                raw_notes=meeting.raw_notes,
            )
            meeting.summary = extraction.get("summary") or meeting.summary
            meeting.topics_json = json.dumps(extraction.get("topics") or [])
            meeting.decisions_json = json.dumps(extraction.get("decisions") or [])
            meeting.user_promises_json = json.dumps(extraction.get("user_promises") or [])
            meeting.contact_promises_json = json.dumps(extraction.get("contact_promises") or [])
            meeting.deadlines_json = json.dumps(extraction.get("deadlines") or [])
            meeting.action_items_json = json.dumps(extraction.get("action_items") or [])
            meeting.follow_ups_json = json.dumps(extraction.get("follow_ups") or [])
            meeting.concerns_json = json.dumps(extraction.get("concerns") or [])
            meeting.contact_preferences_json = json.dumps(extraction.get("contact_preferences") or [])
            meeting.ai_status = "generated"
            meeting.ai_model = groq.model
            meeting.ai_error = None

            # Replace commitments previously auto-extracted for this meeting (preserve completed)
            existing_commitments = (
                db.query(Commitment)
                .filter(Commitment.meeting_id == meeting.id)
                .all()
            )
            existing_descs = {c.description.strip().lower() for c in existing_commitments}

            def _add_promises(items: List[Any], owner_type: str, owner_name: str) -> None:
                for p in items:
                    if isinstance(p, dict):
                        desc = (p.get("description") or "").strip()
                        due_text = p.get("deadline_text")
                        due_date = _parse_iso_date(p.get("deadline_iso"))
                    else:
                        desc = str(p).strip()
                        due_text = None
                        due_date = None
                    if not desc or desc.lower() in existing_descs:
                        continue
                    status = "overdue" if (due_date and due_date < date.today()) else "pending"
                    db.add(
                        Commitment(
                            contact_id=contact.id,
                            meeting_id=meeting.id,
                            description=desc,
                            owner_type=owner_type,
                            owner_name=owner_name,
                            deadline=due_date,
                            deadline_text=due_text,
                            status=status,
                        )
                    )
                    existing_descs.add(desc.lower())

            _add_promises(extraction.get("user_promises") or [], "user", "You")
            _add_promises(extraction.get("contact_promises") or [], "contact", contact.name)
            extraction_result = extraction
        except Exception as exc:
            meeting.ai_status = "failed"
            meeting.ai_error = str(exc)
    elif force_ai and not groq.is_configured:
        meeting.ai_status = "ai_unavailable"
        meeting.ai_error = (
            "GROQ_API_KEY is not configured. Raw meeting notes were saved; configure Groq in "
            "backend/.env or Settings to generate AI summaries and auto-extract commitments."
        )

    db.commit()
    db.refresh(meeting)

    # Always attempt genuine Hindsight retention
    bank_id = ensure_contact_bank_id(db, contact)
    doc_id = f"meeting-{meeting.id}"
    event_ts = datetime.combine(meeting.meeting_date, time(10, 0), tzinfo=timezone.utc)
    memory_content = build_meeting_memory_document(contact, meeting)

    _log, hs_result = retain_and_log(
        db,
        bank_id=bank_id,
        content=memory_content,
        memory_category="interaction",
        context=f"Meeting: {meeting.title} ({meeting.meeting_date.isoformat()})",
        contact=contact,
        meeting_id=meeting.id,
        document_id=doc_id,
        event_timestamp=event_ts,
        tags=["meeting", f"contact:{contact.id}", f"meeting:{meeting.id}"],
        metadata={
            "contact_id": str(contact.id),
            "contact_name": contact.name,
            "meeting_id": str(meeting.id),
            "meeting_title": meeting.title,
            "meeting_date": meeting.meeting_date.isoformat(),
        },
    )

    meeting.hindsight_sync_status = hs_result["sync_status"]
    meeting.hindsight_document_id = doc_id
    meeting.hindsight_error = hs_result.get("error")
    if hs_result["synced"]:
        meeting.hindsight_synced_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(meeting)

    return {
        "meeting": serialize_meeting(meeting),
        "ai_status": meeting.ai_status,
        "hindsight": hs_result,
        "extraction": extraction_result,
    }
