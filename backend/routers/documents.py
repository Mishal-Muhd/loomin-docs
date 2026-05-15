"""
Documents router — CRUD with version history, user isolation.
"""

import logging
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from services.database import get_conn
from utils.logger import log_event

logger = logging.getLogger(__name__)
router = APIRouter()


class DocumentCreate(BaseModel):
    user_id: str
    title:   str
    content: str = ""


class DocumentUpdate(BaseModel):
    title:   Optional[str] = None
    content: Optional[str] = None


@router.post("/")
async def create_document(doc: DocumentCreate, request: Request):
    doc_id = str(uuid.uuid4())
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO documents (id, user_id, title, content, version) VALUES (?,?,?,?,1)",
            (doc_id, doc.user_id, doc.title, doc.content),
        )
    log_event("DOC_CREATE", user_id=doc.user_id, resource=doc_id,
              ip_address=request.client.host if request.client else None)
    return {"id": doc_id, "title": doc.title, "version": 1}


@router.get("/user/{user_id}")
async def list_documents(user_id: str):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, version, created_at, updated_at FROM documents WHERE user_id=? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/{doc_id}")
async def get_document(doc_id: str, user_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE id=? AND user_id=?", (doc_id, user_id)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found.")
    return dict(row)


@router.put("/{doc_id}")
async def update_document(doc_id: str, user_id: str, update: DocumentUpdate, request: Request):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE id=? AND user_id=?", (doc_id, user_id)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found.")

        # Archive current version
        conn.execute(
            "INSERT INTO document_versions (doc_id, version, content) VALUES (?,?,?)",
            (doc_id, row["version"], row["content"]),
        )

        new_title   = update.title   if update.title   is not None else row["title"]
        new_content = update.content if update.content is not None else row["content"]
        new_version = row["version"] + 1

        conn.execute(
            """UPDATE documents SET title=?, content=?, version=?, updated_at=CURRENT_TIMESTAMP
               WHERE id=? AND user_id=?""",
            (new_title, new_content, new_version, doc_id, user_id),
        )

    log_event("DOC_SAVE", user_id=user_id, resource=doc_id,
              ip_address=request.client.host if request.client else None,
              details={"version": new_version})
    return {"id": doc_id, "version": new_version, "saved": True}


@router.get("/{doc_id}/versions")
async def get_versions(doc_id: str, user_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM documents WHERE id=? AND user_id=?", (doc_id, user_id)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404)
        versions = conn.execute(
            "SELECT version, saved_at, substr(content,1,100) as preview FROM document_versions WHERE doc_id=? ORDER BY version DESC",
            (doc_id,),
        ).fetchall()
    return [dict(v) for v in versions]


@router.get("/{doc_id}/versions/{version}")
async def get_version_content(doc_id: str, version: int, user_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM documents WHERE id=? AND user_id=?", (doc_id, user_id)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404)
        v = conn.execute(
            "SELECT * FROM document_versions WHERE doc_id=? AND version=?", (doc_id, version)
        ).fetchone()
    if not v:
        raise HTTPException(status_code=404, detail="Version not found.")
    return dict(v)


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, user_id: str, request: Request):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM documents WHERE id=? AND user_id=?", (doc_id, user_id)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404)
        conn.execute("DELETE FROM document_versions WHERE doc_id=?", (doc_id,))
        conn.execute("DELETE FROM chat_history WHERE doc_id=?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE id=? AND user_id=?", (doc_id, user_id))
    log_event("DOC_DELETE", user_id=user_id, resource=doc_id,
              ip_address=request.client.host if request.client else None)
    return {"deleted": True}
