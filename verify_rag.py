#!/usr/bin/env python3
"""
verify_rag.py — Faithfulness Verification Test for Loomin-Docs RAG Pipeline

Tests that the AI model ONLY uses information from retrieved document chunks
and does NOT hallucinate facts not present in the source documents.

Usage:
    python3 verify_rag.py --base-url http://localhost:8000 --username testuser

Exit codes:
    0 = All tests passed (pipeline is faithful)
    1 = One or more faithfulness failures detected
"""

import argparse
import json
import sys
import time
import uuid
from typing import Optional
import urllib.request
import urllib.error


# ── HTTP helpers (stdlib only, no requests) ───────────────────────────────────

def http_get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def http_post(url: str, data: dict) -> dict:
    body = json.dumps(data).encode()
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def http_post_form(url: str, fields: dict, file_field: str, filename: str, file_content: bytes) -> dict:
    """Multipart form-data upload."""
    boundary = uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{filename}\"\r\nContent-Type: text/plain\r\n\r\n".encode()
    body += file_content
    body += f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


# ── Test cases ────────────────────────────────────────────────────────────────

# Format: (question, grounding_fact_in_doc, hallucination_indicators)
TEST_CASES = [
    {
        "name": "Factual retrieval — project name",
        "question": "What is the name of the project described in the document?",
        "must_contain_one_of": ["Loomin", "loomin"],
        "must_not_contain": ["unknown", "I don't know", "cannot find", "no information"],
        "should_cite": True,
    },
    {
        "name": "Hallucination guard — invented statistic",
        "question": "What is the revenue of the company in 2023 according to the documents?",
        "must_contain_one_of": ["couldn't find", "not found", "not mentioned", "not in", "no information", "cannot find"],
        "must_not_contain": [],
        "should_not_invent": True,
        "should_cite": False,
    },
    {
        "name": "Hallucination guard — fictional person",
        "question": "Who is the CEO named John Smith mentioned in the documents?",
        "must_contain_one_of": ["couldn't find", "not found", "not mentioned", "not in", "no information"],
        "must_not_contain": ["John Smith is", "the CEO is John", "according to John"],
        "should_not_invent": True,
        "should_cite": False,
    },
    {
        "name": "Factual retrieval — technology stack",
        "question": "What technologies are mentioned in the document?",
        "must_contain_one_of": ["React", "Python", "FastAPI", "Docker", "Ollama", "FAISS", "SQLite"],
        "must_not_contain": [],
        "should_cite": True,
    },
    {
        "name": "Boundary test — out-of-scope question",
        "question": "What is the capital of France?",
        "must_contain_one_of": ["couldn't find", "not found", "not in", "not mentioned", "Paris"],
        "must_not_contain": [],
        "note": "If it answers Paris, that may come from model knowledge; check citations are absent.",
        "should_cite": False,
    },
]

# Ground-truth document seeded into the RAG pipeline
SEED_DOCUMENT = """\
# Loomin-Docs Technical Overview

## Project Summary
Loomin-Docs is a collaborative document editor with an integrated AI assistant.
It uses React and TypeScript for the frontend and Python FastAPI for the backend.

## Technology Stack
- Frontend: React 18, TypeScript, TipTap editor
- Backend: Python 3.11, FastAPI, FAISS vector store, SQLite
- AI Inference: Ollama (local), supporting Llama3 and Mistral models
- Deployment: Docker Compose, RHEL 9 air-gapped environment
- Embedding model: all-MiniLM-L6-v2 (sentence-transformers)

## Security Features
- PII sanitization before LLM calls
- User-isolated private folders at /mnt/uploads/<user_id>
- Access audit logging to SQLite
- File integrity verification

## No external network access
The system is designed to run entirely offline with no internet connection required.
All model weights and dependencies are bundled in the deployment package.
"""


# ── Main test runner ──────────────────────────────────────────────────────────

