"""
Loomin-Docs Backend — FastAPI
Air-gapped, RHEL 9, Ollama-powered RAG document assistant
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from routers import chat, documents, files, users, health
from services.database import init_db
from services.vector_store import init_vector_store
from utils.logger import setup_logger

setup_logger()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Loomin-Docs backend...")
    init_db()
    init_vector_store()
    os.makedirs("/mnt/uploads", exist_ok=True)
    logger.info("Backend ready.")
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="Loomin-Docs API",
    description="Air-gapped AI document editor backend",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api/health", tags=["health"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(documents.router, prefix="/api/documents", tags=["documents"])
app.include_router(files.router, prefix="/api/files", tags=["files"])
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])

# Serve uploaded files statically
if os.path.exists("/mnt/uploads"):
    app.mount("/uploads", StaticFiles(directory="/mnt/uploads"), name="uploads")
