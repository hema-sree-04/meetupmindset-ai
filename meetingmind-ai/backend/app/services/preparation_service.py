"""AI Meeting Preparation service: combines Hindsight long-term memory, SQLite structured
commitments, user preferences learned in Hindsight, and Groq reasoning.

Also supports an honest side-by-side comparison: "No Memory vs. Hindsight Memory".
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Commitment, Contact, Meeting, PreparationBrief, UserPreference
from .groq_service import GroqService
from .hindsight_service import HindsightService
from .meeting_service import serialize_commitment, serialize_meeting
from .memory_service import ensure_contact_bank_id


def get_or_create_preferences(db: Session) -> UserPreference:
    pref = db.query(UserPreference).first()
    if not pref:
        pref = UserPreference()
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def serialize_preferences(pref: UserPreference) -> Dict[str, Any]:
    try:
        learned_notes = json.loads(pref.learned_notes_json or "[]")
    except json.JSONDecodeError:
        learned_notes = []
    return {
        "id": pref.id,
        "summary_length": pref.summary_length,
        "tone": pref.tone,
        "format_style": pref.format_style,
        "focus_area": pref.focus_area,
        "agenda_structure": pref.agenda_structure,
        "custom_instructions": pref.custom_instructions,
        "learned_notes": learned_notes,
        "hindsight_sync_status": pref.hindsight_sync_status,
        "hindsight_error": pref.hindsight_error,
        "updated_at": pref.updated_at.isoformat() if pref.updated_at else None,
    }


def _build_grounded_fallback_brief(
    contact: Contact,
    meetings: List[Dict[str, Any]],
    commitments: List[Dict[str, Any]],
    hindsight_memories: List[Dict[str, Any]],
    has_memory: bool,
) -> Dict[str, Any]:
    """Fact-only structured assembly when Groq API key is not yet configured.

    Contains ONLY confirmed facts from Hindsight / SQLite (no invented AI prose),
    and labels AI suggestion fields clearly as requiring Groq.
    """
    if not has_memory:
        return {
            "contact_overview": f"Upcoming meeting with {contact.name} ({contact.company or 'No company listed'}). No historical memory is available to this baseline agent.",
            "last_discussion": "Unknown — no memory system connected.",
            "previous_meeting_summaries": [],
            "promises_made": {"by_user": [], "by_contact": []},
            "missed_follow_ups": [],
            "pending_commitments": [],
            "important_concerns": [],
            "suggested_discussion_points": ["Configure GROQ_API_KEY and Hindsight to generate context-aware talking points."],
            "questions_to_ask": ["What did we discuss in our previous meeting? (Baseline agent does not remember.)"],
            "recommended_agenda": ["1. Re-introduce project context", "2. Ask contact to restate requirements & budget"],
            "suggested_next_actions": ["Enable Hindsight memory so commitments and context persist across meetings."],
        }

    pending = [c for c in commitments if c["computed_status"] in {"pending", "overdue"}]
    overdue = [c for c in commitments if c["computed_status"] == "overdue"]
    by_user = [
        {"text": c["description"], "deadline": c.get("deadline") or c.get("deadline_text"), "status": c["computed_status"]}
        for c in commitments
        if c["owner_type"] == "user"
    ]
    by_contact = [
        {"text": c["description"], "deadline": c.get("deadline") or c.get("deadline_text"), "status": c["computed_status"]}
        for c in commitments
        if c["owner_type"] == "contact"
    ]
    concerns: List[str] = []
    for m in meetings:
        concerns.extend(m.get("concerns") or [])

    last_meeting = meetings[0] if meetings else None
    return {
        "contact_overview": (
            f"{contact.name} — {contact.designation or 'Contact'}"
            + (f" at {contact.company}" if contact.company else "")
            + f". {len(meetings)} meeting(s) recorded, {len(pending)} pending/overdue commitment(s), "
            + f"{len(hindsight_memories)} memory item(s) retrieved from Hindsight."
        ),
        "last_discussion": (
            f"{last_meeting['meeting_date']} ({last_meeting['title']}): {last_meeting.get('summary') or last_meeting['raw_notes'][:320]}"
            if last_meeting
            else "No previous meeting recorded."
        ),
        "previous_meeting_summaries": [
            f"{m['meeting_date']} — {m['title']}: {m.get('summary') or m['raw_notes'][:220]}"
            for m in meetings
        ],
        "promises_made": {"by_user": by_user, "by_contact": by_contact},
        "missed_follow_ups": [
            f"OVERDUE: {c['description']} (Owner: {c['owner_name']}, Due: {c.get('deadline') or c.get('deadline_text') or 'unspecified'})"
            for c in overdue
        ]
        + [
            f"PENDING: {c['description']} (Owner: {c['owner_name']}, Due: {c.get('deadline') or c.get('deadline_text') or 'unspecified'})"
            for c in pending
            if c["computed_status"] == "pending"
        ],
        "pending_commitments": [
            {
                "text": c["description"],
                "owner": c["owner_name"],
                "deadline": c.get("deadline") or c.get("deadline_text"),
                "status": c["computed_status"],
            }
            for c in pending
        ],
        "important_concerns": list(dict.fromkeys(concerns)),
        "suggested_discussion_points": [
            "Add GROQ_API_KEY in backend/.env or Settings to generate personalized AI discussion points."
        ],
        "questions_to_ask": [
            "Add GROQ_API_KEY to generate tailored questions grounded in Hindsight memories."
        ],
        "recommended_agenda": [
            line.strip()
            for line in [
                "1. Follow up on pending commitments",
                "2. Review latest requirements from previous meeting",
                "3. Confirm next steps and delivery dates",
            ]
        ],
        "suggested_next_actions": [
            "Configure GROQ_API_KEY for full AI synthesis of next actions."
        ],
    }


def generate_brief(
    db: Session,
    *,
    contact_id: int,
    upcoming_title: Optional[str] = None,
    upcoming_notes: Optional[str] = None,
    compare_without_memory: bool = True,
) -> Dict[str, Any]:
    contact = db.get(Contact, contact_id)
    if not contact:
        raise ValueError("Contact not found.")

    settings = get_settings()
    hs = HindsightService()
    groq = GroqService()

    bank_id = ensure_contact_bank_id(db, contact)

    # 1. Retrieve contact-specific memories from Hindsight
    recall_query = (
        f"Previous meetings with {contact.name}, requirements, budgets, promises made by both parties, "
        f"pending commitments, deadlines, missed follow-ups, concerns, and preferences."
    )
    if upcoming_title:
        recall_query += f" Upcoming meeting topic: {upcoming_title}."

    recall_res = hs.recall(bank_id=bank_id, query=recall_query, max_tokens=3072, budget="mid")
    reflect_res = (
        hs.reflect(
            bank_id=bank_id,
            query=(
                f"What are the most important historical facts, unresolved commitments, missed follow-ups, "
                f"and evolving requirements for {contact.name} before our next meeting?"
            ),
            budget="low",
        )
        if recall_res.get("available")
        else {"available": False, "text": None, "error": recall_res.get("error")}
    )

    # 2. Retrieve learned user preferences from Hindsight preference bank
    pref_model = get_or_create_preferences(db)
    prefs = serialize_preferences(pref_model)
    pref_recall = hs.recall(
        bank_id=settings.preferences_bank_id,
        query="How does the user prefer meeting preparation briefs to be formatted, toned, and structured?",
        max_tokens=1024,
        budget="low",
    )
    if pref_recall.get("available") and pref_recall.get("results"):
        hs_pref_notes = [r["text"] for r in pref_recall["results"][:5] if r.get("text")]
        prefs["learned_notes"] = list(dict.fromkeys([*prefs.get("learned_notes", []), *hs_pref_notes]))

    # 3. Retrieve structured meetings & commitments from SQLite
    meeting_rows = (
        db.query(Meeting)
        .filter(Meeting.contact_id == contact.id)
        .order_by(desc(Meeting.meeting_date), desc(Meeting.created_at))
        .all()
    )
    commitment_rows = (
        db.query(Commitment)
        .filter(Commitment.contact_id == contact.id)
        .order_by(Commitment.deadline.asc().nulls_last(), desc(Commitment.created_at))
        .all()
    )
    meetings = [serialize_meeting(m) for m in meeting_rows]
    commitments = [serialize_commitment(c) for c in commitment_rows]

    hindsight_memories = recall_res.get("results") or []
    hindsight_reflection = reflect_res.get("text")
    memory_source = "hindsight" if recall_res.get("available") else "unavailable"

    contact_dict = {
        "id": contact.id,
        "name": contact.name,
        "company": contact.company,
        "designation": contact.designation,
        "email": contact.email,
    }

    # 4. Generate preparation brief via Groq (or honest fact-only structured assembly if Groq not configured)
    ai_status = "generated"
    ai_model = groq.model if groq.is_configured else None
    ai_error: Optional[str] = None
    no_memory_brief: Optional[Dict[str, Any]] = None

    if groq.is_configured:
        try:
            brief = groq.generate_preparation_brief(
                contact=contact_dict,
                hindsight_memories=hindsight_memories,
                hindsight_reflection=hindsight_reflection,
                commitments=commitments,
                meetings=meetings,
                preferences=prefs,
                upcoming_title=upcoming_title,
                upcoming_notes=upcoming_notes,
                has_memory=True,
            )
            if compare_without_memory:
                no_memory_brief = groq.generate_preparation_brief(
                    contact=contact_dict,
                    hindsight_memories=[],
                    hindsight_reflection=None,
                    commitments=[],
                    meetings=[],
                    preferences=prefs,
                    upcoming_title=upcoming_title,
                    upcoming_notes=upcoming_notes,
                    has_memory=False,
                )
        except Exception as exc:
            ai_status = "failed"
            ai_error = str(exc)
            brief = _build_grounded_fallback_brief(
                contact, meetings, commitments, hindsight_memories, has_memory=True
            )
            if compare_without_memory:
                no_memory_brief = _build_grounded_fallback_brief(
                    contact, [], [], [], has_memory=False
                )
    else:
        ai_status = "ai_unavailable"
        ai_error = "GROQ_API_KEY is not configured. Showing confirmed structured facts only."
        brief = _build_grounded_fallback_brief(
            contact, meetings, commitments, hindsight_memories, has_memory=True
        )
        if compare_without_memory:
            no_memory_brief = _build_grounded_fallback_brief(
                contact, [], [], [], has_memory=False
            )

    # 5. Persist generated brief for history and PDF export
    record = PreparationBrief(
        contact_id=contact.id,
        upcoming_title=upcoming_title or f"Upcoming meeting with {contact.name}",
        brief_json=json.dumps(brief),
        memory_source=memory_source,
        memories_used_count=len(hindsight_memories),
        ai_model=ai_model,
        ai_status=ai_status,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "brief_id": record.id,
        "contact": contact_dict,
        "upcoming_title": record.upcoming_title,
        "brief": brief,
        "no_memory_comparison": no_memory_brief,
        "provenance": {
            "memory_source": memory_source,
            "hindsight_status": recall_res.get("status"),
            "hindsight_error": recall_res.get("error"),
            "hindsight_bank_id": bank_id,
            "memories_retrieved": hindsight_memories,
            "memories_used_count": len(hindsight_memories),
            "hindsight_reflection": hindsight_reflection,
            "structured_meetings_count": len(meetings),
            "structured_commitments_count": len(commitments),
            "preferences_applied": prefs,
            "preferences_hindsight_status": pref_recall.get("status"),
            "ai_status": ai_status,
            "ai_model": ai_model,
            "ai_error": ai_error,
        },
        "created_at": record.created_at.isoformat(),
    }
