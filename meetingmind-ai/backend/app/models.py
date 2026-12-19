"""SQLAlchemy ORM models for structured application records.

Note: SQLite stores structured application state (contacts, meetings, commitments,
preferences, and Hindsight sync audit records). Long-term semantic memory, recall,
and learning are handled by Hindsight via hindsight_service.py.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Contact(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    company: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    designation: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hindsight_bank_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    meetings: Mapped[list["Meeting"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan", order_by="desc(Meeting.meeting_date)"
    )
    commitments: Mapped[list["Commitment"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan"
    )
    memory_logs: Mapped[list["MemoryAuditLog"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan"
    )
    upcoming_meetings: Mapped[list["UpcomingMeeting"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan"
    )


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    raw_notes: Mapped[str] = mapped_column(Text, nullable=False)
    source_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Structured AI extraction (stored as JSON strings in SQLite)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    topics_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    decisions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    user_promises_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    contact_promises_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    deadlines_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    action_items_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    follow_ups_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    concerns_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    contact_preferences_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    ai_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    ai_model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    ai_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    hindsight_sync_status: Mapped[str] = mapped_column(
        String(40), default="pending_sync", nullable=False
    )  # synced | failed | pending_sync
    hindsight_document_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    hindsight_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hindsight_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    contact: Mapped["Contact"] = relationship(back_populates="meetings")
    commitments: Mapped[list["Commitment"]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )


class Commitment(Base):
    __tablename__ = "commitments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    meeting_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), nullable=True, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    owner_type: Mapped[str] = mapped_column(String(20), default="user", nullable=False)  # user | contact
    owner_name: Mapped[str] = mapped_column(String(160), nullable=False)
    deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    deadline_text: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False, index=True
    )  # pending | completed | overdue
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    contact: Mapped["Contact"] = relationship(back_populates="commitments")
    meeting: Mapped[Optional["Meeting"]] = relationship(back_populates="commitments")


class UpcomingMeeting(Base):
    __tablename__ = "upcoming_meetings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    agenda_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    prepared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    contact: Mapped["Contact"] = relationship(back_populates="upcoming_meetings")


class MemoryAuditLog(Base):
    """Audit trail of content sent to Hindsight (NOT a fake replacement memory store).

    Tracks exact sync status so the UI never pretends a memory was stored in Hindsight
    if the remote call failed or credentials were missing. Pending items can be retried
    once Hindsight is connected.
    """
    __tablename__ = "memory_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contact_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    meeting_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    bank_id: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    document_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    memory_category: Mapped[str] = mapped_column(
        String(60), default="interaction", nullable=False
    )  # interaction | commitment | decision | preference | completion | follow_up
    content: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    event_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    sync_status: Mapped[str] = mapped_column(
        String(30), default="pending_sync", nullable=False, index=True
    )  # synced | failed | pending_sync
    hindsight_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    contact: Mapped[Optional["Contact"]] = relationship(back_populates="memory_logs")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    summary_length: Mapped[str] = mapped_column(String(30), default="detailed", nullable=False)  # concise | balanced | detailed
    tone: Mapped[str] = mapped_column(String(30), default="professional", nullable=False)  # formal | professional | conversational
    format_style: Mapped[str] = mapped_column(String(40), default="bullet_points", nullable=False)  # bullet_points | executive_memo | structured_sections
    focus_area: Mapped[str] = mapped_column(String(40), default="action_items", nullable=False)  # action_items | relationships | commitments | strategic
    agenda_structure: Mapped[str] = mapped_column(
        Text,
        default="1. Quick recap & rapport\n2. Status of pending commitments\n3. New requirements & concerns\n4. Next steps & deadlines",
        nullable=False,
    )
    custom_instructions: Mapped[str] = mapped_column(
        Text,
        default="Always highlight overdue or pending promises at the very top and include budget figures clearly.",
        nullable=False,
    )
    learned_notes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    hindsight_sync_status: Mapped[str] = mapped_column(String(30), default="pending_sync", nullable=False)
    hindsight_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class PreparationBrief(Base):
    __tablename__ = "preparation_briefs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    upcoming_title: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    brief_json: Mapped[str] = mapped_column(Text, nullable=False)
    memory_source: Mapped[str] = mapped_column(String(60), nullable=False)  # hindsight | unavailable
    memories_used_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ai_model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    ai_status: Mapped[str] = mapped_column(String(40), default="generated", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
