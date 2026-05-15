"""
Chat router — RAG-powered AI assistant with PII sanitization, streaming, and latency metadata.
"""

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from services import vector_store, ollama_service
from services.database import get_conn
from utils.pii_sanitizer import sanitize
from utils.logger import log_event

logger   = logging.getLogger(__name__)
router   = APIRouter()

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "llama3")
MODEL_CTX     = {
    "llama3":  8192,
    "mistral": 8192,
    "llama3:8b": 8192,
    "mistral:7b": 8192,
    "phi3":    4096,
}


class ChatRequest(BaseModel):
    user_id:    str
    doc_id:     Optional[str] = None
    message:    str
    model:      str = DEFAULT_MODEL
    doc_content: Optional[str] = None   # current editor content for token viz
    stream:     bool = False


class ChatResponse(BaseModel):
    request_id:              str
    response:                str
    retrieval_time_ms:       float
    token_generation_speed:  float
    total_tokens:            int
    prompt_tokens:           int
    model:                   str
    citations:               list
    context_window_pct:      float
    pii_detections:          list


@router.post("/")
async def chat(req: ChatRequest, request: Request):
    # Sanitize user message
    clean_msg, pii_hits = sanitize(req.message)
    if pii_hits:
        logger.warning("PII found in user message: %s", pii_hits)

    # Retrieve RAG context
    chunks = vector_store.retrieve(clean_msg, user_id=req.user_id, top_k=5)

    if req.stream:
        return StreamingResponse(
            ollama_service.generate_stream(
                prompt=clean_msg,
                model=req.model,
                context_chunks=chunks,
            ),
            media_type="text/event-stream",
        )

    # Non-streaming
    result = await ollama_service.generate(
        prompt=clean_msg,
        model=req.model,
        context_chunks=chunks,
    )

    # Context window % calculation
    ctx_limit = MODEL_CTX.get(req.model, 8192)
    doc_tokens = vector_store.count_tokens_approx(req.doc_content or "")
    chunk_tokens = sum(vector_store.count_tokens_approx(c["chunk"]) for c in chunks)
    used_tokens = doc_tokens + chunk_tokens
    ctx_pct = min((used_tokens / ctx_limit) * 100, 100.0)

    # Persist to chat history
    _save_chat(req.user_id, req.doc_id, req.message, "user", req.model)
    _save_chat(req.user_id, req.doc_id, result["response"], "assistant", req.model,
               metadata=result)

    # Audit log
    log_event(
        "AI_REQUEST",
        user_id=req.user_id,
        resource=req.doc_id,
        ip_address=request.client.host if request.client else None,
        details={
            "model":          req.model,
            "request_id":     result["request_id"],
            "chunks_used":    len(chunks),
            "pii_detections": len(pii_hits),
        },
    )

    return {**result, "context_window_pct": round(ctx_pct, 1), "pii_detections": pii_hits}


@router.get("/history/{user_id}")
async def get_history(user_id: str, doc_id: Optional[str] = None, limit: int = 50):
    with get_conn() as conn:
        if doc_id:
            rows = conn.execute(
                "SELECT * FROM chat_history WHERE user_id=? AND doc_id=? ORDER BY created_at DESC LIMIT ?",
                (user_id, doc_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM chat_history WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
    return [dict(r) for r in rows]


@router.get("/models")
async def get_models():
    models = await ollama_service.list_models()
    return {"models": models}


def _save_chat(user_id, doc_id, content, role, model, metadata=None):
    import json
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO chat_history (user_id, doc_id, role, content, model, metadata) VALUES (?,?,?,?,?,?)",
            (user_id, doc_id, role, content, model, json.dumps(metadata) if metadata else None),
        )
