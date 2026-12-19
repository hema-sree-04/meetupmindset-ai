"""Hindsight Memory Explorer APIs: overview, retain, recall, Q&A demo, and pending sync."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Contact, MemoryAuditLog
from ..schemas import MemoryQuestionRequest, MemoryRecallRequest, MemoryRetainRequest
from ..services.groq_service import GroqService
from ..services.hindsight_service import HindsightService
from ..services.memory_service import (
    ensure_contact_bank_id,
    get_contact_timeline,
    retain_and_log,
    sync_pending_logs,
)

router = APIRouter(prefix="/api/memories", tags=["Hindsight Memory"])


@router.get("/overview")
def memory_overview(contact_id: Optional[int] = Query(None), db: Session = Depends(get_db)):
    hs = HindsightService()
    health = hs.health_check()
    timeline = get_contact_timeline(db, contact_id=contact_id, limit=120)

    # Also query Hindsight directly for live stored memory units when connected
    live_memories = []
    live_status = "not_configured"
    live_error = None
    bank_id = None

    if contact_id is not None:
        contact = db.get(Contact, contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found.")
        bank_id = ensure_contact_bank_id(db, contact)
        if health["status"] == "connected":
            listed = hs.list_memories(bank_id=bank_id, limit=100)
            live_memories = listed.get("items") or []
            live_status = listed.get("status")
            live_error = listed.get("error")
        else:
            live_status = health["status"]
            live_error = health["message"]
    else:
        live_status = health["status"]
        live_error = health["message"]

    stats_q = db.query(MemoryAuditLog)
    if contact_id is not None:
        stats_q = stats_q.filter(MemoryAuditLog.contact_id == contact_id)
    all_logs = stats_q.all()

    return {
        "hindsight_health": health,
        "selected_contact_id": contact_id,
        "selected_bank_id": bank_id,
        "live_hindsight_memories": live_memories,
        "live_status": live_status,
        "live_error": live_error,
        "sync_audit_timeline": timeline,
        "counts": {
            "total_logged": len(all_logs),
            "synced": sum(1 for l in all_logs if l.sync_status == "synced"),
            "pending_sync": sum(1 for l in all_logs if l.sync_status == "pending_sync"),
            "failed": sum(1 for l in all_logs if l.sync_status == "failed"),
            "live_units_in_hindsight": len(live_memories),
        },
    }


@router.post("/retain", status_code=201)
def retain_memory(payload: MemoryRetainRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    contact = None
    if payload.contact_id is not None:
        contact = db.get(Contact, payload.contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found.")
        bank_id = ensure_contact_bank_id(db, contact)
        tags = [payload.memory_category, f"contact:{contact.id}"]
    else:
        bank_id = settings.preferences_bank_id
        tags = ["user_preference", payload.memory_category]

    log, result = retain_and_log(
        db,
        bank_id=bank_id,
        content=payload.content.strip(),
        memory_category=payload.memory_category,
        context=payload.context or "manual entry",
        contact=contact,
        tags=tags,
    )
    return {
        "audit_log_id": log.id,
        "bank_id": bank_id,
        "hindsight": result,
    }


@router.post("/recall")
def recall_memory(payload: MemoryRecallRequest, db: Session = Depends(get_db)):
    contact = db.get(Contact, payload.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")

    hs = HindsightService()
    bank_id = ensure_contact_bank_id(db, contact)
    recall_res = hs.recall(
        bank_id=bank_id,
        query=payload.query,
        max_tokens=payload.max_tokens,
        budget="mid",
    )
    reflection = None
    if payload.use_reflect and recall_res.get("available"):
        reflection = hs.reflect(bank_id=bank_id, query=payload.query, budget="low")

    return {
        "contact_id": contact.id,
        "contact_name": contact.name,
        "bank_id": bank_id,
        "recall": recall_res,
        "reflection": reflection,
    }


@router.post("/ask")
def ask_memory_question(payload: MemoryQuestionRequest, db: Session = Depends(get_db)):
    """Demonstrates side-by-side Q&A: Hindsight Memory vs. No Historical Memory.

    Answers are strictly grounded in genuine Hindsight recall — never hardcoded or faked.
    """
    contact = db.get(Contact, payload.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")

    hs = HindsightService()
    groq = GroqService()
    bank_id = ensure_contact_bank_id(db, contact)

    recall_res = hs.recall(bank_id=bank_id, query=payload.question, max_tokens=2048, budget="mid")
    memories = recall_res.get("results") or []
    reflect_res = (
        hs.reflect(bank_id=bank_id, query=payload.question, budget="low")
        if recall_res.get("available")
        else {"available": False, "text": None}
    )

    if not recall_res.get("available"):
        return {
            "contact_name": contact.name,
            "question": payload.question,
            "bank_id": bank_id,
            "hindsight_available": False,
            "hindsight_status": recall_res.get("status"),
            "hindsight_error": recall_res.get("error"),
            "with_hindsight": {
                "answer": (
                    "Hindsight is not currently reachable or configured, so MeetingMind AI will not "
                    "fabricate a recalled memory. Connect Hindsight Cloud (HINDSIGHT_API_KEY) or a "
                    "local Hindsight server (http://localhost:8888), click 'Sync Pending Memories', "
                    "and ask this question again to see genuine Hindsight recall."
                ),
                "confirmed_facts": [],
                "suggestions": ["Configure Hindsight in Settings to enable live memory recall."],
                "source": "unavailable",
                "memories_retrieved": [],
                "reflection": None,
            },
            "without_memory": {
                "answer": (
                    f"I do not have access to past meetings or promises with {contact.name}. "
                    "Without persistent memory, I cannot tell you what was discussed or promised."
                ),
                "confirmed_facts": [],
                "source": "no_memory_baseline",
            },
            "ai_status": "skipped_hindsight_unavailable",
        }

    # Hindsight IS connected and returned real memories!
    if groq.is_configured:
        try:
            with_mem = groq.answer_memory_question(
                contact_name=contact.name,
                question=payload.question,
                hindsight_memories=memories,
                hindsight_reflection=reflect_res.get("text"),
                with_memory=True,
            )
            without_mem = groq.answer_memory_question(
                contact_name=contact.name,
                question=payload.question,
                hindsight_memories=[],
                hindsight_reflection=None,
                with_memory=False,
            )
            ai_status = "generated"
        except Exception as exc:
            ai_status = "failed"
            with_mem = {
                "answer": reflect_res.get("text")
                or ("\n".join(m["text"] for m in memories[:4]) if memories else "No matching memories found in Hindsight."),
                "confirmed_facts": [m["text"] for m in memories[:5]],
                "suggestions": [f"Groq synthesis error: {exc}"],
                "confidence": "medium" if memories else "low",
            }
            without_mem = {
                "answer": f"I have no historical memory of past meetings or promises with {contact.name}.",
                "confirmed_facts": [],
                "confidence": "none",
            }
    else:
        ai_status = "ai_unavailable"
        with_mem = {
            "answer": reflect_res.get("text")
            or (
                "Retrieved directly from Hindsight (configure GROQ_API_KEY for conversational synthesis):\n"
                + "\n".join(f"• {m['text']}" for m in memories[:5])
                if memories
                else f"Hindsight returned no memories for {contact.name} matching that question yet."
            ),
            "confirmed_facts": [m["text"] for m in memories[:6]],
            "suggestions": ["Add GROQ_API_KEY to synthesize natural-language answers over these Hindsight facts."],
            "confidence": "medium" if memories else "low",
        }
        without_mem = {
            "answer": f"I have no historical memory of past meetings or promises with {contact.name}.",
            "confirmed_facts": [],
            "confidence": "none",
        }

    with_mem["source"] = "hindsight"
    with_mem["memories_retrieved"] = memories
    with_mem["reflection"] = reflect_res.get("text")
    without_mem["source"] = "no_memory_baseline"

    return {
        "contact_name": contact.name,
        "question": payload.question,
        "bank_id": bank_id,
        "hindsight_available": True,
        "hindsight_status": "connected",
        "hindsight_error": None,
        "with_hindsight": with_mem,
        "without_memory": without_mem,
        "ai_status": ai_status,
        "ai_model": groq.model if groq.is_configured else None,
    }


@router.post("/sync-pending")
def sync_pending(payload: Optional[dict] = Body(default=None), db: Session = Depends(get_db)):
    contact_id = payload.get("contact_id") if isinstance(payload, dict) else None
    return sync_pending_logs(db, contact_id=contact_id)
