"""Database connection management, SQL helpers, and read-only execution guards."""

from contextlib import contextmanager
from decimal import Decimal
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from airwatch.config import get_settings

_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool:
    """Return a lazy-initialized psycopg connection pool."""
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = ConnectionPool(
            conninfo=settings.resolved_database_url,
            min_size=1,
            max_size=10,
            timeout=30.0,
            reconnect_timeout=30.0,
            kwargs={"connect_timeout": 25, "prepare_threshold": None},
        )
    return _pool


def close_pool() -> None:
    """Gracefully close the global connection pool on shutdown."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def get_conn() -> Iterator[psycopg.Connection]:
    """Borrow a pooled connection with automatic rollback on unhandled errors."""
    pool = get_pool()
    with pool.connection() as conn:
        try:
            yield conn
        except Exception:
            if not conn.closed:
                conn.rollback()
            raise


def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    """Convert PostgreSQL Decimal values into JSON-native floats for numeric consistency."""
    return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in row.items()}


def fetch_all(sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Execute a SELECT query and return rows as dictionaries."""
    with get_conn() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return [_normalize_row(r) for r in cur.fetchall()]


def fetch_one(sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Execute a SELECT query and return the first row as a dictionary."""
    with get_conn() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            return _normalize_row(row) if row is not None else None


def execute_readonly_query(
    sql: str,
    timeout_ms: int = 5000,
    max_rows: int = 200,
) -> list[dict[str, Any]]:
    """Execute an already-validated read-only SELECT query inside a read-only transaction."""
    with get_conn() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("BEGIN READ ONLY")
            try:
                cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
                cur.execute(sql)
                rows = cur.fetchmany(max_rows)
                return [_normalize_row(r) for r in rows]
            finally:
                conn.rollback()
