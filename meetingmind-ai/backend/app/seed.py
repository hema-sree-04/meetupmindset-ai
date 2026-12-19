"""Realistic demo data seeder featuring the Sarah Johnson scenario and additional contacts."""
from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.orm import Session

from .config import get_settings
from .models import (
    Commitment,
    Contact,
    Meeting,
    MemoryAuditLog,
    UpcomingMeeting,
    UserPreference,
)
from .services.hindsight_service import HindsightService
from .services.meeting_service import build_meeting_memory_document


def _days_ago(n: int) -> date:
    return date.today() - timedelta(days=n)


def _days_from_now(n: int, hour: int = 11) -> datetime:
    d = date.today() + timedelta(days=n)
    return datetime.combine(d, time(hour, 0), tzinfo=timezone.utc)


def seed_demo_data(db: Session, force: bool = False) -> dict:
    """Seed realistic demo records without duplicating existing data.

    When Hindsight is configured, immediately pushes demo memories to Hindsight.
    When Hindsight is not configured, records them honestly as 'pending_sync' so
    the user can sync with one click after adding HINDSIGHT_API_KEY.
    """
    existing = db.query(Contact).count()
    if existing > 0 and not force:
        return {"seeded": False, "message": "Database already contains contacts."}

    if force:
        db.query(MemoryAuditLog).delete()
        db.query(UpcomingMeeting).delete()
        db.query(Commitment).delete()
        db.query(Meeting).delete()
        db.query(Contact).delete()
        db.commit()

    settings = get_settings()
    hs = HindsightService()

    # Ensure default user preferences exist
    if not db.query(UserPreference).first():
        pref = UserPreference(
            summary_length="detailed",
            tone="professional",
            format_style="bullet_points",
            focus_area="action_items",
            agenda_structure=(
                "1. Quick recap & rapport\n"
                "2. Status of pending & overdue commitments\n"
                "3. Latest requirements, scope & budget\n"
                "4. Clear next steps with owners & deadlines"
            ),
            custom_instructions=(
                "Always highlight overdue or pending promises at the top of the brief "
                "and surface exact budgets in INR (₹) when discussed."
            ),
            learned_notes_json=json.dumps(
                [
                    "Highlight pending and overdue commitments before new agenda topics.",
                    "Use crisp bullet points with owners and deadlines.",
                    "Preserve exact budget figures and client preferences verbatim.",
                ]
            ),
            hindsight_sync_status="pending_sync",
        )
        db.add(pref)
        db.commit()

    # --- 1. SARAH JOHNSON (Core Hackathon Demo Scenario) ---
    sarah = Contact(
        name="Sarah Johnson",
        email="sarah.johnson@northstarretail.in",
        company="NorthStar Retail Pvt Ltd",
        designation="Head of Digital Experience",
        notes=(
            "Decision maker for the Q1 digital storefront revamp. Prefers crisp milestone "
            "timelines, transparent pricing breakdowns, and weekly Friday check-ins."
        ),
        is_demo=True,
    )
    arjun = Contact(
        name="Arjun Mehta",
        email="arjun@deccanfintech.com",
        company="Deccan FinTech",
        designation="VP of Product",
        notes="Interested in AI onboarding assistant pilot for SME lending customers in Hyderabad.",
        is_demo=True,
    )
    priya = Contact(
        name="Priya Nair",
        email="priya.nair@vervehealth.io",
        company="Verve Health Systems",
        designation="Operations Director",
        notes="Focused on HIPAA/DPDP compliance, audit trails, and phased clinic rollout.",
        is_demo=True,
    )
    vikram = Contact(
        name="Vikram Reddy",
        email="vikram@charminarlabs.in",
        company="Charminar Cloud Labs",
        designation="CTO",
        notes="Technical stakeholder evaluating API latency SLAs and cloud deployment cost.",
        is_demo=True,
    )
    db.add_all([sarah, arjun, priya, vikram])
    db.commit()
    for c in (sarah, arjun, priya, vikram):
        c.hindsight_bank_id = settings.contact_bank_id(c.id)
    db.commit()

    # Sarah Meeting 1: Website redesign + proposal promised by Friday + ₹2,00,000 budget
    sarah_m1_date = _days_ago(12)
    sarah_proposal_due = _days_ago(5)  # Intentionally past due to showcase overdue/pending recall!
    sarah_m1 = Meeting(
        contact_id=sarah.id,
        title="Website Redesign Kickoff & Budget Discovery",
        meeting_date=sarah_m1_date,
        raw_notes=(
            "Initial discovery call with Sarah Johnson from NorthStar Retail. "
            "Sarah requested a complete website redesign for their e-commerce storefront to improve "
            "checkout conversion and modernize the brand look. "
            "She confirmed an approved budget of ₹2,00,000 for the redesign project. "
            "I promised Sarah that I would send a detailed website redesign proposal including scope, "
            "design milestones, and pricing breakdown by Friday. "
            "Sarah promised to share their current Google Analytics bounce-rate report and brand assets "
            "folder before the proposal review. She prefers clean executive bullet-point proposals "
            "rather than long slide decks."
        ),
        summary=(
            "Sarah Johnson requested a full e-commerce website redesign for NorthStar Retail with an "
            "approved budget of ₹2,00,000. You promised to send a detailed redesign proposal by Friday, "
            "while Sarah agreed to share analytics reports and brand assets."
        ),
        topics_json=json.dumps(["Website redesign scope", "Checkout conversion goals", "Project budget (₹2,00,000)", "Proposal expectations"]),
        decisions_json=json.dumps(["Confirmed budget cap of ₹2,00,000 for the website redesign", "Agreed to proceed with a phased proposal review"]),
        user_promises_json=json.dumps([
            {"description": "Send detailed website redesign proposal (scope, milestones, pricing for ₹2,00,000 budget)", "deadline_text": "Friday", "deadline_iso": sarah_proposal_due.isoformat()}
        ]),
        contact_promises_json=json.dumps([
            {"description": "Share current Google Analytics bounce-rate report and brand assets folder", "deadline_text": "Before proposal review", "deadline_iso": _days_ago(6).isoformat()}
        ]),
        deadlines_json=json.dumps([f"Website redesign proposal due Friday ({sarah_proposal_due.isoformat()})"]),
        action_items_json=json.dumps([
            "Draft proposal covering UX redesign, storefront pages, and ₹2,00,000 pricing breakdown",
            "Collect brand guidelines and analytics export from Sarah",
        ]),
        follow_ups_json=json.dumps(["Follow up with Sarah once proposal is sent to schedule design review"]),
        concerns_json=json.dumps(["Strict ₹2,00,000 budget ceiling — avoid unexpected scope creep", "High mobile checkout drop-off rate"]),
        contact_preferences_json=json.dumps(["Prefers concise executive bullet-point proposals over long slide decks", "Likes transparent milestone-based pricing"]),
        ai_status="generated",
        ai_model="demo-seed",
        is_demo=True,
    )

    # Sarah Meeting 2: Mobile optimization & delivery timeline
    sarah_m2_date = _days_ago(3)
    sarah_timeline_due = date.today() + timedelta(days=3)
    sarah_m2 = Meeting(
        contact_id=sarah.id,
        title="Mobile Optimization & Delivery Timeline Follow-up",
        meeting_date=sarah_m2_date,
        raw_notes=(
            "Second meeting with Sarah Johnson. Over 72% of NorthStar Retail traffic comes from mobile "
            "devices, so Sarah explicitly requested strong mobile optimization (Core Web Vitals, fast "
            "checkout, responsive navigation) to be included in the redesign. "
            "She also asked for a concrete week-by-week delivery timeline so her marketing team can "
            "align their festive campaign launch. "
            "Sarah noted she is still waiting to review the redesign proposal from our first meeting. "
            "I promised to prepare a week-by-week delivery timeline covering desktop and mobile optimization "
            "before our next sync."
        ),
        summary=(
            "Sarah Johnson expanded the redesign focus to prioritize mobile optimization (72% mobile traffic) "
            "and requested a week-by-week delivery timeline aligned with her marketing campaign. "
            "The website redesign proposal promised in Meeting 1 is still pending her review."
        ),
        topics_json=json.dumps(["Mobile optimization priority (72% traffic)", "Core Web Vitals & fast checkout", "Week-by-week delivery timeline", "Pending redesign proposal"]),
        decisions_json=json.dumps(["Mobile-first optimization must be integrated into the core redesign scope"]),
        user_promises_json=json.dumps([
            {"description": "Prepare a week-by-week delivery timeline covering desktop and mobile optimization", "deadline_text": "Before next sync", "deadline_iso": sarah_timeline_due.isoformat()}
        ]),
        contact_promises_json=json.dumps([
            {"description": "Confirm target launch date with the marketing team for the festive campaign", "deadline_text": "Next meeting", "deadline_iso": (date.today() + timedelta(days=2)).isoformat()}
        ]),
        deadlines_json=json.dumps([f"Delivery timeline due before next sync ({sarah_timeline_due.isoformat()})"]),
        action_items_json=json.dumps([
            "Finalize and send the overdue ₹2,00,000 website redesign proposal immediately",
            "Add mobile optimization milestones and Core Web Vitals targets to the delivery timeline",
        ]),
        follow_ups_json=json.dumps(["Address pending proposal from Meeting 1 at the start of the next meeting"]),
        concerns_json=json.dumps(["Marketing launch date could slip if timeline and proposal are delayed", "Sarah is waiting on the first meeting's proposal"]),
        contact_preferences_json=json.dumps(["Mobile-first UX mindset", "Needs clear week-by-week milestone dates"]),
        ai_status="generated",
        ai_model="demo-seed",
        is_demo=True,
    )

    # Arjun Meeting 1
    arjun_m1 = Meeting(
        contact_id=arjun.id,
        title="AI Onboarding Pilot Scoping",
        meeting_date=_days_ago(9),
        raw_notes=(
            "Spoke with Arjun Mehta at Deccan FinTech regarding an AI onboarding assistant pilot for "
            "SME borrowers. Pilot budget discussed is ₹4,50,000 for 8 weeks. Arjun requires SOC 2 "
            "security documentation and an API latency benchmark below 800ms before legal review. "
            "I promised to send our security architecture brief by Wednesday. Arjun promised to connect "
            "us with their compliance lead."
        ),
        summary=(
            "Arjun Mehta scoped an 8-week AI onboarding assistant pilot with a ₹4,50,000 budget. "
            "Security documentation and <800ms latency benchmarks are required prior to legal approval."
        ),
        topics_json=json.dumps(["AI onboarding pilot", "Budget ₹4,50,000", "SOC 2 compliance", "API latency SLA"]),
        decisions_json=json.dumps(["8-week pilot duration selected for SME lending flow"]),
        user_promises_json=json.dumps([
            {"description": "Send security architecture brief and latency benchmark report", "deadline_text": "Wednesday", "deadline_iso": _days_ago(4).isoformat()}
        ]),
        contact_promises_json=json.dumps([
            {"description": "Introduce compliance lead for security review", "deadline_text": "This week", "deadline_iso": (date.today() + timedelta(days=2)).isoformat()}
        ]),
        deadlines_json=json.dumps([f"Security architecture brief due {_days_ago(4).isoformat()}"]),
        action_items_json=json.dumps(["Share SOC 2 controls overview and p95 latency metrics"]),
        follow_ups_json=json.dumps(["Schedule joint call with Deccan FinTech compliance lead"]),
        concerns_json=json.dumps(["Legal approval blocked until security doc is reviewed"]),
        contact_preferences_json=json.dumps(["Prefers data-backed benchmarks and concise architecture diagrams"]),
        ai_status="generated",
        ai_model="demo-seed",
        is_demo=True,
    )

    # Priya Meeting 1
    priya_m1 = Meeting(
        contact_id=priya.id,
        title="Clinic Rollout & DPDP Compliance Sync",
        meeting_date=_days_ago(6),
        raw_notes=(
            "Reviewed phase-1 rollout across 5 clinics in Hyderabad with Priya Nair. "
            "Completed initial workflow demo successfully. Priya requested DPDP Act data residency "
            "confirmation showing India region storage. I shared the India-region hosting confirmation "
            "email right after the meeting. Next step is finalizing staff training dates."
        ),
        summary=(
            "Reviewed the 5-clinic Hyderabad rollout with Priya Nair. India-region DPDP data residency "
            "confirmation was completed and delivered; next step is confirming staff training schedule."
        ),
        topics_json=json.dumps(["5-clinic rollout", "DPDP Act compliance", "Staff training"]),
        decisions_json=json.dumps(["Use Mumbai/Hyderabad cloud region for patient data storage"]),
        user_promises_json=json.dumps([
            {"description": "Send DPDP Act India-region data residency confirmation", "deadline_text": "Same day", "deadline_iso": _days_ago(6).isoformat()}
        ]),
        contact_promises_json=json.dumps([
            {"description": "Send preferred staff training slots across 5 clinics", "deadline_text": "Next week", "deadline_iso": (date.today() + timedelta(days=4)).isoformat()}
        ]),
        deadlines_json=json.dumps([f"Training schedule due {date.today() + timedelta(days=4)}"]),
        action_items_json=json.dumps(["Prepare clinic onboarding handbook"]),
        follow_ups_json=json.dumps(["Confirm training dates with clinic managers"]),
        concerns_json=json.dumps(["Minimal clinic downtime during staff training"]),
        contact_preferences_json=json.dumps(["Values written compliance confirmations and checklists"]),
        ai_status="generated",
        ai_model="demo-seed",
        is_demo=True,
    )

    # Vikram Meeting 1
    vikram_m1 = Meeting(
        contact_id=vikram.id,
        title="API Performance & Cost Optimization Review",
        meeting_date=_days_ago(4),
        raw_notes=(
            "Technical deep-dive with Vikram Reddy at Charminar Cloud Labs. Discussed rate-limiting "
            "strategy, caching layer, and monthly cloud cost projection (~₹75,000/month). Vikram wants "
            "a load-test report covering 500 concurrent requests before committing to the annual plan."
        ),
        summary=(
            "Technical review covering API caching, rate limiting, and ₹75,000/month estimated cloud cost. "
            "Vikram requested a 500-concurrency load-test report before annual commitment."
        ),
        topics_json=json.dumps(["API caching", "Rate limiting", "Cloud cost (₹75,000/mo)", "Load testing"]),
        decisions_json=json.dumps(["Evaluate Redis caching before annual plan commitment"]),
        user_promises_json=json.dumps([
            {"description": "Run and share 500-concurrency load-test report", "deadline_text": "In 5 days", "deadline_iso": (date.today() + timedelta(days=1)).isoformat()}
        ]),
        contact_promises_json=json.dumps([]),
        deadlines_json=json.dumps([f"Load-test report due {date.today() + timedelta(days=1)}"]),
        action_items_json=json.dumps(["Execute k6 load test and share p95/p99 graph"]),
        follow_ups_json=json.dumps(["Review load test results with Vikram's SRE team"]),
        concerns_json=json.dumps(["Peak traffic spikes during product launches"]),
        contact_preferences_json=json.dumps(["Prefers raw benchmarks and technical reproducibility"]),
        ai_status="generated",
        ai_model="demo-seed",
        is_demo=True,
    )

    db.add_all([sarah_m1, sarah_m2, arjun_m1, priya_m1, vikram_m1])
    db.commit()

    # Commitments (Promise Tracker)
    commitments = [
        # Sarah Johnson — proposal intentionally PENDING/OVERDUE from Meeting 1!
        Commitment(
            contact_id=sarah.id,
            meeting_id=sarah_m1.id,
            description="Send detailed website redesign proposal (scope, milestones & pricing for ₹2,00,000 budget)",
            owner_type="user",
            owner_name="You",
            deadline=sarah_proposal_due,
            deadline_text="Friday (from Meeting 1)",
            status="pending",  # Dynamically computed as overdue because deadline < today!
            is_demo=True,
        ),
        Commitment(
            contact_id=sarah.id,
            meeting_id=sarah_m1.id,
            description="Share Google Analytics bounce-rate report and brand assets folder",
            owner_type="contact",
            owner_name="Sarah Johnson",
            deadline=_days_ago(6),
            deadline_text="Before proposal review",
            status="completed",
            completed_at=datetime.now(timezone.utc) - timedelta(days=7),
            is_demo=True,
        ),
        Commitment(
            contact_id=sarah.id,
            meeting_id=sarah_m2.id,
            description="Prepare week-by-week delivery timeline covering desktop and mobile optimization",
            owner_type="user",
            owner_name="You",
            deadline=sarah_timeline_due,
            deadline_text="Before next sync",
            status="pending",
            is_demo=True,
        ),
        Commitment(
            contact_id=sarah.id,
            meeting_id=sarah_m2.id,
            description="Confirm marketing team's target festive campaign launch date",
            owner_type="contact",
            owner_name="Sarah Johnson",
            deadline=date.today() + timedelta(days=2),
            deadline_text="Next meeting",
            status="pending",
            is_demo=True,
        ),
        # Arjun
        Commitment(
            contact_id=arjun.id,
            meeting_id=arjun_m1.id,
            description="Send security architecture brief and <800ms latency benchmark report",
            owner_type="user",
            owner_name="You",
            deadline=_days_ago(4),
            deadline_text="Wednesday",
            status="pending",
            is_demo=True,
        ),
        Commitment(
            contact_id=arjun.id,
            meeting_id=arjun_m1.id,
            description="Introduce Deccan FinTech compliance lead for security review",
            owner_type="contact",
            owner_name="Arjun Mehta",
            deadline=date.today() + timedelta(days=2),
            deadline_text="This week",
            status="pending",
            is_demo=True,
        ),
        # Priya (Completed!)
        Commitment(
            contact_id=priya.id,
            meeting_id=priya_m1.id,
            description="Send DPDP Act India-region data residency confirmation",
            owner_type="user",
            owner_name="You",
            deadline=_days_ago(6),
            deadline_text="Same day",
            status="completed",
            completed_at=datetime.now(timezone.utc) - timedelta(days=6),
            is_demo=True,
        ),
        Commitment(
            contact_id=priya.id,
            meeting_id=priya_m1.id,
            description="Send preferred staff training slots across 5 Hyderabad clinics",
            owner_type="contact",
            owner_name="Priya Nair",
            deadline=date.today() + timedelta(days=4),
            deadline_text="Next week",
            status="pending",
            is_demo=True,
        ),
        # Vikram
        Commitment(
            contact_id=vikram.id,
            meeting_id=vikram_m1.id,
            description="Run and share 500-concurrency load-test report",
            owner_type="user",
            owner_name="You",
            deadline=date.today() + timedelta(days=1),
            deadline_text="Tomorrow",
            status="pending",
            is_demo=True,
        ),
    ]
    db.add_all(commitments)

    # Upcoming meetings
    upcoming = [
        UpcomingMeeting(
            contact_id=sarah.id,
            title="Proposal & Mobile Optimization Review",
            scheduled_for=_days_from_now(1, 11),
            agenda_notes="Review ₹2,00,000 redesign proposal, mobile-first Core Web Vitals plan, and week-by-week timeline.",
            is_demo=True,
        ),
        UpcomingMeeting(
            contact_id=arjun.id,
            title="Security Review & Pilot Kickoff Alignment",
            scheduled_for=_days_from_now(2, 15),
            agenda_notes="Walk through security architecture brief and align compliance lead timeline.",
            is_demo=True,
        ),
        UpcomingMeeting(
            contact_id=vikram.id,
            title="Load-Test Benchmarks & Annual Plan Check-in",
            scheduled_for=_days_from_now(3, 16),
            agenda_notes="Inspect 500-concurrency results and confirm caching SLA.",
            is_demo=True,
        ),
    ]
    db.add_all(upcoming)
    db.commit()

    # Sync (or honestly queue) every demo meeting into Hindsight
    contact_map = {c.id: c for c in (sarah, arjun, priya, vikram)}
    meetings_list = [sarah_m1, sarah_m2, arjun_m1, priya_m1, vikram_m1]
    synced_count = 0
    queued_count = 0

    for m in meetings_list:
        contact = contact_map[m.contact_id]
        bank_id = contact.hindsight_bank_id
        doc_id = f"meeting-{m.id}"
        event_ts = datetime.combine(m.meeting_date, time(10, 0), tzinfo=timezone.utc)
        mem_content = build_meeting_memory_document(contact, m)

        res = hs.retain(
            bank_id=bank_id,
            content=mem_content,
            context=f"Meeting: {m.title} ({m.meeting_date.isoformat()})",
            timestamp=event_ts,
            document_id=doc_id,
            tags=["meeting", f"contact:{contact.id}", f"meeting:{m.id}"],
            metadata={
                "contact_id": str(contact.id),
                "contact_name": contact.name,
                "meeting_id": str(m.id),
                "meeting_title": m.title,
            },
            bank_name=f"MeetingMind — {contact.name}",
        )
        m.hindsight_sync_status = res["sync_status"]
        m.hindsight_document_id = doc_id
        m.hindsight_error = res.get("error")
        if res["synced"]:
            m.hindsight_synced_at = datetime.now(timezone.utc)
            synced_count += 1
        else:
            queued_count += 1

        db.add(
            MemoryAuditLog(
                contact_id=contact.id,
                meeting_id=m.id,
                bank_id=bank_id,
                document_id=doc_id,
                memory_category="interaction",
                content=mem_content,
                context=f"Meeting: {m.title} ({m.meeting_date.isoformat()})",
                event_timestamp=event_ts,
                sync_status=res["sync_status"],
                hindsight_error=res.get("error"),
                synced_at=datetime.now(timezone.utc) if res["synced"] else None,
            )
        )

    db.commit()
    return {
        "seeded": True,
        "contacts": 4,
        "meetings": len(meetings_list),
        "commitments": len(commitments),
        "hindsight_synced": synced_count,
        "hindsight_queued": queued_count,
        "message": (
            f"Demo data loaded with {synced_count} memories synced to Hindsight."
            if synced_count > 0
            else f"Demo data loaded. {queued_count} memories are queued for Hindsight sync once configured."
        ),
    }
