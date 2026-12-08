from pathlib import Path
import time
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_settings_parses_json_and_csv_cors_origins_and_defaults(monkeypatch):
    from app.config import Settings

    monkeypatch.delenv("OLTP_DSN", raising=False)
    monkeypatch.delenv("DW_DSN", raising=False)
    monkeypatch.delenv("EXTERNAL_DATA_DIR", raising=False)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    default_cfg = Settings()
    assert default_cfg.oltp_dsn == "postgresql://techretail:techretail_pass@localhost:5432/techretail_oltp"
    assert default_cfg.dw_dsn == "postgresql://techretail:techretail_pass@localhost:5432/techretail_dw"
    assert default_cfg.external_data_dir == REPO_ROOT / "data" / "external"
    assert default_cfg.cors_origins == ["http://localhost:3000"]

    monkeypatch.setenv("CORS_ORIGINS", '["http://localhost:3000", "http://127.0.0.1:3000"]')
    assert Settings().cors_origins == ["http://localhost:3000", "http://127.0.0.1:3000"]

    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000, http://example.local:3000")
    assert Settings().cors_origins == ["http://localhost:3000", "http://example.local:3000"]


def test_dual_pools_idempotent_init_lazy_open_and_clean_close():
    from app.db import (
        close_pools,
        get_dw_conn,
        get_dw_pool,
        get_oltp_conn,
        get_oltp_pool,
        init_pools,
    )

    close_pools()
    # Lazy init for CLI scripts outside FastAPI lifespan
    oltp_pool_1 = get_oltp_pool()
    dw_pool_1 = get_dw_pool()
    assert oltp_pool_1 is not dw_pool_1

    # Idempotent init_pools() keeps the same open pools
    init_pools()
    assert get_oltp_pool() is oltp_pool_1
    assert get_dw_pool() is dw_pool_1

    # Generator dependencies yield working connections
    oltp_gen = get_oltp_conn()
    try:
        conn = next(oltp_gen)
        assert conn.execute("SELECT current_database()").fetchone()[0] == "techretail_oltp"
    finally:
        oltp_gen.close()

    dw_gen = get_dw_conn()
    try:
        conn = next(dw_gen)
        assert conn.execute("SELECT current_database()").fetchone()[0] == "techretail_dw"
    finally:
        dw_gen.close()

    # Safe repeated close
    close_pools()
    close_pools()


def test_cors_preflight_allows_configured_origin_and_blocks_unknown(client):
    allowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"

    blocked = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


def test_health_endpoint_returns_503_degraded_when_db_unreachable():
    from app.config import Settings, get_settings
    from app.db import close_pools
    from app.main import create_app

    close_pools()
    bad_settings = Settings(
        oltp_dsn="postgresql://techretail:techretail_pass@127.0.0.1:1/techretail_oltp",
        dw_dsn=get_settings().dw_dsn,
    )
    degraded_app = create_app(bad_settings)
    with TestClient(degraded_app) as test_client:
        resp = test_client.get("/api/v1/health")

    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["oltp_ok"] is False
    assert body["dw_ok"] is True
    assert isinstance(body["fact_sales_count"], int)


def test_health_endpoint_returns_503_within_3s_when_both_dbs_unreachable():
    from app.config import Settings
    from app.db import close_pools
    from app.main import create_app

    close_pools()
    bad_settings = Settings(
        oltp_dsn="postgresql://techretail:techretail_pass@127.0.0.1:1/techretail_oltp",
        dw_dsn="postgresql://techretail:techretail_pass@127.0.0.1:1/techretail_dw",
    )
    degraded_app = create_app(bad_settings)
    with TestClient(degraded_app) as test_client:
        started = time.monotonic()
        resp = test_client.get("/api/v1/health")
        elapsed = time.monotonic() - started

    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "degraded"
    assert body["oltp_ok"] is False
    assert body["dw_ok"] is False
    assert body["fact_sales_count"] == 0
    assert elapsed <= 3.0, f"Dual-DB degraded health took {elapsed:.2f}s (> 3.0s)"

