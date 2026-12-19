"""Promise Tracker / Commitment management APIs with automatic overdue detection."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Commitment, Contact, Meeting
from ..schemas import CommitmentCreate, CommitmentUpdate
from ..services.meeting_service import serialize_commitment
from ..services.memory_service import ensure_contact_bank_id, retain_and_log

router = APIRouter(prefix="/api/commitments", tags=["Commitments"])


@router.get("")
def list_commitments(
    status: Optional[str] = Query(None),
    contact_id: Optional[int] = Query(None),
    owner_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(Commitment)
    if contact_id is not None:
        q = q.filter(Commitment.contact_id == contact_id)
    if owner_type in {"user", "contact"}:
        q = q.filter(Commitment.owner_type == owner_type)

    rows = q.order_by(Commitment.deadline.asc().nulls_last(), desc(Commitment.created_at)).all()
    items = [serialize_commitment(c) for c in rows]

    counts = {
        "all": len(items),
        "pending": sum(1 for i in items if i["computed_status"] == "pending"),
        "overdue": sum(1 for i in items if i["computed_status"] == "overdue"),
        "completed": sum(1 for i in items if i["computed_status"] == "completed"),
    }

    if status in {"pending", "overdue", "completed"}:
        items = [i for i in items if i["computed_status"] == status]

    return {"items": items, "counts": counts}


@router.post("", status_code=201)
def create_commitment(payload: CommitmentCreate, db: Session = Depends(get_db)):
    contact = db.get(Contact, payload.contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found.")
    if payload.meeting_id and not db.get(Meeting, payload.meeting_id):
        raise HTTPException(status_code=404, detail="Source meeting not found.")

    row = Commitment(
        contact_id=payload.contact_id,
        meeting_id=payload.meeting_id,
        description=payload.description.strip(),
        owner_type=payload.owner_type,
        owner_name=payload.owner_name.strip(),
        deadline=payload.deadline,
        deadline_text=payload.deadline_text,
        status=payload.status,
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    # Record commitment inside Hindsight memory bank
    bank_id = ensure_contact_bank_id(db, contact)
    due_str = row.deadline.isoformat() if row.deadline else (row.deadline_text or "unspecified")
    _log, hs_res = retain_and_log(
        db,
        bank_id=bank_id,
        content=(
            f"Commitment recorded for {contact.name}: {row.owner_name} ({row.owner_type}) "
            f"promised to: {row.description}. Deadline: {due_str}. Status: {row.status}."
        ),
        memory_category="commitment",
        context=f"Commitment tracking for {contact.name}",
        contact=contact,
        meeting_id=row.meeting_id,
        document_id=f"commitment-{row.id}",
        tags=["commitment", f"contact:{contact.id}"],
    )

    out = serialize_commitment(row)
    out["hindsight"] = hs_res
    return out


@router.patch("/{commitment_id}")
def update_commitment(
    commitment_id: int, payload: CommitmentUpdate, db: Session = Depends(get_db)
):
    row = db.get(Commitment, commitment_id)
    if not row:
        raise HTTPException(status_code=404, detail="Commitment not found.")

    prev_status = row.status
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(row, field, value)

    if updates.get("status") == "completed" and prev_status != "completed":
        row.completed_at = datetime.now(timezone.utc)
    elif updates.get("status") in {"pending", "overdue"}:
        row.completed_at = None

    db.commit()
    db.refresh(row)

    hs_res = None
    if updates.get("status") and updates.get("status") != prev_status:
        contact = db.get(Contact, row.contact_id)
        if contact:
            bank_id = ensure_contact_bank_id(db, contact)
            category = "completion" if row.status == "completed" else "commitment"
            _log, hs_res = retain_and_log(
                db,
                bank_id=bank_id,
                content=(
                    f"Commitment status updated for {contact.name}: \"{row.description}\" "
                    f"(Owner: {row.owner_name}) is now marked as {row.status.upper()}."
                ),
                memory_category=category,
                context="Commitment status update",
                contact=contact,
                meeting_id=row.meeting_id,
                document_id=f"commitment-{row.id}-status",
                tags=[category, "commitment", f"contact:{contact.id}"],
            )

    out = serialize_commitment(row)
    if hs_res is not None:
        out["hindsight"] = hs_res
    return out


@router.delete("/{commitment_id}")
def delete_commitment(commitment_id: int, db: Session = Depends(get_db)):
    row = db.get(Commitment, commitment_id)
    if not row:
        raise HTTPException(status_code=404, detail="Commitment not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": commitment_id}
