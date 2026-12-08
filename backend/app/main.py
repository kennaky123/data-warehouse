from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.db import close_pools, get_dw_pool, get_oltp_pool, init_pools
from app.schemas import HealthResponse


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_pools(cfg)
        try:
            yield
        finally:
            close_pools()

    application = FastAPI(
        title="TechRetail Data Warehouse API",
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse | JSONResponse:
        oltp_ok = False
        try:
            with get_oltp_pool().connection(timeout=2.0) as conn:
                row = conn.execute("SELECT 1").fetchone()
                oltp_ok = bool(row and row[0] == 1)
        except Exception:
            oltp_ok = False

        dw_ok = False
        fact_sales_count = 0
        try:
            with get_dw_pool().connection(timeout=2.0) as conn:
                row = conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()
                fact_sales_count = int(row[0]) if row is not None else 0
                dw_ok = True
        except Exception:
            dw_ok = False
            fact_sales_count = 0

        payload = HealthResponse(
            status="ok" if (oltp_ok and dw_ok) else "degraded",
            oltp_ok=oltp_ok,
            dw_ok=dw_ok,
            fact_sales_count=fact_sales_count,
        )
        if payload.status == "ok":
            return payload
        return JSONResponse(status_code=503, content=payload.model_dump())

    return application


app = create_app()
