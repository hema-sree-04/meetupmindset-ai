"""End-to-end verification script for MeetingMind AI backend & Sarah Johnson demo scenario."""
from __future__ import annotations

import io
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def run_tests() -> None:
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        print("[OK] /api/health:", r.json())

        # 2. Dashboard
        r = client.get("/api/dashboard")
        assert r.status_code == 200, r.text
        dash = r.json()
        print("[OK] /api/dashboard stats:", dash["stats"])
        assert dash["stats"]["total_contacts"] >= 4
        assert dash["stats"]["total_meetings"] >= 5
        assert dash["stats"]["overdue_follow_ups"] >= 1
        sarah_id = dash["sarah_demo_contact_id"]
        assert sarah_id is not None, "Sarah Johnson demo contact missing!"

        # 3. Contacts CRUD + Sarah profile
        r = client.get(f"/api/contacts/{sarah_id}")
        assert r.status_code == 200, r.text
        sarah = r.json()
        print(f"[OK] Sarah profile: bank={sarah['hindsight_bank_id']}, meetings={len(sarah['meetings'])}, commitments={len(sarah['commitments'])}")
        assert len(sarah["meetings"]) >= 2
        assert any(c["computed_status"] == "overdue" for c in sarah["commitments"]), "Sarah's proposal commitment should be overdue!"

        # 4. Create, update, delete contact round-trip
        r = client.post("/api/contacts", json={"name": "Smoke Test Contact", "email": "smoke@test.in", "company": "Test Co"})
        assert r.status_code == 201, r.text
        tmp_id = r.json()["id"]
        r = client.put(f"/api/contacts/{tmp_id}", json={"designation": "Director"})
        assert r.status_code == 200 and r.json()["designation"] == "Director"

        # 5. Meeting TXT upload
        txt_bytes = b"Discussed Q3 launch plan. Promised to send pricing sheet by next Tuesday. Budget cap is 50000 INR."
        r = client.post(
            "/api/meetings/upload",
            data={"contact_id": str(tmp_id), "title": "Smoke Test Upload", "meeting_date": "2026-12-18", "auto_process": "true"},
            files={"file": ("notes.txt", io.BytesIO(txt_bytes), "text/plain")},
        )
        assert r.status_code == 201, r.text
        print("[OK] /api/meetings/upload hindsight status:", r.json()["hindsight"]["sync_status"])

        # Delete smoke test contact (cascades meeting)
        r = client.delete(f"/api/contacts/{tmp_id}")
        assert r.status_code == 200
        print("[OK] Contact CRUD + Upload + Delete round-trip")

        # 6. Promise tracker
        r = client.get("/api/commitments?status=overdue")
        assert r.status_code == 200
        overdue = r.json()
        print("[OK] /api/commitments?status=overdue count:", overdue["counts"]["overdue"])
        assert overdue["counts"]["overdue"] >= 1

        # 7. Prepare for Meeting (Sarah Johnson) + PDF Export
        r = client.post("/api/prepare", json={"contact_id": sarah_id, "upcoming_title": "Proposal & Mobile Optimization Review", "compare_without_memory": True})
        assert r.status_code == 200, r.text
        prep = r.json()
        brief_id = prep["brief_id"]
        print(f"[OK] /api/prepare brief_id={brief_id}, memory_source={prep['provenance']['memory_source']}, ai_status={prep['provenance']['ai_status']}")
        assert prep["no_memory_comparison"] is not None
        assert len(prep["brief"]["pending_commitments"]) >= 1

        r = client.get(f"/api/prepare/{brief_id}/pdf")
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        assert r.content.startswith(b"%PDF")
        print(f"[OK] /api/prepare/{brief_id}/pdf bytes={len(r.content)}")

        # 8. Memory Explorer overview + Sarah Q&A demo (honest status check!)
        r = client.get(f"/api/memories/overview?contact_id={sarah_id}")
        assert r.status_code == 200, r.text
        ov = r.json()
        print(f"[OK] /api/memories/overview hindsight_status={ov['hindsight_health']['status']}, counts={ov['counts']}")

        r = client.post("/api/memories/ask", json={"contact_id": sarah_id, "question": "What did I promise Sarah during our first meeting?"})
        assert r.status_code == 200, r.text
        qa = r.json()
        print(f"[OK] /api/memories/ask hindsight_available={qa['hindsight_available']}, source={qa['with_hindsight']['source']}")

        # 9. Smart follow-up email
        r = client.post("/api/emails/follow-up", json={"contact_id": sarah_id})
        assert r.status_code == 200, r.text
        em = r.json()
        assert em["subject"] and em["body"]
        print(f"[OK] /api/emails/follow-up status={em['ai_status']}, subject='{em['subject']}'")

        # 10. Preferences & Settings
        r = client.get("/api/preferences")
        assert r.status_code == 200
        r = client.get("/api/settings/status")
        assert r.status_code == 200
        st = r.json()
        assert "groq_api_key" not in st and "hindsight_api_key" not in st
        assert st["secrets_masked"]["groq_api_key_set"] is False
        assert st["secrets_masked"]["hindsight_api_key_set"] is False
        print("[OK] /api/settings/status (secrets masked):", st["secrets_masked"])

        # 11. Teach preference rule & verify persistence
        r = client.post("/api/preferences/feedback", json={"feedback": "Always put budget figures in INR near the top of the brief."})
        assert r.status_code == 200
        assert any("budget" in n.lower() for n in r.json()["learned_notes"])
        print("[OK] /api/preferences/feedback hindsight_status:", r.json()["hindsight"]["sync_status"])

        # 12. Reset demo cleanly so database starts spotless
        r = client.post("/api/settings/reset-demo")
        assert r.status_code == 200 and r.json()["seeded"] is True
        print("[OK] /api/settings/reset-demo:", r.json()["message"])

        print("\nALL END-TO-END VERIFICATION CHECKS PASSED!")


if __name__ == "__main__":
    run_tests()
