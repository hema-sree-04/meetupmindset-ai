"""Smart follow-up email generation grounded in Hindsight memory and structured commitments."""
from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..models import Commitment, Contact, Meeting
from .groq_service import GroqService
from .hindsight_service import HindsightService
from .meeting_service import serialize_commitment, serialize_meeting
from .memory_service import ensure_contact_bank_id
from .preparation_service import get_or_create_preferences


def create_follow_up_email(
    db: Session,
    *,
    contact_id: int,
    meeting_id: Optional[int] = None,
    tone_override: Optional[str] = None,
    extra_context: Optional[str] = None,
) -> Dict[str, Any]:
    contact = db.get(Contact, contact_id)
    if not contact:
        raise ValueError("Contact not found.")

    meeting_row = (
        db.get(Meeting, meeting_id)
        if meeting_id
        else (
            db.query(Meeting)
            .filter(Meeting.contact_id == contact.id)
            .order_by(desc(Meeting.meeting_date), desc(Meeting.created_at))
            .first()
        )
    )
    meeting_dict = serialize_meeting(meeting_row) if meeting_row else None

    commitments_rows = (
        db.query(Commitment)
        .filter(Commitment.contact_id == contact.id)
        .order_by(Commitment.deadline.asc().nulls_last())
        .all()
    )
    commitments = [serialize_commitment(c) for c in commitments_rows]

    pref = get_or_create_preferences(db)
    tone = tone_override or pref.tone or "professional"

    hs = HindsightService()
    bank_id = ensure_contact_bank_id(db, contact)
    recall_res = hs.recall(
        bank_id=bank_id,
        query=f"Recent decisions, unresolved promises, deadlines, and preferences for {contact.name}.",
        max_tokens=1536,
        budget="low",
    )
    memories = recall_res.get("results") or []

    contact_dict = {
        "name": contact.name,
        "company": contact.company,
        "designation": contact.designation,
        "email": contact.email,
    }

    groq = GroqService()
    if groq.is_configured:
        try:
            email_data = groq.generate_follow_up_email(
                contact=contact_dict,
                meeting=meeting_dict,
                commitments=commitments,
                hindsight_memories=memories,
                tone=tone,
                extra_context=extra_context,
            )
            return {
                "subject": email_data.get("subject", f"Follow-up: {contact.name}"),
                "body": email_data.get("body", ""),
                "to_email": contact.email,
                "to_name": contact.name,
                "tone": tone,
                "ai_status": "generated",
                "ai_model": groq.model,
                "hindsight_status": recall_res.get("status"),
                "memories_used_count": len(memories),
                "error": None,
            }
        except Exception as exc:
            error_msg = str(exc)
            ai_status = "failed"
    else:
        error_msg = "GROQ_API_KEY is not configured. Returning a factual draft template built from recorded commitments."
        ai_status = "ai_unavailable"

    # Honest factual draft template when Groq is unavailable
    unresolved = [c for c in commitments if c["computed_status"] != "completed"]
    subject = f"Follow-up on {meeting_dict['title']}" if meeting_dict else f"Checking in — {contact.name}"
    bullets = "\n".join(
        f"- {c['description']} (Owner: {c['owner_name']}, Status: {c['computed_status'].upper()}"
        + (f", Due: {c.get('deadline') or c.get('deadline_text')}" if (c.get("deadline") or c.get("deadline_text")) else "")
        + ")"
        for c in unresolved
    ) or "- No pending commitments currently recorded."
    body = (
        f"Hi {contact.name.split()[0]},\n\n"
        + (
            f"Thank you for taking the time to discuss \"{meeting_dict['title']}\" on {meeting_dict['meeting_date']}.\n\n"
            if meeting_dict
            else "I wanted to follow up on our recent discussions and keep everything aligned.\n\n"
        )
        + f"Here are the current open items and commitments:\n{bullets}\n\n"
        + (f"Additional note: {extra_context}\n\n" if extra_context else "")
        + "Please let me know if anything has changed or if you would like to confirm next steps.\n\nBest regards,"
    )
    return {
        "subject": subject,
        "body": body,
        "to_email": contact.email,
        "to_name": contact.name,
        "tone": tone,
        "ai_status": ai_status,
        "ai_model": None,
        "hindsight_status": recall_res.get("status"),
        "memories_used_count": len(memories),
        "error": error_msg,
    }
