"""Generate polished PDF exports for MeetingMind AI preparation briefs."""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BRAND_BLUE = colors.HexColor("#2563EB")
BRAND_VIOLET = colors.HexColor("#6D28D9")
SLATE_900 = colors.HexColor("#0F172A")
SLATE_600 = colors.HexColor("#475569")
SLATE_200 = colors.HexColor("#E2E8F0")
BG_LIGHT = colors.HexColor("#F8FAFC")
AMBER_BG = colors.HexColor("#FEF3C7")
AMBER_TEXT = colors.HexColor("#92400E")


def _safe(text: Any) -> str:
    return escape(str(text or "")).replace("\n", "<br/>")


def _bullet_section(
    story: List[Any],
    title: str,
    items: List[Any],
    heading_style: ParagraphStyle,
    body_style: ParagraphStyle,
    empty_text: str = "None recorded.",
) -> None:
    story.append(Paragraph(title, heading_style))
    if not items:
        story.append(Paragraph(f"<i>{_safe(empty_text)}</i>", body_style))
        story.append(Spacer(1, 3 * mm))
        return

    list_items = []
    for item in items:
        if isinstance(item, dict):
            label = item.get("text") or item.get("description") or item.get("title") or str(item)
            meta_parts = []
            if item.get("owner"):
                meta_parts.append(f"Owner: {item['owner']}")
            if item.get("deadline"):
                meta_parts.append(f"Due: {item['deadline']}")
            if item.get("status"):
                meta_parts.append(f"Status: {item['status']}")
            line = f"<b>{_safe(label)}</b>" if meta_parts else _safe(label)
            if meta_parts:
                line += f" <font color='#475569'>({_safe(' | '.join(meta_parts))})</font>"
        else:
            line = _safe(item)
        list_items.append(ListItem(Paragraph(line, body_style), leftIndent=12))

    story.append(ListFlowable(list_items, bulletType="bullet", start="•", leftIndent=12))
    story.append(Spacer(1, 3.5 * mm))


def build_brief_pdf(contact_name: str, contact_company: str | None, brief: Dict[str, Any], meta: Dict[str, Any]) -> bytes:
    """Render a meeting preparation brief dictionary into PDF bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        title=f"Meeting Brief - {contact_name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MMTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=SLATE_900,
        spaceAfter=2,
        leading=24,
    )
    brand_style = ParagraphStyle(
        "MMBrand",
        parent=styles["Normal"],
        fontSize=9,
        textColor=BRAND_BLUE,
        spaceAfter=6,
        leading=12,
    )
    subtitle_style = ParagraphStyle(
        "MMSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=SLATE_600,
        spaceAfter=8,
    )
    heading_style = ParagraphStyle(
        "MMHeading",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=BRAND_BLUE,
        spaceBefore=6,
        spaceAfter=4,
        leading=16,
    )
    body_style = ParagraphStyle(
        "MMBody",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=SLATE_900,
        leading=13.5,
        spaceAfter=2,
    )
    alert_style = ParagraphStyle(
        "MMAlert",
        parent=styles["Normal"],
        fontSize=9,
        textColor=AMBER_TEXT,
        leading=13,
    )

    story: List[Any] = []
    story.append(Paragraph("MEETINGMIND AI • INTELLIGENT MEETING PREPARATION BRIEF", brand_style))
    story.append(Paragraph(f"Prep Brief: {_safe(contact_name)}", title_style))
    company_line = f"{contact_company} • " if contact_company else ""
    generated_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
    story.append(
        Paragraph(
            _safe(f"{company_line}Generated {generated_at} • Memory Source: {meta.get('memory_source', 'unknown').upper()}"),
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=BRAND_BLUE, spaceAfter=8))

    # Alert banner for memory provenance
    provenance_text = (
        f"<b>Provenance Notice:</b> Facts from Hindsight memories retrieved: {meta.get('memories_used_count', 0)}. "
        f"AI Model: {meta.get('ai_model') or 'Unavailable'}. "
        f"Confirmed historical facts and AI-generated suggestions are clearly separated below."
    )
    alert_tbl = Table([[Paragraph(provenance_text, alert_style)]], colWidths=[doc.width])
    alert_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#FCD34D")),
            ]
        )
    )
    story.append(alert_tbl)
    story.append(Spacer(1, 5 * mm))

    # Contact overview & last discussion
    story.append(Paragraph("1. Contact Overview", heading_style))
    story.append(Paragraph(_safe(brief.get("contact_overview") or "No overview available."), body_style))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("2. Last Discussion", heading_style))
    story.append(Paragraph(_safe(brief.get("last_discussion") or "No previous discussion recorded."), body_style))
    story.append(Spacer(1, 3 * mm))

    _bullet_section(
        story, "3. Previous Meeting Summaries (Confirmed Facts)",
        brief.get("previous_meeting_summaries", []), heading_style, body_style
    )

    promises = brief.get("promises_made", {})
    if isinstance(promises, dict):
        _bullet_section(
            story, "4A. Promises Made by You",
            promises.get("by_user", []), heading_style, body_style
        )
        _bullet_section(
            story, "4B. Promises Made by Contact",
            promises.get("by_contact", []), heading_style, body_style
        )
    else:
        _bullet_section(story, "4. Promises Made by Both Parties", list(promises or []), heading_style, body_style)

    _bullet_section(story, "5. Missed / Overdue Follow-ups", brief.get("missed_follow_ups", []), heading_style, body_style)
    _bullet_section(story, "6. Pending Commitments", brief.get("pending_commitments", []), heading_style, body_style)
    _bullet_section(story, "7. Important Concerns & Constraints", brief.get("important_concerns", []), heading_style, body_style)
    _bullet_section(story, "8. Suggested Discussion Points (AI Suggestion)", brief.get("suggested_discussion_points", []), heading_style, body_style)
    _bullet_section(story, "9. Questions to Ask (AI Suggestion)", brief.get("questions_to_ask", []), heading_style, body_style)
    _bullet_section(story, "10. Recommended Meeting Agenda", brief.get("recommended_agenda", []), heading_style, body_style)
    _bullet_section(story, "11. Suggested Next Actions", brief.get("suggested_next_actions", []), heading_style, body_style)

    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=0.6, color=SLATE_200, spaceAfter=4))
    footer_style = ParagraphStyle("MMFooter", parent=styles["Normal"], fontSize=8, textColor=SLATE_600)
    story.append(
        Paragraph(
            "MeetingMind AI — \"Every Conversation Remembered. Every Commitment Tracked. Every Meeting Prepared.\"",
            footer_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
