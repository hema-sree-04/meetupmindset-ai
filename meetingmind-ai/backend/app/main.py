"""MeetingMind AI — FastAPI Application Entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import SessionLocal, init_db
from .routes import (
    commitments,
    contacts,
    dashboard,
    emails,
    meetings,
    memories,
    preferences,
    preparation,
    settings as settings_route,
)
from .seed import seed_demo_data
from .services.groq_service import GroqService
from .services.hindsight_service import HindsightService

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_demo_data(db, force=False)
    finally:
        db.close()
    yield


app = FastAPI(
    title="MeetingMind AI API",
    description=(
        "Intelligent Meeting Preparation Agent powered by Hindsight persistent memory, "
        "Groq LLM inference, FastAPI, and SQLite."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router)
app.include_router(contacts.router)
app.include_router(meetings.router)
app.include_router(commitments.router)
app.include_router(memories.router)
app.include_router(preparation.router)
app.include_router(emails.router)
app.include_router(preferences.router)
app.include_router(settings_route.router)


FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/")
def root():
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return {
        "name": "MeetingMind AI",
        "tagline": "Every Conversation Remembered. Every Commitment Tracked. Every Meeting Prepared.",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health():
    hs = HindsightService()
    groq = GroqService()
    return {
        "status": "ok",
        "app": settings.app_name,
        "hindsight_configured": hs.is_configured,
        "hindsight_url": hs.base_url,
        "groq_configured": groq.is_configured,
        "groq_model": groq.model,
    }
