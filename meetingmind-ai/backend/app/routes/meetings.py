"""Meeting CRUD, TXT/PDF upload, Groq extraction, and upcoming meeting APIs."""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Contact, Meeting, UpcomingMeeting
from ..schemas import MeetingCreate, UpcomingMeetingCreate
from ..services.meeting_service import process_and_retain_meeting, serialize_meeting
from ..utils.file_parser import extract_text_from_upload

router = APIRouter(prefix="/api/meetings", tags=["Meetings"])


@router.get("")
def list_meetings(contact_id: Optional[int] = Query(None), db: Session = Depends(get_db)):
    q = db.query(Meeting)
    if contact_id is not None:
        q = q.filter(Meeting.contact_id == contact_id)
    meetings = q.order_by(desc(Meeting.meeting_date), desc(Meeting.created_at)).all()
    return [serialize_meeting(m) for m in meetings]


@router.get("/upcoming/list")
def list_upcoming_meetings(db: Session = Depends(get_db)):
    rows = db.query(UpcomingMeeting).order_by(UpcomingMeeting.scheduled_for.asc()).all()
    return [
        {
            "id": r.id,
            "contact_id": r.contact_id,
            "contact_name": r.contact.name if r.contact else "Unknown",
            "contact_company": r.contact.company if r.contact else None,
            "title": r.title,
            "scheduled_for": r.scheduled_for.isoformat(),
            "agenda_notes": r.agenda_notes,
            "prepared": r.prepared,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]


@router.post("/upcoming", status_code=201)
def create_upcoming_meeting(payload: UpcomingMeetingCreate, db: Session = Depends(get_db)):
    contact = db.get(Contact, payload.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")
    row = UpcomingMeeting(
        contact_id=payload.contact_id,
        title=payload.title.strip(),
        scheduled_for=payload.scheduled_for,
        agenda_notes=payload.agenda_notes.strip() if payload.agenda_notes else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "contact_id": row.contact_id,
        "contact_name": contact.name,
        "contact_company": contact.company,
        "title": row.title,
        "scheduled_for": row.scheduled_for.isoformat(),
        "agenda_notes": row.agenda_notes,
        "prepared": row.prepared,
    }


@router.delete("/upcoming/{upcoming_id}")
def delete_upcoming_meeting(upcoming_id: int, db: Session = Depends(get_db)):
    row = db.get(UpcomingMeeting, upcoming_id)
    if not row:
        raise HTTPException(status_code=404, detail="Upcoming meeting not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": upcoming_id}


@router.get("/{meeting_id}")
def get_meeting(meeting_id: int, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    return serialize_meeting(meeting)


@router.post("", status_code=201)
def create_meeting(payload: MeetingCreate, db: Session = Depends(get_db)):
    contact = db.get(Contact, payload.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")

    meeting = Meeting(
        contact_id=payload.contact_id,
        title=payload.title.strip(),
        meeting_date=payload.meeting_date,
        raw_notes=payload.raw_notes.strip(),
        ai_status="pending",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    return process_and_retain_meeting(db, meeting, force_ai=payload.auto_process)


@router.post("/upload", status_code=201)
async def upload_meeting_notes(
    contact_id: int = Form(...),
    title: str = Form(...),
    meeting_date: str = Form(...),
    file: UploadFile = File(...),
    auto_process: bool = Form(True),
    db: Session = Depends(get_db),
):
    contact = db.get(Contact, contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")

    try:
        parsed_date = date.fromisoformat(meeting_date.strip()[:10])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid meeting_date format. Use YYYY-MM-DD.") from exc

    settings = get_settings()
    filename, text = await extract_text_from_upload(file, settings.max_upload_bytes)

    meeting = Meeting(
        contact_id=contact_id,
        title=title.strip(),
        meeting_date=parsed_date,
        raw_notes=text,
        source_filename=filename,
        ai_status="pending",
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    return process_and_retain_meeting(db, meeting, force_ai=auto_process)


@router.post("/{meeting_id}/process")
def reprocess_meeting(meeting_id: int, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    return process_and_retain_meeting(db, meeting, force_ai=True)


@router.delete("/{meeting_id}")
def delete_meeting(meeting_id: int, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    db.delete(meeting)
    db.commit()
    return {"deleted": True, "id": meeting_id}
