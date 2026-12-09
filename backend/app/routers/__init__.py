"""FastAPI router exports for TechRetail Data Warehouse API."""

from app.routers.demo import router as demo_router
from app.routers.shop import router as shop_router

__all__ = ["demo_router", "shop_router"]