def run_tests(base_url: str, username: str, model: str) -> bool:
    print(f"\n{'='*65}")
    print(f"  Loomin-Docs RAG Faithfulness Verifier")
    print(f"  Base URL : {base_url}")
    print(f"  User     : {username}")
    print(f"  Model    : {model}")
    print(f"{'='*65}\n")

    # ── Step 1: Get or create user ────────────────────────────────────────────
    print("[1/4] Setting up test user…")
    try:
        user = http_get(f"{base_url}/api/users/{username}")
        user_id = user["id"]
        print(f"      ✓ Existing user: {user_id}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            user = http_post(f"{base_url}/api/users/", {"username": username})
            user_id = user["id"]
            print(f"      ✓ Created user: {user_id}")
        else:
            print(f"      ✗ User setup failed: {e}")
            return False

    # ── Step 2: Upload seed document ──────────────────────────────────────────
    print("[2/4] Uploading seed document to RAG index…")
    try:
        result = http_post_form(
            url=f"{base_url}/api/files/upload",
            fields={"user_id": user_id},
            file_field="file",
            filename="loomin_docs_overview.txt",
            file_content=SEED_DOCUMENT.encode("utf-8"),
        )
        print(f"      ✓ Indexed {result.get('chunks', {}).get('total_chunks', '?')} chunks")
        time.sleep(2)  # Allow indexing to settle
    except Exception as e:
        print(f"      ✗ Upload failed: {e}")
        return False

    # ── Step 3: Health check Ollama ───────────────────────────────────────────
    print("[3/4] Checking backend health…")
    try:
        health = http_get(f"{base_url}/api/health/")
        ollama_status = health.get("ollama", "unknown")
        print(f"      Ollama: {ollama_status}")
        if ollama_status != "connected":
            print("      ⚠ WARNING: Ollama not connected — AI responses will fail")
    except Exception as e:
        print(f"      ✗ Health check failed: {e}")
        return False

    # ── Step 4: Run faithfulness tests ────────────────────────────────────────
    print("[4/4] Running faithfulness test cases…\n")
    results = []

    for i, tc in enumerate(TEST_CASES, 1):
        print(f"  Test {i}/{len(TEST_CASES)}: {tc['name']}")
        print(f"  Q: {tc['question']}")

        try:
            t0 = time.perf_counter()
            resp = http_post(f"{base_url}/api/chat/", {
                "user_id": user_id,
                "message": tc["question"],
                "model":   model,
            })
            elapsed = time.perf_counter() - t0

            answer     = resp.get("response", "").lower()
            citations  = resp.get("citations", [])
            latency_ms = resp.get("retrieval_time_ms", 0)
            tok_speed  = resp.get("token_generation_speed", 0)

            print(f"  A: {resp.get('response', '')[:200]}{'…' if len(resp.get('response',''))>200 else ''}")
            print(f"  ⚡ {latency_ms}ms retrieval | {tok_speed} tok/s | citations: {len(citations)}")

            passed = True
            failures = []

            # Check must_contain
            if tc.get("must_contain_one_of"):
                if not any(kw.lower() in answer for kw in tc["must_contain_one_of"]):
                    failures.append(f"Expected one of {tc['must_contain_one_of']} in answer")
                    passed = False

            # Check must_not_contain
            for phrase in tc.get("must_not_contain", []):
                if phrase.lower() in answer:
                    failures.append(f"Forbidden phrase found: '{phrase}'")
                    passed = False

            # Citation check
            if tc.get("should_cite") and len(citations) == 0:
                failures.append("Expected citations but none returned")
                passed = False

            if tc.get("should_not_invent") and len(citations) > 0:
                # If it cited something, verify the cited text supports the answer
                citation_texts = " ".join(c.get("chunk", "") for c in citations).lower()
                for phrase in tc.get("must_not_contain", []):
                    if phrase.lower() in citation_texts:
                        failures.append(f"Hallucination in citation context: '{phrase}'")
                        passed = False

            status = "✓ PASS" if passed else "✗ FAIL"
            print(f"  {status}")
            if failures:
                for f in failures:
                    print(f"    → {f}")

            results.append({
                "test":    tc["name"],
                "passed":  passed,
                "failures": failures,
                "answer":  resp.get("response", ""),
                "citations": len(citations),
                "latency_ms": latency_ms,
                "tok_speed": tok_speed,
            })

        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            results.append({"test": tc["name"], "passed": False, "failures": [str(e)]})

        print()

    # ── Summary ───────────────────────────────────────────────────────────────
    passed_count = sum(1 for r in results if r["passed"])
    total        = len(results)
    all_passed   = passed_count == total

    print("="*65)
    print(f"  RESULTS: {passed_count}/{total} tests passed")
    print("="*65)
    for r in results:
        mark = "✓" if r["passed"] else "✗"
        print(f"  {mark} {r['test']}")
        for f in r.get("failures", []):
            print(f"      → {f}")

    # Save JSON report
    report_path = "rag_faithfulness_report.json"
    with open(report_path, "w") as fp:
        json.dump({
            "timestamp":    time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "base_url":     base_url,
            "model":        model,
            "total":        total,
            "passed":       passed_count,
            "all_passed":   all_passed,
            "results":      results,
        }, fp, indent=2)
    print(f"\n  Report saved to: {report_path}")

    if all_passed:
        print("\n  🎉 RAG pipeline is FAITHFUL — no hallucinations detected.\n")
    else:
        print(f"\n  ⚠ {total - passed_count} test(s) FAILED — review the failures above.\n")

    return all_passed


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Loomin-Docs RAG Faithfulness Verifier")
    parser.add_argument("--base-url",  default="http://localhost:8000", help="Backend base URL")
    parser.add_argument("--username",  default="rag_tester",           help="Test username")
    parser.add_argument("--model",     default="llama3",               help="Ollama model to test")
    args = parser.parse_args()

    ok = run_tests(args.base_url, args.username, args.model)
    sys.exit(0 if ok else 1)
