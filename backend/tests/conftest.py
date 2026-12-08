import os
from collections.abc import Iterator

import psycopg
import pytest


@pytest.fixture(scope="function")
def oltp_conn() -> Iterator[psycopg.Connection]:
    """Provide a rollback-isolated connection to techretail_oltp."""
    dsn = os.getenv(
        "OLTP_DSN",
        "postgresql://techretail:techretail_pass@localhost:5432/techretail_oltp",
    )
    conn = psycopg.connect(dsn, autocommit=False, options="-c timezone=UTC")
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture(scope="function")
def dw_conn() -> Iterator[psycopg.Connection]:
    """Provide a rollback-isolated connection to techretail_dw."""
    dsn = os.getenv(
        "DW_DSN",
        "postgresql://techretail:techretail_pass@localhost:5432/techretail_dw",
    )
    conn = psycopg.connect(dsn, autocommit=False, options="-c timezone=UTC")
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture(scope="function")
def postgres_conn() -> Iterator[psycopg.Connection]:
    """Provide a rollback-isolated connection to default postgres database."""
    dsn = os.getenv(
        "POSTGRES_DSN",
        "postgresql://techretail:techretail_pass@localhost:5432/postgres",
    )
    conn = psycopg.connect(dsn, autocommit=False, options="-c timezone=UTC")
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture(scope="function")
def client():
    """Provide a FastAPI TestClient with lifespan hooks enabled."""
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
