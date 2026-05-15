"""
Access logger — audit trail for all file access and AI requests.
Writes to SQLite access_logs table + rotating file log.
"""

import json
import logging
import logging.handlers
import os
from typing import Optional


def setup_logger():
    log_dir = "/mnt/uploads/.logs"
    os.makedirs(log_dir, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    # Console
    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    if not root.handlers:
        root.addHandler(ch)

    # Rotating file
    fh = logging.handlers.RotatingFileHandler(
        f"{log_dir}/loomin_docs.log", maxBytes=10 * 1024 * 1024, backupCount=5
    )
    fh.setFormatter(fmt)
    root.addHandler(fh)


def log_event(
    event_type: str,
    user_id: Optional[str] = None,
    resource: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[dict] = None,
):
    """Log an audit event to SQLite."""
    logger = logging.getLogger(__name__)
    try:
        from services.database import get_conn
        with get_conn() as conn:
            conn.execute(
                """INSERT INTO access_logs (user_id, event_type, resource, ip_address, details)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    user_id,
                    event_type,
                    resource,
                    ip_address,
                    json.dumps(details) if details else None,
                ),
            )
        logger.info("AUDIT [%s] user=%s resource=%s", event_type, user_id, resource)
    except Exception as e:
        logger.error("Audit log write failed: %s", e)
