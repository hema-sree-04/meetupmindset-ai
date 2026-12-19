"""Genuine Hindsight long-term memory integration via the official hindsight-client SDK.

Uses Hindsight (https://hindsight.vectorize.io/) for:
- Per-contact memory banks (`create_bank`)
- Long-term memory storage (`retain`)
- Multi-strategy semantic/keyword/graph/temporal retrieval (`recall`)
- Synthesis & reasoning over accumulated memories (`reflect`)
- Inspecting stored memory units (`list_memories`)

Never fabricates memory or reports success if Hindsight is unavailable or unconfigured.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from hindsight_client import Hindsight

from ..config import get_settings


def _to_plain(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [_to_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_plain(v) for k, v in value.items()}
    return str(value)


def _format_memory_item(item: Any) -> Dict[str, Any]:
    raw = _to_plain(item)
    if not isinstance(raw, dict):
        return {"text": str(raw), "type": "memory", "source": "hindsight"}
    return {
        "id": raw.get("id") or raw.get("unit_id"),
        "text": raw.get("text") or raw.get("content") or "",
        "type": raw.get("type") or raw.get("fact_type") or "fact",
        "context": raw.get("context"),
        "occurred_start": raw.get("occurred_start") or raw.get("mentioned_at") or raw.get("created_at"),
        "occurred_end": raw.get("occurred_end"),
        "document_id": raw.get("document_id"),
        "tags": raw.get("tags") or [],
        "metadata": raw.get("metadata") or {},
        "source": "hindsight",
    }


def _classify_error(exc: Exception) -> str:
    msg = str(exc).lower()
    if any(tok in msg for tok in ("401", "403", "unauthorized", "forbidden", "invalid api key")):
        return "auth_error"
    return "unreachable"


class HindsightService:
    """Honest wrapper over the official `hindsight-client` Python SDK (v1.3+)."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.is_hindsight_configured

    @property
    def base_url(self) -> str:
        return self.settings.hindsight_api_url

    def _client(self) -> Hindsight:
        if not self.is_configured:
            raise RuntimeError(
                "Hindsight is not configured. Set HINDSIGHT_API_KEY (for Hindsight Cloud) "
                "or point HINDSIGHT_API_URL to a running self-hosted Hindsight server "
                "(e.g. http://localhost:8888)."
            )
        api_key = self.settings.hindsight_api_key or None
        return Hindsight(
            base_url=self.settings.hindsight_api_url,
            api_key=api_key,
            timeout=self.settings.hindsight_timeout,
            max_attempts=2,
        )

    def health_check(self) -> Dict[str, Any]:
        """Probe Hindsight honestly without exposing API keys."""
        if not self.is_configured:
            return {
                "status": "not_configured",
                "configured": False,
                "url": self.base_url,
                "is_local": self.settings.is_hindsight_local,
                "bank_prefix": self.settings.hindsight_bank_prefix,
                "latency_ms": None,
                "message": (
                    "HINDSIGHT_API_KEY is not set for Hindsight Cloud. "
                    "Add your key in backend/.env or run Hindsight locally on http://localhost:8888."
                ),
            }

        client = self._client()
        start = time.perf_counter()
        try:
            version_info = client.get_version()
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            return {
                "status": "connected",
                "configured": True,
                "url": self.base_url,
                "is_local": self.settings.is_hindsight_local,
                "bank_prefix": self.settings.hindsight_bank_prefix,
                "version": _to_plain(version_info),
                "latency_ms": latency_ms,
                "message": f"Connected to Hindsight at {self.base_url} ({latency_ms} ms).",
            }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            return {
                "status": _classify_error(exc),
                "configured": True,
                "url": self.base_url,
                "is_local": self.settings.is_hindsight_local,
                "bank_prefix": self.settings.hindsight_bank_prefix,
                "latency_ms": latency_ms,
                "message": f"Could not reach Hindsight at {self.base_url}: {exc}",
            }
        finally:
            try:
                client.close()
            except Exception:
                pass

    def ensure_bank(self, bank_id: str, name: str, background: str = "") -> Dict[str, Any]:
        """Create/configure an isolated Hindsight memory bank for a contact or preferences."""
        if not self.is_configured:
            return {"ok": False, "status": "not_configured", "error": "Hindsight is not configured."}
        client = self._client()
        try:
            profile = client.create_bank(
                bank_id=bank_id,
                name=name,
                mission=(
                    "Act as MeetingMind AI's persistent memory bank. Accurately remember meetings, "
                    "requirements, budgets, decisions, promises by both parties, deadlines, missed "
                    "follow-ups, and preferences without inventing facts."
                ),
                background=background or f"Memory bank for {name} managed by MeetingMind AI.",
                enable_observations=True,
                enable_text_search=True,
                enable_temporal_retrieval=True,
                enable_graph_retrieval=True,
            )
            return {"ok": True, "status": "connected", "bank_id": bank_id, "profile": _to_plain(profile)}
        except Exception as exc:
            # Bank may already exist — treat conflict gracefully only if clear
            msg = str(exc)
            if "already exists" in msg.lower() or "409" in msg:
                return {"ok": True, "status": "connected", "bank_id": bank_id, "note": "Bank already exists."}
            return {"ok": False, "status": _classify_error(exc), "error": msg}
        finally:
            try:
                client.close()
            except Exception:
                pass

    def retain(
        self,
        bank_id: str,
        content: str,
        context: Optional[str] = None,
        timestamp: Optional[datetime] = None,
        document_id: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
        tags: Optional[List[str]] = None,
        bank_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Store content into a Hindsight memory bank. Returns honest sync status."""
        if not self.is_configured:
            return {
                "synced": False,
                "sync_status": "pending_sync",
                "provider": "hindsight",
                "bank_id": bank_id,
                "error": (
                    "Hindsight is not configured. Entry saved in sync queue so you can sync once "
                    "HINDSIGHT_API_KEY or a local Hindsight server is connected."
                ),
            }

        # Ensure bank exists first (best-effort)
        if bank_name:
            self.ensure_bank(bank_id, bank_name)

        client = self._client()
        try:
            ts = timestamp or datetime.now(timezone.utc)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            str_meta = {str(k): str(v) for k, v in (metadata or {}).items() if v is not None}
            resp = client.retain(
                bank_id=bank_id,
                content=content,
                timestamp=ts,
                context=context or "meeting interaction",
                document_id=document_id,
                metadata=str_meta or None,
                tags=tags or None,
            )
            return {
                "synced": True,
                "sync_status": "synced",
                "provider": "hindsight",
                "bank_id": bank_id,
                "document_id": document_id,
                "response": _to_plain(resp),
                "error": None,
            }
        except Exception as exc:
            return {
                "synced": False,
                "sync_status": "failed",
                "provider": "hindsight",
                "bank_id": bank_id,
                "document_id": document_id,
                "error": f"Hindsight retain failed: {exc}",
            }
        finally:
            try:
                client.close()
            except Exception:
                pass

    def recall(
        self,
        bank_id: str,
        query: str,
        max_tokens: int = 2048,
        budget: str = "mid",
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Recall relevant memories from Hindsight using multi-strategy TEMPR search."""
        if not self.is_configured:
            return {
                "available": False,
                "status": "not_configured",
                "source": "unavailable",
                "bank_id": bank_id,
                "results": [],
                "error": "Hindsight is not configured. No remote memories could be retrieved.",
            }

        client = self._client()
        try:
            resp = client.recall(
                bank_id=bank_id,
                query=query,
                max_tokens=max_tokens,
                budget=budget,
                include_entities=True,
                tags=tags or None,
            )
            raw_results = getattr(resp, "results", None) or []
            memories = [_format_memory_item(item) for item in raw_results]
            return {
                "available": True,
                "status": "connected",
                "source": "hindsight",
                "bank_id": bank_id,
                "query": query,
                "results": memories,
                "count": len(memories),
                "error": None,
            }
        except Exception as exc:
            return {
                "available": False,
                "status": _classify_error(exc),
                "source": "unavailable",
                "bank_id": bank_id,
                "query": query,
                "results": [],
                "count": 0,
                "error": f"Hindsight recall failed: {exc}",
            }
        finally:
            try:
                client.close()
            except Exception:
                pass

    def reflect(
        self,
        bank_id: str,
        query: str,
        budget: str = "low",
        context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Synthesize reasoning over accumulated memories in Hindsight."""
        if not self.is_configured:
            return {
                "available": False,
                "status": "not_configured",
                "source": "unavailable",
                "bank_id": bank_id,
                "text": None,
                "facts": [],
                "error": "Hindsight is not configured.",
            }

        client = self._client()
        try:
            resp = client.reflect(
                bank_id=bank_id,
                query=query,
                budget=budget,
                context=context,
                include_facts=True,
            )
            raw = _to_plain(resp)
            text = ""
            facts: List[Dict[str, Any]] = []
            if isinstance(raw, dict):
                text = raw.get("text") or raw.get("response") or raw.get("answer") or ""
                based_on = raw.get("based_on") or raw.get("facts") or []
                if isinstance(based_on, dict):
                    for vals in based_on.values():
                        if isinstance(vals, list):
                            facts.extend(_format_memory_item(v) for v in vals)
                elif isinstance(based_on, list):
                    facts = [_format_memory_item(v) for v in based_on]
            else:
                text = str(raw)
            return {
                "available": True,
                "status": "connected",
                "source": "hindsight",
                "bank_id": bank_id,
                "text": text,
                "facts": facts,
                "error": None,
            }
        except Exception as exc:
            return {
                "available": False,
                "status": _classify_error(exc),
                "source": "unavailable",
                "bank_id": bank_id,
                "text": None,
                "facts": [],
                "error": f"Hindsight reflect failed: {exc}",
            }
        finally:
            try:
                client.close()
            except Exception:
                pass

    def list_memories(self, bank_id: str, limit: int = 100) -> Dict[str, Any]:
        """List stored memory units directly from Hindsight."""
        if not self.is_configured:
            return {
                "available": False,
                "status": "not_configured",
                "source": "unavailable",
                "bank_id": bank_id,
                "items": [],
                "error": "Hindsight is not configured.",
            }

        client = self._client()
        try:
            resp = client.list_memories(bank_id=bank_id, limit=limit)
            raw_items = getattr(resp, "items", None) or getattr(resp, "memories", None) or []
            items = [_format_memory_item(item) for item in raw_items]
            return {
                "available": True,
                "status": "connected",
                "source": "hindsight",
                "bank_id": bank_id,
                "items": items,
                "count": len(items),
                "error": None,
            }
        except Exception as exc:
            return {
                "available": False,
                "status": _classify_error(exc),
                "source": "unavailable",
                "bank_id": bank_id,
                "items": [],
                "count": 0,
                "error": f"Hindsight list_memories failed: {exc}",
            }
        finally:
            try:
                client.close()
            except Exception:
                pass
