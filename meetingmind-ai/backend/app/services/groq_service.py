"""Groq LLM service for structured extraction, meeting briefs, Q&A, and emails.

Never fabricates AI output when GROQ_API_KEY is missing or the API fails.
Instead, raises or returns explicit status metadata so the UI stays honest.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from groq import Groq

from ..config import get_settings


def _extract_json(raw: str) -> Dict[str, Any]:
    """Parse JSON safely from an LLM response (handles optional markdown fences)."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        return {"result": parsed}
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if match:
            return json.loads(match.group(0))
        raise


class GroqService:
    """Thin, honest wrapper around the official Groq Python SDK."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.is_groq_configured

    @property
    def model(self) -> str:
        return self.settings.groq_model

    def _client(self) -> Groq:
        if not self.is_configured:
            raise RuntimeError(
                "GROQ_API_KEY is not configured. Add it in backend/.env or Settings to enable Groq AI."
            )
        return Groq(api_key=self.settings.groq_api_key, timeout=45.0)

    def _chat_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> Dict[str, Any]:
        client = self._client()
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        return _extract_json(content)

    def _chat_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.35) -> str:
        client = self._client()
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
        )
        return (response.choices[0].message.content or "").strip()

    def health_check(self) -> Dict[str, Any]:
        if not self.is_configured:
            return {
                "status": "not_configured",
                "configured": False,
                "model": self.model,
                "message": "GROQ_API_KEY is not set. Add it in backend/.env or Settings.",
            }
        try:
            client = self._client()
            client.models.list()
            return {
                "status": "connected",
                "configured": True,
                "model": self.model,
                "message": f"Connected to Groq API ({self.model}).",
            }
        except Exception as exc:
            msg = str(exc)
            status = "auth_error" if ("401" in msg or "invalid" in msg.lower() or "api key" in msg.lower()) else "unreachable"
            return {
                "status": status,
                "configured": True,
                "model": self.model,
                "message": f"Groq check failed: {msg}",
            }

    def extract_meeting_intelligence(
        self,
        contact_name: str,
        contact_company: Optional[str],
        meeting_title: str,
        meeting_date: str,
        raw_notes: str,
    ) -> Dict[str, Any]:
        system_prompt = (
            "You are MeetingMind AI's structured meeting analyst. Extract ONLY facts explicitly "
            "supported by the provided meeting notes. Never invent commitments, dates, or budgets. "
            "If a deadline is a relative phrase (like 'Friday'), preserve it in deadline_text and "
            "compute an ISO date YYYY-MM-DD in deadline_iso relative to the meeting_date when clear; "
            "otherwise use null. Return valid JSON only."
        )
        user_prompt = f"""Analyze this meeting and return a JSON object with this exact schema:
{{
  "summary": "2-4 sentence factual summary capturing requirements, budgets, decisions, and outcomes.",
  "topics": ["topic 1", "topic 2"],
  "decisions": ["confirmed decision 1"],
  "user_promises": [
    {{"description": "what the user promised to do", "deadline_text": "e.g. Friday or null", "deadline_iso": "YYYY-MM-DD or null"}}
  ],
  "contact_promises": [
    {{"description": "what the contact promised to do", "deadline_text": "e.g. Monday or null", "deadline_iso": "YYYY-MM-DD or null"}}
  ],
  "deadlines": ["concise deadline statement"],
  "action_items": ["action item"],
  "follow_ups": ["follow-up requirement"],
  "concerns": ["risk, blocker, or concern raised"],
  "contact_preferences": ["explicit preference, communication style, budget constraint, or working requirement"]
}}

