"""Contact CRUD APIs with profile history and Hindsight memory bank linkage."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Commitment, Contact, Meeting, MemoryAuditLog
from ..schemas import ContactCreate, ContactUpdate
from ..services.hindsight_service import HindsightService
from ..services.meeting_service import (
    compute_commitment_status,
    serialize_commitment,
    serialize_meeting,
)

router = APIRouter(prefix="/api/contacts", tags=["Contacts"])


def _contact_summary(db: Session, contact: Contact) -> dict:
    meetings = (
        db.query(Meeting)
        .filter(Meeting.contact_id == contact.id)
        .order_by(desc(Meeting.meeting_date))
        .all()
    )
    commitments = db.query(Commitment).filter(Commitment.contact_id == contact.id).all()
    pending = sum(1 for c in commitments if compute_commitment_status(c) == "pending")
    overdue = sum(1 for c in commitments if compute_commitment_status(c) == "overdue")
    synced = (
        db.query(MemoryAuditLog)
        .filter(MemoryAuditLog.contact_id == contact.id, MemoryAuditLog.sync_status == "synced")
        .count()
    )
    return {
        "id": contact.id,
        "name": contact.name,
        "email": contact.email,
        "company": contact.company,
        "designation": contact.designation,
        "notes": contact.notes,
        "hindsight_bank_id": contact.hindsight_bank_id,
        "is_demo": contact.is_demo,
        "meeting_count": len(meetings),
        "pending_commitments": pending,
        "overdue_commitments": overdue,
        "synced_memory_count": synced,
        "last_meeting_date": meetings[0].meeting_date.isoformat() if meetings else None,
        "created_at": contact.created_at.isoformat(),
        "updated_at": contact.updated_at.isoformat(),
    }


@router.get("")
def list_contacts(search: str = Query("", max_length=120), db: Session = Depends(get_db)):
    q = db.query(Contact)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Contact.name.ilike(like),
                Contact.company.ilike(like),
                Contact.email.ilike(like),
                Contact.designation.ilike(like),
            )
        )
    contacts = q.order_by(Contact.name.asc()).all()
    return [_contact_summary(db, c) for c in contacts]


@router.post("", status_code=201)
def create_contact(payload: ContactCreate, db: Session = Depends(get_db)):
    settings = get_settings()
    contact = Contact(
        name=payload.name.strip(),
        email=payload.email.strip() if payload.email else None,
        company=payload.company.strip() if payload.company else None,
        designation=payload.designation.strip() if payload.designation else None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)

    contact.hindsight_bank_id = settings.contact_bank_id(contact.id)
    db.commit()
    db.refresh(contact)

    # Best-effort Hindsight bank initialization (non-blocking if unconfigured)
    hs = HindsightService()
    bank_status = hs.ensure_bank(
        contact.hindsight_bank_id,
        name=f"MeetingMind — {contact.name}",
        background=(
            f"Contact: {contact.name}. Role: {contact.designation or 'N/A'}. "
            f"Company: {contact.company or 'N/A'}. Notes: {contact.notes or 'None'}"
        ),
    )

    out = _contact_summary(db, contact)
    out["hindsight_bank_init"] = bank_status
    return out


@router.get("/{contact_id}")
def get_contact(contact_id: int, db: Session = Depends(get_db)):
    contact = db.get(Contact, contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")

    meetings = (
        db.query(Meeting)
        .filter(Meeting.contact_id == contact.id)
        .order_by(desc(Meeting.meeting_date), desc(Meeting.created_at))
        .all()
    )
    commitments = (
        db.query(Commitment)
        .filter(Commitment.contact_id == contact.id)
        .order_by(Commitment.deadline.asc().nulls_last(), desc(Commitment.created_at))
        .all()
    )
    out = _contact_summary(db, contact)
    out["meetings"] = [serialize_meeting(m) for m in meetings]
    out["commitments"] = [serialize_commitment(c) for c in commitments]
    return out


@router.put("/{contact_id}")
def update_contact(contact_id: int, payload: ContactUpdate, db: Session = Depends(get_db)):
    contact = db.get(Contact, contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(contact, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(contact)
    return _contact_summary(db, contact)


@router.delete("/{contact_id}")
def delete_contact(contact_id: int, db: Session = Depends(get_db)):
    contact = db.get(Contact, contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")
    db.delete(contact)
    db.commit()
    return {"deleted": True, "id": contact_id}
