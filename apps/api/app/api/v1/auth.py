"""Safe URL/redirect sanitization helpers for Supabase authentication flows."""

from __future__ import annotations


def sanitize_next_path(raw_path: str | None, fallback: str = "/overview") -> str:
    if not raw_path:
        return fallback
    trimmed = raw_path.strip()
    if not trimmed.startswith("/") or trimmed.startswith("//") or trimmed.startswith("/\\"):
        return fallback
    return trimmed
