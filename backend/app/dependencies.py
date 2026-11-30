"""Shared FastAPI dependencies (auth, settings)."""

from airwatch.config import get_settings
from fastapi import Header, HTTPException, status


def require_admin_key(x_admin_key: str | None = Header(default=None)) -> str:
    """Validate optional admin API key for protected operational trigger endpoints."""
    expected = get_settings().airwatch_admin_key
    if not x_admin_key or x_admin_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Admin-Key header.",
        )
    return x_admin_key
