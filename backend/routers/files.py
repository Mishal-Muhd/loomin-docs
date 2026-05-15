"""
Files router — upload, list, delete files for RAG; user-isolated storage.
Supports PDF, MD, TXT.
"""

import logging
import os
import stat
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from services.database import get_conn
from services import vector_store
from utils.file_parser import extract_text
from utils.logger import log_event

logger = logging.getLogger(__name__)
router = APIRouter()

ALLOWED_TYPES = {".pdf", ".md", ".txt", ".markdown"}
MAX_SIZE_MB   = int(os.getenv("MAX_FILE_MB", "50"))


def user_upload_dir(user_id: str) -> Path:
    path = Path("/mnt/uploads") / user_id
    path.mkdir(parents=True, exist_ok=True)
    # Restrict to owner-only (rwx------)
    os.chmod(str(path), stat.S_IRWXU)
    return path


def verify_user_path(user_id: str, filepath: str):
    """Ensure filepath is inside user's directory (path traversal guard)."""
    user_dir = Path("/mnt/uploads") / user_id
    target   = Path(filepath).resolve()
    if not str(target).startswith(str(user_dir.resolve())):
        raise HTTPException(status_code=403, detail="Access denied.")


@router.post("/upload")
async def upload_file(
    user_id: str = Form(...),
    file: UploadFile = File(...),
    request: Request = None,
):
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}. Allowed: {ALLOWED_TYPES}")

    # Read and check size
    content = await file.read()
    if len(content) > MAX_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_SIZE_MB}MB limit.")

    file_id   = str(uuid.uuid4())
    upload_dir = user_upload_dir(user_id)
    safe_name  = f"{file_id}{ext}"
    dest       = upload_dir / safe_name

    dest.write_bytes(content)
    os.chmod(str(dest), stat.S_IRUSR | stat.S_IWUSR)  # rw-------

    # Extract and index
    text = extract_text(str(dest))
    if text:
        vector_store.index_file(text, source=file.filename, file_id=file_id, user_id=user_id)
        indexed = 1
    else:
        logger.warning("No text extracted from %s", file.filename)
        indexed = 0

    # Persist to DB
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO uploaded_files (id, user_id, filename, filepath, file_type, file_size, indexed)
               VALUES (?,?,?,?,?,?,?)""",
            (file_id, user_id, file.filename, str(dest), ext, len(content), indexed),
        )

    log_event("FILE_UPLOAD", user_id=user_id, resource=file.filename,
              ip_address=request.client.host if request and request.client else None,
              details={"file_id": file_id, "size": len(content), "indexed": bool(indexed)})

    return {
        "file_id":  file_id,
        "filename": file.filename,
        "size":     len(content),
        "indexed":  bool(indexed),
        "chunks":   vector_store.get_index_stats(),
    }


@router.get("/list/{user_id}")
async def list_files(user_id: str):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM uploaded_files WHERE user_id=? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.delete("/{user_id}/{file_id}")
async def delete_file(user_id: str, file_id: str, request: Request):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM uploaded_files WHERE id=? AND user_id=?",
            (file_id, user_id),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="File not found.")

    verify_user_path(user_id, row["filepath"])

    # Delete from disk
    try:
        Path(row["filepath"]).unlink(missing_ok=True)
    except Exception as e:
        logger.error("File delete error: %s", e)

    # Remove from vector store
    vector_store.remove_file(file_id)

    # Remove from DB
    with get_conn() as conn:
        conn.execute("DELETE FROM uploaded_files WHERE id=? AND user_id=?", (file_id, user_id))

    log_event("FILE_DELETE", user_id=user_id, resource=row["filename"],
              ip_address=request.client.host if request.client else None)

    return {"deleted": True, "file_id": file_id}


@router.get("/download/{user_id}/{file_id}")
async def download_file(user_id: str, file_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM uploaded_files WHERE id=? AND user_id=?",
            (file_id, user_id),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="File not found.")

    verify_user_path(user_id, row["filepath"])
    log_event("FILE_DOWNLOAD", user_id=user_id, resource=row["filename"])
    return FileResponse(row["filepath"], filename=row["filename"])


@router.get("/stats")
async def vector_stats():
    return vector_store.get_index_stats()
