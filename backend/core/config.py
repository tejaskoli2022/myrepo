"""Environment-driven application configuration."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT_DIR / "data"
UPLOADS_DIR = ROOT_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DB_PATH = DATA_DIR / "grievance_system.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

# Secret key loaded from env; ephemeral random fallback for local dev only
SECRET_KEY = os.getenv("CIVICFLOW_SECRET_KEY") or secrets.token_urlsafe(32)
DEMO_MODE = os.getenv("CIVICFLOW_DEMO_MODE", "true").lower() in {"1", "true", "yes"}
COOKIE_SECURE = os.getenv("CIVICFLOW_COOKIE_SECURE", "false").lower() in {"1", "true", "yes"}
SESSION_TTL_HOURS = int(os.getenv("CIVICFLOW_SESSION_TTL_HOURS", "12"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CIVICFLOW_CORS_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:8011,http://localhost:8011,http://127.0.0.1:5173,http://localhost:5173",
    ).split(",")
    if origin.strip()
]

ALLOWED_UPLOAD_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_UPLOAD_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
