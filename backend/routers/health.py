"""Health check router."""
import httpx
from fastapi import APIRouter
from services.vector_store import get_index_stats

router = APIRouter()

@router.get("/")
async def health():
    ollama_ok = False
    try:
        async with httpx.AsyncClient(timeout=3.0) as c:
            r = await c.get("http://ollama:11434/api/tags")
            ollama_ok = r.status_code == 200
    except Exception:
        pass

    return {
        "status": "ok",
        "ollama": "connected" if ollama_ok else "unreachable",
        "vector_store": get_index_stats(),
    }
