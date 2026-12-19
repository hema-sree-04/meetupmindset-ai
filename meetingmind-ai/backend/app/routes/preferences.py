"""User preparation preferences APIs persisted in SQLite and learned in Hindsight."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..schemas import PreferenceFeedbackRequest, UserPreferenceUpdate
from ..services.groq_service import GroqService
from ..services.memory_service import retain_and_log
from ..services.preparation_service import get_or_create_preferences, serialize_preferences

router = APIRouter(prefix="/api/preferences", tags=["User Preferences"])


@router.get("")
def get_preferences(db: Session = Depends(get_db)):
    pref = get_or_create_preferences(db)
    return serialize_preferences(pref)


@router.put("")
def update_preferences(payload: UserPreferenceUpdate, db: Session = Depends(get_db)):
    pref = get_or_create_preferences(db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(pref, field, value)
    db.commit()
    db.refresh(pref)

    settings = get_settings()
    summary_doc = (
        f"User meeting preparation preferences updated: "
        f"summary_length={pref.summary_length}, tone={pref.tone}, "
        f"format_style={pref.format_style}, focus_area={pref.focus_area}. "
        f"Preferred agenda structure: {pref.agenda_structure}. "
        f"Custom instructions: {pref.custom_instructions}."
    )
    _log, hs_res = retain_and_log(
        db,
        bank_id=settings.preferences_bank_id,
        content=summary_doc,
        memory_category="preference",
        context="User meeting preparation preferences",
        document_id="user-preferences-profile",
        tags=["preference", "meeting_prep"],
    )
    pref.hindsight_sync_status = hs_res["sync_status"]
    pref.hindsight_error = hs_res.get("error")
    db.commit()
    db.refresh(pref)

    out = serialize_preferences(pref)
    out["hindsight"] = hs_res
    return out


@router.post("/feedback")
def learn_from_feedback(payload: PreferenceFeedbackRequest, db: Session = Depends(get_db)):
    """Teach MeetingMind AI a new meeting-prep preference and store it in Hindsight."""
    pref = get_or_create_preferences(db)
    groq = GroqService()
    learned_rule = payload.feedback.strip()
    extracted = {}

    if groq.is_configured:
        try:
            extracted = groq.summarize_preference_feedback(payload.feedback)
            if extracted.get("learned_rule"):
                learned_rule = extracted["learned_rule"]
            for k in ("summary_length", "tone", "format_style", "focus_area"):
                val = extracted.get(k)
                if val and val != "null":
                    setattr(pref, k, val)
        except Exception:
            pass

    notes = json.loads(pref.learned_notes_json or "[]")
    if learned_rule not in notes:
        notes.insert(0, learned_rule)
    pref.learned_notes_json = json.dumps(notes[:20])

    settings = get_settings()
    _log, hs_res = retain_and_log(
        db,
        bank_id=settings.preferences_bank_id,
        content=f"Learned user preference for future meeting briefs: {learned_rule} (raw feedback: {payload.feedback})",
        memory_category="preference",
        context="Learned user preference feedback",
        tags=["preference", "learned"],
    )
    pref.hindsight_sync_status = hs_res["sync_status"]
    pref.hindsight_error = hs_res.get("error")
    db.commit()
    db.refresh(pref)

    out = serialize_preferences(pref)
    out["learned_rule"] = learned_rule
    out["extracted"] = extracted
    out["hindsight"] = hs_res
    return out
