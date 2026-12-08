from collections.abc import Iterator
import threading

import psycopg
from psycopg_pool import ConnectionPool

from app.config import Settings, get_settings

_pool_lock = threading.Lock()
_oltp_pool: ConnectionPool | None = None
_dw_pool: ConnectionPool | None = None


def _close_pools_unlocked() -> None:
    """Close both singleton pools without acquiring _pool_lock."""
    global _oltp_pool, _dw_pool
    for pool in (_oltp_pool, _dw_pool):
        if pool is not None and not pool.closed:
            pool.close(timeout=2.0)
    _oltp_pool = None
    _dw_pool = None


def init_pools(settings: Settings | None = None) -> None:
    """Initialize dual psycopg3 ConnectionPools (idempotent when settings is None)."""
    global _oltp_pool, _dw_pool
    with _pool_lock:
        if (
            settings is None
            and _oltp_pool is not None
            and not _oltp_pool.closed
            and _dw_pool is not None
            and not _dw_pool.closed
        ):
            return

        _close_pools_unlocked()
        cfg = settings or get_settings()

        oltp_pool = ConnectionPool(
            conninfo=cfg.oltp_dsn,
            min_size=1,
            max_size=10,
            open=False,
            kwargs={"connect_timeout": 3, "options": "-c timezone=UTC"},
        )
        dw_pool = ConnectionPool(
            conninfo=cfg.dw_dsn,
            min_size=1,
            max_size=10,
            open=False,
            kwargs={"connect_timeout": 3, "options": "-c timezone=UTC"},
        )

        try:
            oltp_pool.open(wait=False)
            dw_pool.open(wait=False)
        except Exception:
            for pool in (oltp_pool, dw_pool):
                if not pool.closed:
                    pool.close(timeout=2.0)
            raise

        _oltp_pool = oltp_pool
        _dw_pool = dw_pool


def close_pools() -> None:
    """Safely close both connection pools and reset singletons."""
    with _pool_lock:
        _close_pools_unlocked()


def get_oltp_pool() -> ConnectionPool:
    """Return the open OLTP ConnectionPool, lazy-initializing for CLI callers if needed."""
    if _oltp_pool is None or _oltp_pool.closed:
        init_pools()
    assert _oltp_pool is not None
    return _oltp_pool


def get_dw_pool() -> ConnectionPool:
    """Return the open DW ConnectionPool, lazy-initializing for CLI callers if needed."""
    if _dw_pool is None or _dw_pool.closed:
        init_pools()
    assert _dw_pool is not None
    return _dw_pool


def get_oltp_conn() -> Iterator[psycopg.Connection]:
    """FastAPI dependency yielding a connection from the OLTP pool."""
    with get_oltp_pool().connection() as conn:
        yield conn


def get_dw_conn() -> Iterator[psycopg.Connection]:
    """FastAPI dependency yielding a connection from the DW pool."""
    with get_dw_pool().connection() as conn:
        yield conn