Contact: {contact_name} ({contact_company or 'Independent'})
Meeting Title: {meeting_title}
Meeting Date: {meeting_date}
Meeting Notes:
\"\"\"
{raw_notes}
\"\"\""""
        return self._chat_json(system_prompt, user_prompt, temperature=0.1)

    def generate_preparation_brief(
        self,
        contact: Dict[str, Any],
        hindsight_memories: List[Dict[str, Any]],
        hindsight_reflection: Optional[str],
        commitments: List[Dict[str, Any]],
        meetings: List[Dict[str, Any]],
        preferences: Dict[str, Any],
        upcoming_title: Optional[str] = None,
        upcoming_notes: Optional[str] = None,
        has_memory: bool = True,
    ) -> Dict[str, Any]:
        if has_memory:
            memory_block = (
                "HINDSIGHT RECALLED MEMORIES (Long-term memory):\n"
                + (
                    "\n".join(
                        f"- [{m.get('type', 'memory')}] {m.get('text', '')}"
                        for m in hindsight_memories
                    )
                    or "- No memories returned from Hindsight."
                )
            )
            if hindsight_reflection:
                memory_block += f"\n\nHINDSIGHT REFLECTION SYNTHESIS:\n{hindsight_reflection}"
            meetings_block = "PREVIOUS MEETINGS (Structured SQLite records):\n" + (
                "\n".join(
                    f"- {m['meeting_date']} | {m['title']}: {m.get('summary') or m.get('raw_notes', '')[:300]}"
                    for m in meetings
                )
                or "- None."
            )
            commitments_block = "TRACKED COMMITMENTS (Structured SQLite records):\n" + (
                "\n".join(
                    f"- [{c['computed_status'].upper()}] Owner: {c['owner_name']} ({c['owner_type']}) — {c['description']} (Due: {c.get('deadline') or c.get('deadline_text') or 'unspecified'})"
                    for c in commitments
                )
                or "- None."
            )
        else:
            memory_block = "NO HISTORICAL MEMORY AVAILABLE (Baseline agent without Hindsight)."
            meetings_block = "NO PREVIOUS MEETINGS PROVIDED."
            commitments_block = "NO COMMITMENTS PROVIDED."

        pref_block = (
            f"USER PREPARATION PREFERENCES:\n"
            f"- Summary length: {preferences.get('summary_length', 'detailed')}\n"
            f"- Tone: {preferences.get('tone', 'professional')}\n"
            f"- Format style: {preferences.get('format_style', 'bullet_points')}\n"
            f"- Primary focus: {preferences.get('focus_area', 'action_items')}\n"
            f"- Preferred agenda structure: {preferences.get('agenda_structure', '')}\n"
            f"- Custom instructions: {preferences.get('custom_instructions', '')}\n"
            f"- Learned preference notes: {', '.join(preferences.get('learned_notes', [])) or 'None yet'}"
        )

        system_prompt = (
            "You are MeetingMind AI, an executive meeting preparation agent. "
            "Follow the user's preparation preferences strictly. "
            "CRITICAL GROUNDING RULE: Never fabricate facts, budgets, dates, or promises. "
            "When historical memory is provided, clearly ground past facts in what is stated. "
            "When NO historical memory is provided, explicitly state that you do not know the "
            "contact's prior requirements, past promises, or overdue follow-ups. Return valid JSON only."
        )
        user_prompt = f"""Prepare a meeting brief JSON object with this exact schema:
{{
  "contact_overview": "string",
  "last_discussion": "string",
  "previous_meeting_summaries": ["string (confirmed fact)"],
  "promises_made": {{
    "by_user": [{{"text": "string", "deadline": "string or null", "status": "pending|overdue|completed"}}],
    "by_contact": [{{"text": "string", "deadline": "string or null", "status": "pending|overdue|completed"}}]
  }},
  "missed_follow_ups": ["string"],
  "pending_commitments": [{{"text": "string", "owner": "string", "deadline": "string or null", "status": "pending|overdue"}}],
  "important_concerns": ["string"],
  "suggested_discussion_points": ["string (AI suggestion)"],
  "questions_to_ask": ["string (AI suggestion)"],
  "recommended_agenda": ["string"],
  "suggested_next_actions": ["string (AI suggestion)"]
}}

CONTACT:
Name: {contact['name']}
Company: {contact.get('company') or 'N/A'}
Role: {contact.get('designation') or 'N/A'}
Email: {contact.get('email') or 'N/A'}
Upcoming Meeting: {upcoming_title or 'Upcoming Check-in'}
Upcoming Notes: {upcoming_notes or 'None'}

{memory_block}

{meetings_block}

{commitments_block}

{pref_block}"""
        return self._chat_json(system_prompt, user_prompt, temperature=0.25)

    def answer_memory_question(
        self,
        contact_name: str,
        question: str,
        hindsight_memories: List[Dict[str, Any]],
        hindsight_reflection: Optional[str],
        with_memory: bool = True,
    ) -> Dict[str, Any]:
        if with_memory:
            context = "\n".join(
                f"- [{m.get('type', 'fact')}] {m.get('text', '')}"
                for m in hindsight_memories
            ) or "No matching memories found in Hindsight."
            if hindsight_reflection:
                context += f"\n\nHindsight Reflection:\n{hindsight_reflection}"
            system_prompt = (
                "Answer the user's question ONLY using the provided Hindsight memories. "
                "Do not invent facts. Separate confirmed facts from any brief suggestion. "
                "Return JSON: {\"answer\": \"...\", \"confirmed_facts\": [\"...\"], \"suggestions\": [\"...\"], \"confidence\": \"high|medium|low\"}"
            )
            user_prompt = f"Contact: {contact_name}\nQuestion: {question}\n\nHindsight Memories:\n{context}"
        else:
            system_prompt = (
                "You are a stateless assistant with NO access to past meeting memory or Hindsight. "
                "Be honest that you cannot recall what happened or what was promised in past meetings. "
                "Return JSON: {\"answer\": \"...\", \"confirmed_facts\": [], \"suggestions\": [\"...\"], \"confidence\": \"none\"}"
            )
            user_prompt = f"Contact: {contact_name}\nQuestion: {question}\n\nMemory Context: NONE."
        return self._chat_json(system_prompt, user_prompt, temperature=0.15)

    def generate_follow_up_email(
        self,
        contact: Dict[str, Any],
        meeting: Optional[Dict[str, Any]],
        commitments: List[Dict[str, Any]],
        hindsight_memories: List[Dict[str, Any]],
        tone: str,
        extra_context: Optional[str] = None,
    ) -> Dict[str, Any]:
        system_prompt = (
            f"You write crisp, natural, {tone} post-meeting follow-up emails grounded strictly "
            "in provided meeting facts, unresolved commitments, and contact preferences. "
            "Never invent numbers or promises. Return valid JSON: {\"subject\": \"...\", \"body\": \"...\"}"
        )
        meeting_txt = (
            f"Meeting: {meeting['title']} ({meeting['meeting_date']})\n"
            f"Summary: {meeting.get('summary') or meeting.get('raw_notes', '')[:600]}\n"
            f"Decisions: {', '.join(meeting.get('decisions', [])) or 'None'}\n"
            f"Preferences: {', '.join(meeting.get('contact_preferences', [])) or 'None'}"
            if meeting
            else "No single meeting selected — write a check-in email referencing prior discussions."
        )
        commit_txt = "\n".join(
            f"- [{c['computed_status'].upper()}] {c['owner_name']}: {c['description']} (Due: {c.get('deadline') or c.get('deadline_text') or 'TBD'})"
            for c in commitments
        ) or "- None."
        mem_txt = "\n".join(f"- {m.get('text', '')}" for m in hindsight_memories[:12]) or "- No Hindsight memories retrieved."

        user_prompt = f"""Write a follow-up email to {contact['name']} ({contact.get('designation') or ''} at {contact.get('company') or 'their company'}).
Tone: {tone}
Extra context from user: {extra_context or 'None'}

{meeting_txt}

Unresolved/Relevant Commitments:
{commit_txt}

Relevant Hindsight Memories:
{mem_txt}"""
        return self._chat_json(system_prompt, user_prompt, temperature=0.35)

    def summarize_preference_feedback(self, feedback: str) -> Dict[str, Any]:
        system_prompt = (
            "Extract a concise reusable meeting-preparation preference rule from the user's feedback "
            "and optionally map it to structured preference fields. Return valid JSON only: "
            "{\"learned_rule\": \"...\", \"summary_length\": \"concise|balanced|detailed|null\", "
            "\"tone\": \"formal|professional|conversational|null\", "
            "\"format_style\": \"bullet_points|executive_memo|structured_sections|null\", "
            "\"focus_area\": \"action_items|relationships|commitments|strategic|null\"}"
        )
        return self._chat_json(system_prompt, f"User feedback: {feedback}", temperature=0.1)

    def generate_dashboard_insights(self, stats: Dict[str, Any], overdue: List[Dict[str, Any]], upcoming: List[Dict[str, Any]]) -> List[str]:
        system_prompt = (
            "Generate 3 crisp, actionable meeting-prep insights based strictly on the provided stats. "
            "Return JSON: {\"insights\": [\"...\", \"...\", \"...\"]}"
        )
        user_prompt = json.dumps({"stats": stats, "overdue": overdue[:5], "upcoming": upcoming[:5]})
        data = self._chat_json(system_prompt, user_prompt, temperature=0.25)
        insights = data.get("insights", [])
        return [str(x) for x in insights[:4]] if isinstance(insights, list) else []
