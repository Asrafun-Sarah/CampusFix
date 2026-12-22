"""PostgreSQL connection pool and query helpers powered by psycopg v3."""

from contextlib import contextmanager
from typing import Any, Iterator

from flask import Flask, current_app
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

_pool: ConnectionPool | None = None


def init_db_pool(app: Flask) -> None:
    """Initialize the lazy PostgreSQL connection pool for the Flask app."""
    global _pool
    if _pool is not None and not _pool.closed:
        _pool.close()

    dsn = app.config["DATABASE_URL"]
    sslmode = (app.config.get("DATABASE_SSLMODE") or "").strip()
    kwargs = {"row_factory": dict_row, "autocommit": False}
    if sslmode:
        kwargs["sslmode"] = sslmode

    _pool = ConnectionPool(
        conninfo=dsn,
        min_size=1,
        max_size=10,
        open=False,
        timeout=5.0,
        kwargs=kwargs,
    )
    app.extensions["db_pool"] = _pool


def get_pool() -> ConnectionPool:
    """Return the active connection pool, opening it lazily on first use."""
    pool = current_app.extensions.get("db_pool")
    if pool is None:
        raise RuntimeError("Database connection pool is not initialized.")
    if pool.closed:
        pool.open(wait=False)
    return pool


@contextmanager
def get_conn() -> Iterator[psycopg.Connection]:
    """Borrow a connection from the pool and roll back on unhandled error."""
    pool = get_pool()
    with pool.connection() as conn:
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise


@contextmanager
def transaction() -> Iterator[psycopg.Connection]:
    """Run multiple SQL statements atomically inside a single transaction."""
    with get_conn() as conn:
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def query_all(sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Execute a SELECT query and return all rows as dicts."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        conn.commit()
        return list(rows)


def query_one(sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Execute a SELECT query and return a single row dict or None."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
        conn.commit()
        return row


def execute(sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None) -> int:
    """Execute an INSERT/UPDATE/DELETE statement and commit immediately."""
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.rowcount


def execute_returning(sql: str, params: tuple[Any, ...] | dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Execute a DML statement with RETURNING and return the first row dict."""
    with transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def ping_db() -> tuple[bool, str | None]:
    """Check whether PostgreSQL is reachable without crashing the app."""
    try:
        row = query_one("SELECT 1 AS ok")
        return bool(row and row.get("ok") == 1), None
    except Exception as exc:
        return False, str(exc)
