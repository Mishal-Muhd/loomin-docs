# Loomin-Docs

> AI-powered collaborative document editor — fully air-gapped, RHEL 9 compatible.

---

## Architecture

```mermaid
flowchart TD
    subgraph FE["Frontend (React + TypeScript · port 3000)"]
        A[Docs Grid Page] -->|open doc| B[Editor Page]
        B --> C[TipTap Rich Text Editor]
        B --> D[AI Sidebar]
        B --> E[Token Visualizer]
        D --> F[Model Selector]
        D --> G[Summarize / Improve]
    end

    subgraph BE["Backend (FastAPI · port 8000)"]
        H[/api/chat] --> I[PII Sanitizer]
        I --> J[RAG: FAISS + all-MiniLM-L6-v2]
        J --> K[Ollama Bridge]
        H --> L[Latency Tracer]
        M[/api/files] --> N[File Parser PDF/MD/TXT]
        N --> J
        O[/api/documents] --> P[SQLite DB]
        Q[/api/users] --> P
    end

    subgraph INF["Inference (Ollama · port 11434)"]
        R[llama3 / mistral GGUF]
    end

    subgraph STORE["Persistent Storage · /mnt/uploads/"]
        S[User Isolated Folders]
        T[FAISS Index + Metadata]
        U[SQLite Database]
        V[Access Logs]
    end

    FE -->|REST /api/*| BE
    K -->|Ollama API| INF
    BE --> STORE
```

---

## Project Structure

```
loomin-docs/
├── frontend/               # React + TypeScript (Vite)
│   ├── src/
│   │   ├── pages/          # LoginPage, DocsGrid, EditorPage
│   │   ├── components/     # AISidebar, EditorToolbar, TokenBar
│   │   ├── store/          # Zustand global state
│   │   └── utils/          # API client
│   ├── Dockerfile
│   └── nginx.conf
│
├── backend/                # Python FastAPI
│   ├── routers/            # chat, documents, files, users, health
│   ├── services/           # database, vector_store, ollama_service
│   ├── utils/              # pii_sanitizer, file_parser, logger
│   ├── Dockerfile
│   └── requirements.txt
│
├── deploy/
│   ├── docker/
│   │   └── docker-compose.yml
│   ├── scripts/
│   │   ├── setup.sh        # Air-gapped RHEL 9 bootstrap
│   │   └── save_images.sh  # Run on internet machine to export images
│   ├── Modelfile.llama3    # Ollama custom model profile
│   └── Modelfile.mistral
│
└── verify_rag.py           # RAG faithfulness test script
```

---

## Prerequisites (Internet-Connected Machine)

Before transferring to the air-gapped VM, run these on a machine with internet:

### 1. Export Docker images

```bash
cd deploy/scripts
chmod +x save_images.sh
./save_images.sh ../images
```

This saves all required `.tar` images and the embedding model weights.

### 2. Pull and export Ollama models

```bash
# Start Ollama locally
docker run -d --name tmp-ollama -p 11434:11434 ollama/ollama:latest
docker exec tmp-ollama ollama pull llama3
docker exec tmp-ollama ollama pull mistral

# Export blobs
mkdir -p ../weights/manifests
docker cp tmp-ollama:/root/.ollama/models/blobs/. ../weights/
docker cp tmp-ollama:/root/.ollama/models/manifests/. ../weights/manifests/
docker stop tmp-ollama && docker rm tmp-ollama
```

### 3. Download RHEL 9 Docker RPMs

On a RHEL 9 machine with internet (or using `dnf download`):

```bash
mkdir -p deploy/rpms && cd deploy/rpms

# Download RPMs without installing
dnf download --resolve \
    containerd.io \
    docker-ce \
    docker-ce-cli \
    docker-compose-plugin \
    --destdir .
```

Or download them from:
- https://download.docker.com/linux/rhel/9/x86_64/stable/Packages/

### 4. Package everything

```bash
tar -czf loomin-docs-bootstrap.tar.gz \
    deploy/ verify_rag.py
```

Transfer `loomin-docs-bootstrap.tar.gz` to the air-gapped RHEL 9 VM via USB/SCP.

---

## Air-Gapped RHEL 9 Setup

### Step 1 — Transfer the archive

```bash
# On the RHEL 9 VM (via USB, internal network, etc.)
tar -xzf loomin-docs-bootstrap.tar.gz
cd loomin-docs
```

### Step 2 — Run the bootstrap script

```bash
sudo bash deploy/scripts/setup.sh
```

