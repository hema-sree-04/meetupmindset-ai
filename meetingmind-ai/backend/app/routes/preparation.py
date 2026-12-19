"""Meeting Preparation brief generation, history, and PDF export APIs."""
from __future__ import annotations

import json
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Contact, PreparationBrief, UpcomingMeeting
from ..schemas import PrepareMeetingRequest
from ..services.pdf_service import build_brief_pdf
from ..services.preparation_service import generate_brief

router = APIRouter(prefix="/api/prepare", tags=["Meeting Preparation"])


@router.post("")
def prepare_meeting(payload: PrepareMeetingRequest, db: Session = Depends(get_db)):
    try:
        result = generate_brief(
            db,
            contact_id=payload.contact_id,
            upcoming_title=payload.upcoming_title,
            upcoming_notes=payload.upcoming_notes,
            compare_without_memory=payload.compare_without_memory,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if payload.upcoming_meeting_id:
        row = db.get(UpcomingMeeting, payload.upcoming_meeting_id)
        if row:
            row.prepared = True
            db.commit()

    return result


@router.get("/history")
def list_brief_history(contact_id: Optional[int] = Query(None), db: Session = Depends(get_db)):
    q = db.query(PreparationBrief)
    if contact_id is not None:
        q = q.filter(PreparationBrief.contact_id == contact_id)
    rows = q.order_by(desc(PreparationBrief.created_at)).limit(25).all()
    contacts = {c.id: c for c in db.query(Contact).all()}
    return [
        {
            "id": r.id,
            "contact_id": r.contact_id,
            "contact_name": contacts[r.contact_id].name if r.contact_id in contacts else "Unknown",
            "upcoming_title": r.upcoming_title,
            "memory_source": r.memory_source,
            "memories_used_count": r.memories_used_count,
            "ai_model": r.ai_model,
            "ai_status": r.ai_status,
            "brief": json.loads(r.brief_json),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/{brief_id}/pdf")
def download_brief_pdf(brief_id: int, db: Session = Depends(get_db)):
    record = db.get(PreparationBrief, brief_id)
    if not record:
        raise HTTPException(status_code=404, detail="Preparation brief not found.")
    contact = db.get(Contact, record.contact_id)
    contact_name = contact.name if contact else "Contact"
    contact_company = contact.company if contact else None
    brief = json.loads(record.brief_json)

    pdf_bytes = build_brief_pdf(
        contact_name=contact_name,
        contact_company=contact_company,
        brief=brief,
        meta={
            "memory_source": record.memory_source,
            "memories_used_count": record.memories_used_count,
            "ai_model": record.ai_model,
        },
    )
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", contact_name).strip("_") or "meeting"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="MeetingMind_Brief_{safe_name}_{brief_id}.pdf"'
        },
    )
