# MeetingMind AI

> **"Every Conversation Remembered. Every Commitment Tracked. Every Meeting Prepared."**

Built for **Hack With Hyderabad 4.0** — an intelligent Meeting Preparation Agent that uses **[Hindsight](https://hindsight.vectorize.io/)** as its persistent long-term memory system, **Groq** for fast LLM inference, **FastAPI** + **SQLite/SQLAlchemy** for the backend, and **React + Vite + Tailwind CSS** for the frontend.

---

## Key Features

- **Dashboard** — Live KPIs (contacts, meetings, pending commitments, overdue follow-ups, Hindsight memory sync count), upcoming meetings with 1-click *Prepare for Meeting*, overdue alerts, recent activity, and AI/factual insights.
- **Contact Management** — Full CRUD, contact profiles, meeting history, commitment history, and isolated per-contact Hindsight memory bank IDs (`meetingmind-contact-{id}`).
- **Meeting Management** — Log notes manually or upload `.txt`, `.md`, or `.pdf` files. Extracts summary, topics, decisions, promises by both parties, deadlines, action items, follow-ups, concerns, and preferences using Groq, saves structured data in SQLite, and retains rich interaction memories in Hindsight.
- **Hindsight Memory Engine & Memory Explorer** — Real integration with the official `hindsight-client` SDK (`create_bank`, `retain`, `recall`, `reflect`, `list_memories`, `get_version`). Displays live Hindsight memory units alongside a transparent **sync audit timeline** so the UI never fakes memory storage or claims SQLite records came from Hindsight. Includes a **"With Hindsight vs. Without Memory"** Q&A comparison demo.
- **Promise Tracker** — Dedicated commitment tracker with automatic date-based overdue detection, status filters (*All / Overdue / Pending / Completed*), owner filters (*You / Contact*), and completion syncing back into Hindsight.
- **AI Meeting Preparation** — Click **"Prepare for Meeting"** to recall contact memories from Hindsight, audit pending/overdue commitments, apply learned user preferences, compare **Baseline (No Memory)** vs. **MeetingMind AI (With Hindsight)** side-by-side, separate *Confirmed Facts* from *AI Suggestions*, and **export the brief as a polished PDF**.
- **Learning User Preferences** — Configure summary length, tone, format style, focus area, agenda structure, and teach new natural-language rules stored in Hindsight's `meetingmind-user-preferences` bank.
- **Smart Follow-up Email** — Generates tone-aware follow-up emails grounded in past meetings, unresolved commitments, and contact preferences, with 1-click copy.

---

## Architecture

```
meetingmind-ai/
├── frontend/                   # React 18 + Vite + Tailwind CSS + Lucide icons
│   ├── src/
│   │   ├── api.js              # REST API client
│   │   ├── App.jsx             # Responsive sidebar navigation shell
│   │   ├── components/ui.jsx   # Reusable badges, modals, notices, toasts
│   │   └── pages/
│   │       ├── Dashboard.jsx
│   │       ├── Contacts.jsx
│   │       ├── Meetings.jsx
│   │       ├── PromiseTracker.jsx
│   │       ├── MeetingPreparation.jsx
│   │       ├── MemoryExplorer.jsx
│   │       └── Settings.jsx
│   ├── package.json
│   └── vite.config.js          # Dev proxy /api -> http://127.0.0.1:8000
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app, CORS, lifespan init & seeding
│   │   ├── config.py           # Environment configuration (secrets masked)
│   │   ├── database.py         # SQLAlchemy SQLite engine & sessions
│   │   ├── models.py           # Contact, Meeting, Commitment, MemoryAuditLog, etc.
│   │   ├── schemas.py          # Pydantic v2 validation schemas
│   │   ├── seed.py             # Realistic demo data (Sarah Johnson + 3 contacts)
│   │   ├── routes/             # REST API routers (40 endpoints)
│   │   ├── services/
│   │   │   ├── hindsight_service.py   # Official hindsight-client SDK wrapper
│   │   │   ├── groq_service.py        # Official groq SDK wrapper
│   │   │   ├── memory_service.py      # Retain/audit/sync orchestration
│   │   │   ├── meeting_service.py     # Extraction & commitment sync
│   │   │   ├── preparation_service.py # Brief builder + baseline comparison
│   │   │   ├── email_service.py       # Follow-up email generator
│   │   │   └── pdf_service.py         # ReportLab PDF brief exporter
│   │   └── utils/
│   │       └── file_parser.py         # Safe TXT/MD/PDF upload extraction
│   ├── verify_api.py           # End-to-end API & demo verification script
│   ├── requirements.txt
│   └── .env.example
└── README.md
```

### Separation of Responsibilities: SQLite vs. Hindsight

| Concern | System |
| --- | --- |
| Structured app records (contacts, meetings, commitments, upcoming schedule, settings) | **SQLite / SQLAlchemy** |
| Per-contact long-term memory storage (`retain`), semantic/temporal/graph retrieval (`recall`), synthesis (`reflect`), and unit inspection (`list_memories`) | **Hindsight** (`hindsight-client` SDK) |
| Honesty / audit log of Hindsight sync attempts (`synced` / `pending_sync` / `failed`) | **SQLite `memory_audit_logs`** (never replaces Hindsight) |
| LLM extraction, brief generation, Q&A synthesis, preference learning, follow-up emails | **Groq API** (`llama-3.3-70b-versatile`) |

---

## Setup & Installation

### Prerequisites
- Python 3.10+ (tested on Python 3.14)
- Node.js 18+ and npm
- A **Groq API Key** from [console.groq.com/keys](https://console.groq.com/keys)
- A **Hindsight** backend — choose one:
  - **Hindsight Cloud**: `https://api.hindsight.vectorize.io` + `HINDSIGHT_API_KEY` ([docs](https://hindsight.vectorize.io/))
  - **Self-hosted Docker**: `http://localhost:8888` ([GitHub](https://github.com/vectorize-io/hindsight))

### 1. Backend Setup

```bash
cd meetingmind-ai/backend
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and add your keys (never commit `.env`):
```env
GROQ_API_KEY=gsk_...
GROQ_MODEL=llama-3.3-70b-versatile

# Hindsight Cloud:
HINDSIGHT_API_URL=https://api.hindsight.vectorize.io
HINDSIGHT_API_KEY=hsk_...

# OR Self-hosted Hindsight via Docker:
# HINDSIGHT_API_URL=http://localhost:8888
# HINDSIGHT_API_KEY=
```

Start the FastAPI server:
```bash
uvicorn app.main:app --reload --port 8000
```
- API Docs (Swagger): `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 2. Frontend Setup

```bash
cd meetingmind-ai/frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Honest Behavior Without Credentials

If `HINDSIGHT_API_KEY` or `GROQ_API_KEY` is not yet configured:
- The app **never** fabricates Hindsight memories or pretends a write succeeded.
- Saved meeting memories are truthfully logged as `pending_sync`.
- Once you add credentials in `backend/.env` (or in **Settings** in the UI), click **Sync Pending Memories** in **Settings** or **Memory Explorer** to push every queued memory straight into Hindsight.
- You can re-run Groq extraction on any saved meeting with **Re-extract & Sync Hindsight**.

---

## Hack With Hyderabad 4.0 Demo Flow (Sarah Johnson)

1. Open **Dashboard** — realistic data is pre-seeded, highlighting **Sarah Johnson** (*NorthStar Retail Pvt Ltd*).
   - **Meeting 1** (12 days ago): Website redesign kickoff, **₹2,00,000 budget**, proposal promised **by Friday** (kept pending → auto-flagged **Overdue**!).
   - **Meeting 2** (3 days ago): Mobile optimization (72% mobile traffic) & week-by-week delivery timeline.
2. Click **Sync Pending Memories** in **Settings / Memory Explorer** once Hindsight is connected so Sarah's memories live inside `meetingmind-contact-1`.
3. Click **Prepare for Sarah's Meeting** from the Dashboard (or **Meeting Preparation**):
   - Compare **Baseline Agent (No Memory)** vs. **MeetingMind AI (With Hindsight)** side-by-side.
   - Verify the brief flags the **overdue website redesign proposal** from Meeting 1 alongside Meeting 2's **mobile optimization** & **delivery timeline** requirements.
   - Click **Inspect Provenance** to show judges the exact Hindsight bank ID, recalled memory units, and reflection synthesis.
   - Click **Export PDF** to download a presentation-ready brief.
4. Open **Memory Explorer** and ask:
   > *"What did I promise Sarah during our first meeting?"*
   - Watch the side-by-side proof comparing a stateless agent with zero recall against genuine Hindsight memory retrieval.
5. Open **Settings → Teach the Agent**, submit a preference (e.g., *"Keep briefs concise with bullet points and put overdue items first"*), and re-run **Prepare for Meeting** to show persistent preference learning via Hindsight.
6. Open **Meetings → Follow-up** to generate and copy a personalized follow-up email.

---

## Key REST API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service & config status |
| `GET` | `/api/dashboard` | KPIs, upcoming meetings, overdue items, insights |
| `GET / POST` | `/api/contacts` | List/search or create contact (+ assign Hindsight bank) |
| `GET / PUT / DELETE` | `/api/contacts/{id}` | Contact profile with meetings & commitments |
| `GET / POST` | `/api/meetings` | List or create meeting (extract with Groq + retain in Hindsight) |
| `POST` | `/api/meetings/upload` | Upload `.txt`, `.md`, or `.pdf` notes |
| `POST` | `/api/meetings/{id}/process` | Re-run Groq extraction & Hindsight retention |
| `GET / POST` | `/api/commitments` | Promise tracker list (with auto-overdue) & creation |
| `PATCH / DELETE` | `/api/commitments/{id}` | Update status (records completion in Hindsight) or delete |
| `GET` | `/api/memories/overview` | Hindsight health, live units, and sync audit timeline |
| `POST` | `/api/memories/retain` | Store memory directly in Hindsight |
| `POST` | `/api/memories/recall` | Multi-strategy recall (+ optional `reflect`) |
| `POST` | `/api/memories/ask` | Q&A comparison: Hindsight vs. No Memory |
| `POST` | `/api/memories/sync-pending` | Push queued `pending_sync` / `failed` logs to Hindsight |
| `POST` | `/api/prepare` | Generate meeting brief (+ baseline comparison) |
| `GET` | `/api/prepare/{id}/pdf` | Export brief as PDF |
| `POST` | `/api/emails/follow-up` | Generate personalized follow-up email |
| `GET / PUT` | `/api/preferences` | View or update preparation preferences (synced to Hindsight) |
| `POST` | `/api/preferences/feedback` | Teach agent a new preference rule |
| `GET` | `/api/settings/status` | Live health check (secrets masked) |
| `POST` | `/api/settings/configure` | Save credentials to `backend/.env` & probe live |
| `POST` | `/api/settings/reset-demo` | Reset database to clean Sarah Johnson demo data |
