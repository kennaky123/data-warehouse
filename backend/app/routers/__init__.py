"""FastAPI router exports for TechRetail Data Warehouse API."""

from app.routers.benchmark import router as benchmark_router
from app.routers.demo import router as demo_router
from app.routers.etl import router as etl_router
from app.routers.olap import router as olap_router
from app.routers.shop import router as shop_router

__all__ = [
    "benchmark_router",
    "demo_router",
    "etl_router",
    "olap_router",
    "shop_router",
]
