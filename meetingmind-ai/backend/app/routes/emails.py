"""Smart follow-up email generation API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import FollowUpEmailRequest
from ..services.email_service import create_follow_up_email

router = APIRouter(prefix="/api/emails", tags=["Emails"])


@router.post("/follow-up")
def generate_follow_up(payload: FollowUpEmailRequest, db: Session = Depends(get_db)):
    try:
        return create_follow_up_email(
            db,
            contact_id=payload.contact_id,
            meeting_id=payload.meeting_id,
            tone_override=payload.tone_override,
            extra_context=payload.extra_context,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
