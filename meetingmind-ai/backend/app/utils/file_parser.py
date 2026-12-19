"""Safe file parsing utilities for TXT and PDF meeting notes uploads."""
from __future__ import annotations

import io
from pathlib import Path

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf"}


async def extract_text_from_upload(file: UploadFile, max_bytes: int) -> tuple[str, str]:
    """Validate and extract plain text from an uploaded TXT, MD, or PDF file."""
    filename = Path(file.filename or "upload.txt").name
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed types: .txt, .md, .pdf.",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {max_bytes // (1024 * 1024)} MB.",
        )

    if ext in {".txt", ".md"}:
        for encoding in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                text = data.decode(encoding).strip()
                break
            except UnicodeDecodeError:
                continue
        else:
            raise HTTPException(status_code=400, detail="Could not decode text file.")
    else:
        try:
            reader = PdfReader(io.BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            text = "\n\n".join(p.strip() for p in pages if p.strip()).strip()
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to parse PDF file: {exc}",
            ) from exc

    if not text:
        raise HTTPException(
            status_code=400,
            detail="No readable text could be extracted from the uploaded file.",
        )

    return filename, text