The script will:
1. Install Docker Engine from local RPMs (no internet)
2. Create `/mnt/uploads/` with correct permissions
3. Load all Docker images from `.tar` files
4. Sideload Ollama model weights (GGUF blobs)
5. Copy the embedding model
6. Open firewall ports 3000 and 8000
7. Launch all services with Docker Compose
8. Health-check the backend

### Step 3 — Load Ollama custom model profiles

```bash
# After setup, register the custom model profiles
docker exec loomin-ollama ollama create loomin-llama3  -f /models/Modelfile.llama3
docker exec loomin-ollama ollama create loomin-mistral -f /models/Modelfile.mistral
```

### Step 4 — Access the app

Open in browser:

```
http://<VM_IP>:3000
```

---

## Manual Docker Compose (without setup.sh)

```bash
# From the deploy/docker/ directory
docker compose up -d --build

# Check logs
docker compose logs -f

# Stop
docker compose down
```

---

## Running the RAG Faithfulness Test

```bash
# With the system running
python3 verify_rag.py \
    --base-url http://localhost:8000 \
    --username testuser \
    --model llama3

# Output: rag_faithfulness_report.json
```

The test:
- Seeds a known document into the RAG index
- Asks factual questions that **should** be answered from the document
- Asks questions about invented facts that **should not** be answered
- Verifies citations are returned for grounded answers
- Confirms the model refuses to hallucinate

---

## Features

| Feature | Implementation |
|---|---|
| Google Docs-style grid | DocsGrid page with card layout |
| Private user folders | `/mnt/uploads/<user_id>/` with `chmod 700` |
| Rich text editor | TipTap with Markdown, headings, bold, lists |
| AI sidebar chat | FastAPI `/api/chat` with streaming support |
| Summarize / Improve | Selected text → AI → auto-injected back |
| Autocomplete fill | `injectText()` inserts AI output at cursor |
| Model selector | Dropdown wired to Ollama `/api/tags` |
| Header color detection | TipTap Color extension + toolbar swatches |
| Token visualizer | Real-time context window % bar in header |
| Asset manager | Files tab with upload/delete/index status |
| FAISS RAG | `all-MiniLM-L6-v2` embeddings, top-5 retrieval |
| Clickable citations | `[1], [2]` with source + chunk preview |
| PII sanitization | Regex interceptor before every LLM call |
| Latency tracing | `request_id`, retrieval ms, tokens/sec in response |
| SQLite persistence | Documents, versions, chat history, access logs |
| File integrity | Path traversal guard + per-file permissions |
| Access logging | All file + AI events logged to SQLite |
| Air-gapped Docker | RPM install + `.tar` image sideloading |
| Zero-network deploy | No `docker pull` or `pip install` at runtime |
| Faithfulness test | `verify_rag.py` with JSON report |

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DEFAULT_MODEL` | `llama3` | Default Ollama model |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Embedding model name |
| `LOCAL_MODEL_DIR` | `/models/embeddings` | Path to local embedding model |
| `MAX_FILE_MB` | `50` | Max upload size in MB |

---

## Security Notes

- Each user's files are stored in `/mnt/uploads/<user_id>/` with `chmod 700`
- Path traversal attacks are blocked server-side (`verify_user_path()`)
- PII (API keys, emails, SSNs, credit cards, tokens) is masked before reaching the LLM
- All file access and AI requests are logged to the `access_logs` SQLite table
- The Ollama system prompt instructs the model never to reveal user data or internals
- No external network calls are made at runtime — fully air-gapped

---

## API Reference

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/users/` | Create user + private folder |
| `GET` | `/api/users/{username}` | Get user by username |
| `GET` | `/api/documents/user/{user_id}` | List user's documents |
| `POST` | `/api/documents/` | Create document |
| `PUT` | `/api/documents/{doc_id}` | Save document (auto-versions) |
| `DELETE` | `/api/documents/{doc_id}` | Delete document |
| `POST` | `/api/files/upload` | Upload + index a file |
| `GET` | `/api/files/list/{user_id}` | List uploaded files |
| `DELETE` | `/api/files/{user_id}/{file_id}` | Delete + de-index file |
| `POST` | `/api/chat/` | Send message to AI (RAG) |
| `GET` | `/api/chat/history/{user_id}` | Get chat history |
| `GET` | `/api/chat/models` | List available Ollama models |
| `GET` | `/api/health/` | Health check (Ollama + vector store) |

Full interactive docs at: `http://localhost:8000/docs`
