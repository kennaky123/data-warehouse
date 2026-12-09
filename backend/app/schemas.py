from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check payload reporting connectivity for both PostgreSQL databases."""

    status: Literal["ok", "degraded"]
    oltp_ok: bool
    dw_ok: bool
    fact_sales_count: int


class OlapQueryRequest(BaseModel):
    """Structured OLAP query request validated against a strict backend whitelist."""

    cube: Literal["sales", "inventory", "drill_across"]
    rows: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    measures: list[str] = Field(..., min_length=1)
    filters: dict[str, list[Any]] = Field(default_factory=dict)
    calendar_mode: Literal["CALENDAR", "FISCAL"] = "CALENDAR"
    olap_mode: Literal["STANDARD", "ROLLUP", "CUBE", "GROUPING_SETS", "WINDOW"] = "STANDARD"
    window_fn: Literal["NONE", "RANK", "MOV_AVG_3M", "YTD"] = "NONE"
    limit: int = Field(default=200, ge=1, le=5000)


class OlapQueryResponse(BaseModel):
    """Serialized OLAP query result alongside generated SQL, MDX, and routing metadata."""

    columns: list[str]
    rows: list[dict[str, Any]]
    executed_sql: str
    equivalent_mdx: str
    execution_ms: float
    source_layer: Literal["mart", "dw"]


class EmployeeTreeNode(BaseModel):
    """Recursive employee hierarchy node with personal, rolled-up team sales, and territory count."""

    employee_key: int
    employee_id: int
    employee_code: str
    full_name: str
    role_title: str
    manager_key: int | None
    depth: int
    team_size: int
    personal_net_sales_vnd: float
    team_net_sales_vnd: float
    territory_count: int
