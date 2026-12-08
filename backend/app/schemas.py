from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check payload reporting connectivity for both PostgreSQL databases."""

    status: Literal["ok", "degraded"]
    oltp_ok: bool
    dw_ok: bool
    fact_sales_count: int
