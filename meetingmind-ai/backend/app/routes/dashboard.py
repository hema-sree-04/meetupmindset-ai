"""Dashboard metrics, recent activity, and AI insights."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Commitment, Contact, Meeting, MemoryAuditLog, UpcomingMeeting
from ..services.groq_service import GroqService
from ..services.hindsight_service import HindsightService
from ..services.meeting_service import compute_commitment_status, serialize_commitment

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard(db: Session = Depends(get_db)):
    contacts = db.query(Contact).all()
    meetings = db.query(Meeting).order_by(desc(Meeting.meeting_date), desc(Meeting.created_at)).all()
    commitments = db.query(Commitment).all()
    upcoming = (
        db.query(UpcomingMeeting)
        .filter(UpcomingMeeting.scheduled_for >= datetime.now(timezone.utc))
        .order_by(UpcomingMeeting.scheduled_for.asc())
        .all()
    )
    if not upcoming:
        upcoming = db.query(UpcomingMeeting).order_by(UpcomingMeeting.scheduled_for.asc()).limit(5).all()

    serialized_commitments = [serialize_commitment(c) for c in commitments]
    pending = [c for c in serialized_commitments if c["computed_status"] == "pending"]
    overdue = [c for c in serialized_commitments if c["computed_status"] == "overdue"]
    completed = [c for c in serialized_commitments if c["computed_status"] == "completed"]

    total_logs = db.query(MemoryAuditLog).count()
    synced_logs = db.query(MemoryAuditLog).filter(MemoryAuditLog.sync_status == "synced").count()
    queued_logs = db.query(MemoryAuditLog).filter(MemoryAuditLog.sync_status.in_(["pending_sync", "failed"])).count()

    # Recent activity feed combining meetings & memory events
    activity = []
    for m in meetings[:6]:
        activity.append(
            {
                "id": f"meeting-{m.id}",
                "type": "meeting",
                "title": m.title,
                "subtitle": f"{m.contact.name if m.contact else 'Contact'} • {m.meeting_date.isoformat()}",
                "status": m.hindsight_sync_status,
                "timestamp": m.created_at.isoformat() if m.created_at else m.meeting_date.isoformat(),
                "contact_id": m.contact_id,
            }
        )
    for c in overdue[:3]:
        activity.append(
            {
                "id": f"overdue-{c['id']}",
                "type": "overdue",
                "title": f"Overdue commitment: {c['description']}",
                "subtitle": f"{c['contact_name']} • Owner: {c['owner_name']} • Due {c.get('deadline') or c.get('deadline_text')}",
                "status": "overdue",
                "timestamp": c["created_at"] or "",
                "contact_id": c["contact_id"],
            }
        )

    upcoming_out = [
        {
            "id": u.id,
            "contact_id": u.contact_id,
            "contact_name": u.contact.name if u.contact else "Unknown",
            "contact_company": u.contact.company if u.contact else None,
            "title": u.title,
            "scheduled_for": u.scheduled_for.isoformat(),
            "agenda_notes": u.agenda_notes,
            "prepared": u.prepared,
        }
        for u in upcoming[:5]
    ]

    stats = {
        "total_contacts": len(contacts),
        "total_meetings": len(meetings),
        "pending_commitments": len(pending),
        "overdue_follow_ups": len(overdue),
        "completed_commitments": len(completed),
        "upcoming_meetings": len(upcoming),
        "memories_synced": synced_logs,
        "memories_queued": queued_logs,
        "memories_total_logged": total_logs,
    }

    # Fact-grounded insights (use Groq when configured, otherwise deterministic factual highlights)
    insights = []
    insights_source = "factual"
    groq = GroqService()
    if groq.is_configured and (overdue or upcoming_out):
        try:
            insights = groq.generate_dashboard_insights(stats, overdue, upcoming_out)
            if insights:
                insights_source = "groq"
        except Exception:
            insights = []

    if not insights:
        if overdue:
            top = overdue[0]
            insights.append(
                f"{len(overdue)} overdue commitment(s) need attention — top priority: "
                f"\"{top['description']}\" for {top['contact_name']} (due {top.get('deadline') or top.get('deadline_text')})."
            )
        if upcoming_out:
            nxt = upcoming_out[0]
            insights.append(
                f"Next meeting: \"{nxt['title']}\" with {nxt['contact_name']}. "
                "Click Prepare for Meeting to pull historical context before the call."
            )
        if queued_logs > 0:
            insights.append(
                f"{queued_logs} interaction memory entry/entries are queued for Hindsight sync. "
                "Connect Hindsight in Settings and click Sync Pending Memories."
            )
        elif synced_logs > 0:
            insights.append(
                f"{synced_logs} interaction memory entry/entries are actively synced inside Hindsight."
            )

    hs = HindsightService()
    return {
        "stats": stats,
        "upcoming_meetings": upcoming_out,
        "overdue_commitments": overdue[:5],
        "recent_activity": activity[:8],
        "insights": insights,
        "insights_source": insights_source,
        "integrations": {
            "hindsight_configured": hs.is_configured,
            "hindsight_url": hs.base_url,
            "groq_configured": groq.is_configured,
            "groq_model": groq.model,
        },
        "sarah_demo_contact_id": next(
            (c.id for c in contacts if c.name.lower() == "sarah johnson"), None
        ),
    }
