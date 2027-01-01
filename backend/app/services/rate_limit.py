from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from flask import request

recent_login_attempts: dict[str, list[datetime]] = {}


def client_ip() -> str:
    """Identify the caller. Trust X-Forwarded-For only behind Vercel or an explicit proxy."""
    trust_proxy = bool(os.getenv("VERCEL")) or os.getenv("TRUST_PROXY", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    if trust_proxy:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip() or "unknown"
    return request.remote_addr or "unknown"


def too_many_attempts(store: dict[str, list[datetime]], key: str, limit: int, window_seconds: int) -> bool:
    now = datetime.now(timezone.utc)
    window = timedelta(seconds=window_seconds)
    attempts = [stamp for stamp in store.get(key, []) if now - stamp < window]
    store[key] = attempts
    return len(attempts) >= limit


def record_attempt(store: dict[str, list[datetime]], key: str) -> None:
    store.setdefault(key, []).append(datetime.now(timezone.utc))
