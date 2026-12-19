"""Pydantic v2 request and response schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------- Contacts ----------
class ContactBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    email: Optional[str] = Field(None, max_length=200)
    company: Optional[str] = Field(None, max_length=160)
    designation: Optional[str] = Field(None, max_length=160)
    notes: Optional[str] = None


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=160)
    email: Optional[str] = Field(None, max_length=200)
    company: Optional[str] = Field(None, max_length=160)
    designation: Optional[str] = Field(None, max_length=160)
    notes: Optional[str] = None


class ContactSummaryOut(ContactBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    hindsight_bank_id: Optional[str] = None
    is_demo: bool = False
    meeting_count: int = 0
    pending_commitments: int = 0
    overdue_commitments: int = 0
    synced_memory_count: int = 0
    last_meeting_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime


# ---------- Commitments ----------
class CommitmentCreate(BaseModel):
    contact_id: int
    meeting_id: Optional[int] = None
    description: str = Field(..., min_length=1)
    owner_type: Literal["user", "contact"] = "user"
    owner_name: str = Field(..., min_length=1, max_length=160)
    deadline: Optional[date] = None
    deadline_text: Optional[str] = Field(None, max_length=120)
    status: Literal["pending", "completed", "overdue"] = "pending"


class CommitmentUpdate(BaseModel):
    description: Optional[str] = None
    owner_type: Optional[Literal["user", "contact"]] = None
    owner_name: Optional[str] = None
    deadline: Optional[date] = None
    deadline_text: Optional[str] = None
    status: Optional[Literal["pending", "completed", "overdue"]] = None


class CommitmentOut(BaseModel):
    id: int
    contact_id: int
    contact_name: str
    contact_company: Optional[str] = None
    meeting_id: Optional[int] = None
    meeting_title: Optional[str] = None
    description: str
    owner_type: str
    owner_name: str
    deadline: Optional[date] = None
    deadline_text: Optional[str] = None
    status: str
    computed_status: str
    completed_at: Optional[datetime] = None
    is_demo: bool = False
    created_at: datetime


# ---------- Meetings ----------
class MeetingCreate(BaseModel):
    contact_id: int
    title: str = Field(..., min_length=1, max_length=240)
    meeting_date: date
    raw_notes: str = Field(..., min_length=1)
    auto_process: bool = True


class MeetingOut(BaseModel):
    id: int
    contact_id: int
    contact_name: str
    contact_company: Optional[str] = None
    title: str
    meeting_date: date
    raw_notes: str
    source_filename: Optional[str] = None
    summary: Optional[str] = None
    topics: List[str] = []
    decisions: List[str] = []
    user_promises: List[Dict[str, Any]] = []
    contact_promises: List[Dict[str, Any]] = []
    deadlines: List[str] = []
    action_items: List[str] = []
    follow_ups: List[str] = []
    concerns: List[str] = []
    contact_preferences: List[str] = []
    ai_status: str
    ai_model: Optional[str] = None
    ai_error: Optional[str] = None
    hindsight_sync_status: str
    hindsight_document_id: Optional[str] = None
    hindsight_error: Optional[str] = None
    hindsight_synced_at: Optional[datetime] = None
    is_demo: bool = False
    created_at: datetime
    updated_at: datetime


class ContactDetailOut(ContactSummaryOut):
    meetings: List[MeetingOut] = []
    commitments: List[CommitmentOut] = []


# ---------- Upcoming Meetings ----------
class UpcomingMeetingCreate(BaseModel):
    contact_id: int
    title: str = Field(..., min_length=1, max_length=240)
    scheduled_for: datetime
    agenda_notes: Optional[str] = None


class UpcomingMeetingOut(BaseModel):
    id: int
    contact_id: int
    contact_name: str
    contact_company: Optional[str] = None
    title: str
    scheduled_for: datetime
    agenda_notes: Optional[str] = None
    prepared: bool = False
    is_demo: bool = False


# ---------- Memory ----------
class MemoryRetainRequest(BaseModel):
    contact_id: Optional[int] = None
    content: str = Field(..., min_length=3)
    context: Optional[str] = "manual entry"
    memory_category: str = "interaction"


class MemoryRecallRequest(BaseModel):
    contact_id: int
    query: str = Field(..., min_length=2)
    max_tokens: int = Field(2048, ge=128, le=8192)
    use_reflect: bool = False


class MemoryQuestionRequest(BaseModel):
    contact_id: int
    question: str = Field(..., min_length=2)


# ---------- Meeting Preparation ----------
class PrepareMeetingRequest(BaseModel):
    contact_id: int
    upcoming_title: Optional[str] = None
    upcoming_notes: Optional[str] = None
    upcoming_meeting_id: Optional[int] = None
    compare_without_memory: bool = True


# ---------- Follow-up Email ----------
class FollowUpEmailRequest(BaseModel):
    contact_id: int
    meeting_id: Optional[int] = None
    tone_override: Optional[Literal["formal", "professional", "conversational"]] = None
    extra_context: Optional[str] = None


# ---------- Preferences ----------
class UserPreferenceUpdate(BaseModel):
    summary_length: Optional[Literal["concise", "balanced", "detailed"]] = None
    tone: Optional[Literal["formal", "professional", "conversational"]] = None
    format_style: Optional[Literal["bullet_points", "executive_memo", "structured_sections"]] = None
    focus_area: Optional[Literal["action_items", "relationships", "commitments", "strategic"]] = None
    agenda_structure: Optional[str] = None
    custom_instructions: Optional[str] = None


class PreferenceFeedbackRequest(BaseModel):
    feedback: str = Field(..., min_length=3, max_length=1000)


# ---------- Settings ----------
class RuntimeSettingsUpdate(BaseModel):
    groq_api_key: Optional[str] = None
    groq_model: Optional[str] = None
    hindsight_api_url: Optional[str] = None
    hindsight_api_key: Optional[str] = None
    hindsight_bank_prefix: Optional[str] = None
