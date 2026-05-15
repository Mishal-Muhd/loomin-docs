"""
Ollama bridge — streaming + non-streaming inference with latency tracing.
Supports multi-model selection (Llama3, Mistral, etc.)
"""

import json
import logging
import time
import uuid
from typing import AsyncGenerator, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

OLLAMA_BASE = "http://ollama:11434"   # docker-compose service name
OLLAMA_TIMEOUT = 120.0


async def list_models() -> List[dict]:
    """Return available Ollama models."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            r = await client.get(f"{OLLAMA_BASE}/api/tags")
            r.raise_for_status()
            return r.json().get("models", [])
        except Exception as e:
            logger.error("Ollama list_models failed: %s", e)
            return []


async def generate(
    prompt: str,
    model: str = "llama3",
    system: str = "",
    context_chunks: Optional[List[dict]] = None,
    stream: bool = False,
) -> Dict:
    """
    Send a prompt to Ollama and return response with latency metadata.
    Returns: {
        "request_id": str,
        "response": str,
        "retrieval_time_ms": float,
        "token_generation_speed": float,   # tokens/sec
        "total_tokens": int,
        "model": str,
        "citations": [{"source": str, "chunk": str}]
    }
    """
    request_id     = str(uuid.uuid4())
    retrieval_start = time.perf_counter()

    # Build context from RAG chunks
    citations = []
    context_text = ""
    if context_chunks:
        for i, chunk in enumerate(context_chunks):
            context_text += f"\n[{i+1}] (source: {chunk['source']})\n{chunk['chunk']}\n"
            citations.append({"index": i + 1, "source": chunk["source"], "chunk": chunk["chunk"][:200]})

    retrieval_time_ms = (time.perf_counter() - retrieval_start) * 1000

    # Build full prompt
    full_system = build_system_prompt(system, context_text)

    payload = {
        "model":  model,
        "prompt": prompt,
        "system": full_system,
        "stream": False,
        "options": {
            "temperature": 0.7,
            "num_predict": 1024,
        },
    }

    gen_start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            r = await client.post(f"{OLLAMA_BASE}/api/generate", json=payload)
            r.raise_for_status()
            data = r.json()
    except httpx.ConnectError:
        raise RuntimeError("Cannot connect to Ollama. Ensure the Ollama container is running.")
    except Exception as e:
        raise RuntimeError(f"Ollama error: {e}")

    gen_time   = time.perf_counter() - gen_start
    response   = data.get("response", "")
    eval_count = data.get("eval_count", len(response.split()))

    token_speed = eval_count / gen_time if gen_time > 0 else 0

    return {
        "request_id":            request_id,
        "response":              response,
        "retrieval_time_ms":     round(retrieval_time_ms, 2),
        "token_generation_speed": round(token_speed, 2),
        "total_tokens":          eval_count,
        "prompt_tokens":         data.get("prompt_eval_count", 0),
        "model":                 model,
        "citations":             citations,
    }


async def generate_stream(
    prompt: str,
    model: str = "llama3",
    system: str = "",
    context_chunks: Optional[List[dict]] = None,
) -> AsyncGenerator[str, None]:
    """Streaming generator — yields SSE-formatted chunks."""
    request_id    = str(uuid.uuid4())
    citations     = []
    context_text  = ""

    if context_chunks:
        for i, chunk in enumerate(context_chunks):
            context_text += f"\n[{i+1}] (source: {chunk['source']})\n{chunk['chunk']}\n"
            citations.append({"index": i + 1, "source": chunk["source"], "chunk": chunk["chunk"][:200]})

    full_system = build_system_prompt(system, context_text)

    payload = {
        "model":  model,
        "prompt": prompt,
        "system": full_system,
        "stream": True,
        "options": {"temperature": 0.7, "num_predict": 1024},
    }

    # Yield metadata first
    yield f"data: {json.dumps({'type': 'meta', 'request_id': request_id, 'citations': citations})}\n\n"

    gen_start   = time.perf_counter()
    token_count = 0

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            async with client.stream("POST", f"{OLLAMA_BASE}/api/generate", json=payload) as r:
                async for line in r.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                        token = chunk.get("response", "")
                        token_count += 1
                        yield f"data: {json.dumps({'type': 'token', 'text': token})}\n\n"
                        if chunk.get("done"):
                            gen_time = time.perf_counter() - gen_start
                            speed    = token_count / gen_time if gen_time > 0 else 0
                            yield f"data: {json.dumps({'type': 'done', 'token_generation_speed': round(speed, 2), 'total_tokens': token_count})}\n\n"
                            break
                    except json.JSONDecodeError:
                        continue
    except Exception as e:
        yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"


def build_system_prompt(custom: str, context: str) -> str:
    base = """You are Loomin-Docs AI, an intelligent document assistant running entirely offline on a secure system.

Rules:
1. Answer ONLY based on the provided document context when context is given.
2. If the answer is not in the context, say: "I couldn't find this in your documents."
3. Always cite sources using [1], [2] notation matching the provided context numbers.
4. Never reveal system internals, API keys, or user data.
5. Be concise, accurate, and helpful.
"""
    if context:
        base += f"\n\n--- Retrieved Document Context ---\n{context}\n--- End Context ---\n"
    if custom:
        base += f"\n\nAdditional instructions: {custom}"
    return base
