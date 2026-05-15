"""
Users router — user creation and folder setup.
"""

import os
import stat
import uuid
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.database import get_conn
from utils.logger import log_event

logger = logging.getLogger(__name__)
router = APIRouter()


class UserCreate(BaseModel):
    username: str


@router.post("/")
async def create_user(user: UserCreate):
    user_id     = str(uuid.uuid4())
    folder_path = f"/mnt/uploads/{user_id}"

    # Create isolated folder
    Path(folder_path).mkdir(parents=True, exist_ok=True)
    os.chmod(folder_path, stat.S_IRWXU)

    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO users (id, username, folder_path) VALUES (?,?,?)",
                (user_id, user.username, folder_path),
            )
    except Exception as e:
        if "UNIQUE" in str(e):
            raise HTTPException(status_code=409, detail="Username already exists.")
        raise

    log_event("USER_CREATE", user_id=user_id, resource=user.username)
    return {"id": user_id, "username": user.username, "folder_path": folder_path}


@router.get("/{username}")
async def get_user_by_username(username: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, username, folder_path, created_at FROM users WHERE username=?",
            (username,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found.")
    return dict(row)


@router.get("/id/{user_id}")
async def get_user(user_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, username, folder_path, created_at FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found.")
    return dict(row)
