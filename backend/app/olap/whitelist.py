"""Strict whitelist metadata, MV catalog, and request validation for the ROLAP engine."""

from dataclasses import dataclass
from typing import Literal

from app.schemas import OlapQueryRequest


@dataclass(frozen=True)
class DimensionSpec:
    """Whitelisted OLAP dimension attribute mapped to DW tables and join keys."""

    key: str
    sql_expr_sales: str | None
    sql_expr_inventory: str | None
    joins_sales: tuple[str, ...]
    joins_inventory: tuple[str, ...]
    value_type: Literal["str", "int"]
    cubes: frozenset[str]
    time_hierarchy: Literal["CALENDAR", "FISCAL"] | None = None
    bridge: Literal["promo", "territory"] | None = None


@dataclass(frozen=True)
class MeasureSpec:
    """Whitelisted OLAP measure mapped to DW expressions and additivity rules."""

    key: str
    cubes: frozenset[str]
    sql_expr_dw: str
    sql_expr_weighted: str | None = None
    additivity: Literal["ADDITIVE", "SEMI_ADDITIVE", "NON_ADDITIVE"] = "ADDITIVE"


@dataclass(frozen=True)
class MvSpec:
    """Materialized View routing metadata in the mart schema."""

    name: str
    cube: Literal["sales", "inventory"]
    dimensions: frozenset[str]
    measures: dict[str, str]
    requires_any_dim: frozenset[str] | None = None
    forbidden_with_region: bool = False
    requires_all_dims_or_pinned_filters: frozenset[str] | None = None


@dataclass(frozen=True)
class ValidatedOlapPlan:
    """Normalized and whitelist-validated OLAP query plan."""

    cube: Literal["sales", "inventory", "drill_across"]
    rows: tuple[str, ...]
    columns: tuple[str, ...]
    all_dims: tuple[str, ...]
    measures: tuple[str, ...]
    filters: dict[str, list[str | int]]
    calendar_mode: Literal["CALENDAR", "FISCAL"]
    olap_mode: Literal["STANDARD", "ROLLUP", "CUBE", "GROUPING_SETS", "WINDOW"]
    window_fn: Literal["NONE", "RANK", "MOV_AVG_3M", "YTD"]
    limit: int


SALES_JOIN_ORDER: tuple[str, ...] = (
    "time",
    "product",
    "subcategory",
    "category",
    "supplier",
    "geography",
    "customer",
    "channel",
    "employee",
    "promo_bridge",
    "promotion",
    "territory_bridge",
    "territory_geo",
)

INVENTORY_JOIN_ORDER: tuple[str, ...] = (
    "time",
    "product",
    "subcategory",
    "category",
    "supplier",
    "warehouse",
    "geography",
)

TIME_ORDER: tuple[str, ...] = (
    "calendar_year",
    "fiscal_year",
    "calendar_quarter",
    "fiscal_quarter",
    "calendar_month",
    "fiscal_month",
)

YEAR_DIMS: frozenset[str] = frozenset({"calendar_year", "fiscal_year"})

FISCAL_TIME_MAP: dict[str, str] = {
    "calendar_year": "fiscal_year",
    "calendar_quarter": "fiscal_quarter",
    "calendar_month": "fiscal_month",
}

_ALL_CUBES = frozenset({"sales", "inventory", "drill_across"})
_SALES_ONLY = frozenset({"sales"})
_INVENTORY_ONLY = frozenset({"inventory"})
_SALES_DRILL = frozenset({"sales", "drill_across"})
_INV_DRILL = frozenset({"inventory", "drill_across"})

DIMENSIONS: dict[str, DimensionSpec] = {
    # Time (6) — Calendar & Fiscal alternative hierarchies
    "calendar_year": DimensionSpec(
        key="calendar_year",
        sql_expr_sales="t.calendar_year",
        sql_expr_inventory="t.calendar_year",
        joins_sales=("time",),
        joins_inventory=("time",),
        value_type="int",
        cubes=_ALL_CUBES,
        time_hierarchy="CALENDAR",
    ),
    "calendar_quarter": DimensionSpec(
        key="calendar_quarter",
        sql_expr_sales="t.calendar_quarter",
        sql_expr_inventory="t.calendar_quarter",
        joins_sales=("time",),
        joins_inventory=("time",),
        value_type="int",
        cubes=_ALL_CUBES,
        time_hierarchy="CALENDAR",
    ),
    "calendar_month": DimensionSpec(
        key="calendar_month",
        sql_expr_sales="t.calendar_month",
        sql_expr_inventory="t.calendar_month",
        joins_sales=("time",),
        joins_inventory=("time",),
        value_type="int",
        cubes=_ALL_CUBES,
        time_hierarchy="CALENDAR",
    ),
    "fiscal_year": DimensionSpec(
        key="fiscal_year",
        sql_expr_sales="t.fiscal_year",
        sql_expr_inventory="t.fiscal_year",
        joins_sales=("time",),
        joins_inventory=("time",),
        value_type="int",
        cubes=_ALL_CUBES,
        time_hierarchy="FISCAL",
    ),
    "fiscal_quarter": DimensionSpec(
        key="fiscal_quarter",
        sql_expr_sales="t.fiscal_quarter",
        sql_expr_inventory="t.fiscal_quarter",
        joins_sales=("time",),
        joins_inventory=("time",),
        value_type="int",
        cubes=_ALL_CUBES,
        time_hierarchy="FISCAL",
    ),
    "fiscal_month": DimensionSpec(
        key="fiscal_month",
        sql_expr_sales="t.fiscal_month",
        sql_expr_inventory="t.fiscal_month",
        joins_sales=("time",),
        joins_inventory=("time",),
        value_type="int",
        cubes=_ALL_CUBES,
        time_hierarchy="FISCAL",
    ),
    # Product Snowflaked Balanced + Parallel Supplier Hierarchy (8)
    "category_name": DimensionSpec(
        key="category_name",
        sql_expr_sales="c.category_name",
        sql_expr_inventory="c.category_name",
        joins_sales=("product", "subcategory", "category"),
        joins_inventory=("product", "subcategory", "category"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "subcategory_name": DimensionSpec(
        key="subcategory_name",
        sql_expr_sales="s.subcategory_name",
        sql_expr_inventory="s.subcategory_name",
        joins_sales=("product", "subcategory"),
        joins_inventory=("product", "subcategory"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "product_name": DimensionSpec(
        key="product_name",
        sql_expr_sales="p.product_name",
        sql_expr_inventory="p.product_name",
        joins_sales=("product",),
        joins_inventory=("product",),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "sku": DimensionSpec(
        key="sku",
        sql_expr_sales="p.sku",
        sql_expr_inventory="p.sku",
        joins_sales=("product",),
        joins_inventory=("product",),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "brand": DimensionSpec(
        key="brand",
        sql_expr_sales="p.brand",
        sql_expr_inventory="p.brand",
        joins_sales=("product",),
        joins_inventory=("product",),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "supplier_name": DimensionSpec(
        key="supplier_name",
        sql_expr_sales="sup.supplier_name",
        sql_expr_inventory="sup.supplier_name",
        joins_sales=("product", "supplier"),
        joins_inventory=("product", "supplier"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "origin_country": DimensionSpec(
        key="origin_country",
        sql_expr_sales="sup.origin_country",
        sql_expr_inventory="sup.origin_country",
        joins_sales=("product", "supplier"),
        joins_inventory=("product", "supplier"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "origin_region": DimensionSpec(
        key="origin_region",
        sql_expr_sales="sup.origin_region",
        sql_expr_inventory="sup.origin_region",
        joins_sales=("product", "supplier"),
        joins_inventory=("product", "supplier"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    # Conformed Geography (4)
    "region_name": DimensionSpec(
        key="region_name",
        sql_expr_sales="g.region_name",
        sql_expr_inventory="g.region_name",
        joins_sales=("geography",),
        joins_inventory=("warehouse", "geography"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "province_name": DimensionSpec(
        key="province_name",
        sql_expr_sales="g.province_name",
        sql_expr_inventory="g.province_name",
        joins_sales=("geography",),
        joins_inventory=("warehouse", "geography"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "city_name": DimensionSpec(
        key="city_name",
        sql_expr_sales="g.city_name",
        sql_expr_inventory="g.city_name",
        joins_sales=("geography",),
        joins_inventory=("warehouse", "geography"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    "country_name": DimensionSpec(
        key="country_name",
        sql_expr_sales="g.country_name",
        sql_expr_inventory="g.country_name",
        joins_sales=("geography",),
        joins_inventory=("warehouse", "geography"),
        value_type="str",
        cubes=_ALL_CUBES,
    ),
    # Generalized Customer Hierarchy B2C/B2B + SCD2 (7)
    "customer_type": DimensionSpec(
        key="customer_type",
        sql_expr_sales="cu.customer_type",
        sql_expr_inventory=None,
        joins_sales=("customer",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "age_group": DimensionSpec(
        key="age_group",
        sql_expr_sales="cu.age_group",
        sql_expr_inventory=None,
        joins_sales=("customer",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "profession": DimensionSpec(
        key="profession",
        sql_expr_sales="cu.profession",
        sql_expr_inventory=None,
        joins_sales=("customer",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "industry": DimensionSpec(
        key="industry",
        sql_expr_sales="cu.industry",
        sql_expr_inventory=None,
        joins_sales=("customer",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "company_size": DimensionSpec(
        key="company_size",
        sql_expr_sales="cu.company_size",
        sql_expr_inventory=None,
        joins_sales=("customer",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "customer_segment": DimensionSpec(
        key="customer_segment",
        sql_expr_sales="cu.customer_segment",
        sql_expr_inventory=None,
        joins_sales=("customer",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "loyalty_tier": DimensionSpec(
        key="loyalty_tier",
        sql_expr_sales="cu.loyalty_tier",
        sql_expr_inventory=None,
        joins_sales=("customer",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    # Channel (3)
    "channel_code": DimensionSpec(
        key="channel_code",
        sql_expr_sales="ch.channel_code",
        sql_expr_inventory=None,
        joins_sales=("channel",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "channel_name": DimensionSpec(
        key="channel_name",
        sql_expr_sales="ch.channel_name",
        sql_expr_inventory=None,
        joins_sales=("channel",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "channel_group": DimensionSpec(
        key="channel_group",
        sql_expr_sales="ch.channel_group",
        sql_expr_inventory=None,
        joins_sales=("channel",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    # Promotion M:N Bridge (3)
    "promo_code": DimensionSpec(
        key="promo_code",
        sql_expr_sales="pr.promo_code",
        sql_expr_inventory=None,
        joins_sales=("promo_bridge", "promotion"),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
        bridge="promo",
    ),
    "promo_type": DimensionSpec(
        key="promo_type",
        sql_expr_sales="pr.promo_type",
        sql_expr_inventory=None,
        joins_sales=("promo_bridge", "promotion"),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
        bridge="promo",
    ),
    "promo_name": DimensionSpec(
        key="promo_name",
        sql_expr_sales="pr.promo_name",
        sql_expr_inventory=None,
        joins_sales=("promo_bridge", "promotion"),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
        bridge="promo",
    ),
    # Employee & Nonstrict Territory Bridge (4)
    "employee_name": DimensionSpec(
        key="employee_name",
        sql_expr_sales="e.full_name",
        sql_expr_inventory=None,
        joins_sales=("employee",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "employee_code": DimensionSpec(
        key="employee_code",
        sql_expr_sales="e.employee_code",
        sql_expr_inventory=None,
        joins_sales=("employee",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "role_title": DimensionSpec(
        key="role_title",
        sql_expr_sales="e.role_title",
        sql_expr_inventory=None,
        joins_sales=("employee",),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
    ),
    "territory_city": DimensionSpec(
        key="territory_city",
        sql_expr_sales="tg.city_name",
        sql_expr_inventory=None,
        joins_sales=("territory_bridge", "territory_geo"),
        joins_inventory=(),
        value_type="str",
        cubes=_SALES_ONLY,
        bridge="territory",
    ),
    # Warehouse (2) — Inventory-only
    "warehouse_name": DimensionSpec(
        key="warehouse_name",
        sql_expr_sales=None,
        sql_expr_inventory="w.warehouse_name",
        joins_sales=(),
        joins_inventory=("warehouse",),
        value_type="str",
        cubes=_INVENTORY_ONLY,
    ),
    "warehouse_code": DimensionSpec(
        key="warehouse_code",
        sql_expr_sales=None,
        sql_expr_inventory="w.warehouse_code",
        joins_sales=(),
        joins_inventory=("warehouse",),
        value_type="str",
        cubes=_INVENTORY_ONLY,
    ),
}

MEASURES: dict[str, MeasureSpec] = {
    "net_sales_vnd": MeasureSpec(
        key="net_sales_vnd",
        cubes=_SALES_DRILL,
        sql_expr_dw="ROUND(COALESCE(SUM(f.net_sales_vnd), 0)::NUMERIC, 2)",
        sql_expr_weighted="ROUND(COALESCE(SUM(f.net_sales_vnd * {w}), 0)::NUMERIC, 2)",
        additivity="ADDITIVE",
    ),
    "gross_profit_vnd": MeasureSpec(
        key="gross_profit_vnd",
        cubes=_SALES_DRILL,
        sql_expr_dw="ROUND(COALESCE(SUM(f.gross_profit_vnd), 0)::NUMERIC, 2)",
        sql_expr_weighted="ROUND(COALESCE(SUM(f.gross_profit_vnd * {w}), 0)::NUMERIC, 2)",
        additivity="ADDITIVE",
    ),
    "quantity": MeasureSpec(
        key="quantity",
        cubes=_SALES_DRILL,
        sql_expr_dw="COALESCE(SUM(f.quantity), 0)",
        sql_expr_weighted="ROUND(COALESCE(SUM(f.quantity * {w}), 0)::NUMERIC, 2)",
        additivity="ADDITIVE",
    ),
    "line_count": MeasureSpec(
        key="line_count",
        cubes=_SALES_DRILL,
        sql_expr_dw="COUNT(*)",
        sql_expr_weighted="ROUND(COALESCE(SUM({w}), 0)::NUMERIC, 2)",
        additivity="ADDITIVE",
    ),
    "avg_order_value": MeasureSpec(
        key="avg_order_value",
        cubes=_SALES_ONLY,
        sql_expr_dw="ROUND(COALESCE(SUM(f.net_sales_vnd), 0)::NUMERIC / NULLIF(COUNT(DISTINCT f.order_no), 0), 2)",
        sql_expr_weighted="ROUND(COALESCE(SUM(f.net_sales_vnd * {w}), 0)::NUMERIC / NULLIF(COUNT(DISTINCT f.order_no), 0), 2)",
        additivity="NON_ADDITIVE",
    ),
    "discount_rate": MeasureSpec(
        key="discount_rate",
        cubes=_SALES_ONLY,
        sql_expr_dw="ROUND(COALESCE(SUM(f.discount_amount_vnd), 0)::NUMERIC / NULLIF(SUM(f.gross_amount_vnd), 0), 4)",
        sql_expr_weighted="ROUND(COALESCE(SUM(f.discount_amount_vnd * {w}), 0)::NUMERIC / NULLIF(SUM(f.gross_amount_vnd * {w}), 0), 4)",
        additivity="NON_ADDITIVE",
    ),
    "gross_margin_pct": MeasureSpec(
        key="gross_margin_pct",
        cubes=_SALES_ONLY,
        sql_expr_dw="ROUND(COALESCE(SUM(f.gross_profit_vnd), 0)::NUMERIC / NULLIF(SUM(f.net_sales_vnd), 0), 4)",
        sql_expr_weighted="ROUND(COALESCE(SUM(f.gross_profit_vnd * {w}), 0)::NUMERIC / NULLIF(SUM(f.net_sales_vnd * {w}), 0), 4)",
        additivity="NON_ADDITIVE",
    ),
    "ending_stock_qty": MeasureSpec(
        key="ending_stock_qty",
        cubes=_INV_DRILL,
        sql_expr_dw="COALESCE(SUM(inv.quantity_on_hand), 0)",
        additivity="SEMI_ADDITIVE",
    ),
    "ending_stock_value_vnd": MeasureSpec(
        key="ending_stock_value_vnd",
        cubes=_INV_DRILL,
        sql_expr_dw="ROUND(COALESCE(SUM(inv.inventory_value_vnd), 0)::NUMERIC, 2)",
        additivity="SEMI_ADDITIVE",
    ),
    "stock_turnover_ratio": MeasureSpec(
        key="stock_turnover_ratio",
        cubes=frozenset({"drill_across"}),
        sql_expr_dw="",
        additivity="NON_ADDITIVE",
    ),
}

MV_SPECS: tuple[MvSpec, ...] = (
    MvSpec(
        name="mart.mv_sales_monthly_category_region",
        cube="sales",
        dimensions=frozenset(
            {
                "calendar_year",
                "calendar_month",
                "fiscal_year",
                "fiscal_quarter",
                "category_name",
                "region_name",
                "channel_code",
            }
        ),
        measures={
            "net_sales_vnd": "ROUND(COALESCE(SUM(mv.total_net_sales_vnd), 0)::NUMERIC, 2)",
            "gross_profit_vnd": "ROUND(COALESCE(SUM(mv.total_gross_profit_vnd), 0)::NUMERIC, 2)",
            "quantity": "COALESCE(SUM(mv.total_quantity), 0)",
            "line_count": "COALESCE(SUM(mv.line_count), 0)",
            "gross_margin_pct": "ROUND(COALESCE(SUM(mv.total_gross_profit_vnd), 0)::NUMERIC / NULLIF(SUM(mv.total_net_sales_vnd), 0), 4)",
        },
    ),
    MvSpec(
        name="mart.mv_sales_customer_segment_quarter",
        cube="sales",
        dimensions=frozenset(
            {
                "calendar_year",
                "calendar_quarter",
                "customer_type",
                "customer_segment",
                "loyalty_tier",
                "region_name",
            }
        ),
        requires_any_dim=frozenset(
            {
                "customer_type",
                "customer_segment",
                "loyalty_tier",
                "calendar_quarter",
            }
        ),
        forbidden_with_region=True,
        measures={
            "net_sales_vnd": "ROUND(COALESCE(SUM(mv.total_net_sales_vnd), 0)::NUMERIC, 2)",
            "gross_profit_vnd": "ROUND(COALESCE(SUM(mv.total_gross_profit_vnd), 0)::NUMERIC, 2)",
            "quantity": "COALESCE(SUM(mv.total_quantity), 0)",
            "avg_order_value": "ROUND(COALESCE(SUM(mv.total_net_sales_vnd), 0)::NUMERIC / NULLIF(SUM(mv.order_count), 0), 2)",
            "gross_margin_pct": "ROUND(COALESCE(SUM(mv.total_gross_profit_vnd), 0)::NUMERIC / NULLIF(SUM(mv.total_net_sales_vnd), 0), 4)",
        },
    ),
    MvSpec(
        name="mart.mv_inventory_monthly_summary",
        cube="inventory",
        dimensions=frozenset(
            {
                "calendar_year",
                "calendar_month",
                "category_name",
                "warehouse_name",
                "region_name",
            }
        ),
        requires_all_dims_or_pinned_filters=frozenset({"calendar_year", "calendar_month"}),
        measures={
            "ending_stock_qty": "COALESCE(SUM(mv.ending_on_hand), 0)",
            "ending_stock_value_vnd": "ROUND(COALESCE(SUM(mv.ending_inventory_value_vnd), 0)::NUMERIC, 2)",
        },
    ),
)


def _dedup_preserve(items: list[str]) -> tuple[str, ...]:
    """Deduplicate string keys while preserving their first-seen order."""
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return tuple(ordered)


_PG_INT4_MIN = -2_147_483_648
_PG_INT4_MAX = 2_147_483_647


def validate_pg_int4(val: object, field_name: str) -> int:
    """Validate and coerce a value to a PostgreSQL 32-bit signed integer."""
    if isinstance(val, (bool, float)):
        raise ValueError(f"'{field_name}' expects integer values, got {val!r}")
    try:
        parsed = int(val)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"'{field_name}' expects integer values, got {val!r}") from exc
    if parsed < _PG_INT4_MIN or parsed > _PG_INT4_MAX:
        raise ValueError(
            f"'{field_name}' integer {parsed} is out of PostgreSQL INT4 range [{_PG_INT4_MIN}, {_PG_INT4_MAX}]"
        )
    return parsed


def _coerce_filter_values(dim: DimensionSpec, raw_vals: list[object]) -> list[str | int]:
    """Validate and coerce filter values according to the whitelisted dimension type."""
    coerced: list[str | int] = []
    for val in raw_vals:
        if dim.value_type == "int":
            coerced.append(validate_pg_int4(val, dim.key))
        else:
            if val is None:
                raise ValueError(f"Filter '{dim.key}' does not allow null values")
            coerced.append(str(val))
    return coerced


def validate_olap_request(req: OlapQueryRequest) -> ValidatedOlapPlan:
    """Validate an OlapQueryRequest against DIMENSIONS, MEASURES, and cube/mode rules."""
    if not req.measures:
        raise ValueError("At least one measure is required")

    remap = FISCAL_TIME_MAP if req.calendar_mode == "FISCAL" else {}

    mapped_rows = [remap.get(k, k) for k in req.rows]
    mapped_cols = [remap.get(k, k) for k in req.columns]

    rows = _dedup_preserve(mapped_rows)
    row_set = set(rows)
    columns = tuple(k for k in _dedup_preserve(mapped_cols) if k not in row_set)
    all_dims = rows + columns

    for dim_key in all_dims:
        spec = DIMENSIONS.get(dim_key)
        if spec is None:
            raise ValueError(f"Dimension '{dim_key}' is not in the OLAP whitelist")
        if req.cube not in spec.cubes:
            raise ValueError(f"Dimension '{dim_key}' is not supported on cube '{req.cube}'")

    measures = _dedup_preserve(req.measures)
    for m_key in measures:
        mspec = MEASURES.get(m_key)
        if mspec is None:
            raise ValueError(f"Measure '{m_key}' is not in the OLAP whitelist")
        if req.cube not in mspec.cubes:
            raise ValueError(f"Measure '{m_key}' is not supported on cube '{req.cube}'")

    normalized_filters: dict[str, list[str | int]] = {}
    seen_filter_keys: set[str] = set()
    for raw_key, raw_vals in req.filters.items():
        mapped_key = remap.get(raw_key, raw_key)
        spec = DIMENSIONS.get(mapped_key)
        if spec is None:
            raise ValueError(f"Filter dimension '{raw_key}' is not in the OLAP whitelist")
        if req.cube not in spec.cubes:
            raise ValueError(f"Filter dimension '{raw_key}' is not supported on cube '{req.cube}'")
        if mapped_key in seen_filter_keys:
            raise ValueError(f"Conflicting filters map to '{mapped_key}' under calendar_mode='{req.calendar_mode}'")
        seen_filter_keys.add(mapped_key)
        if not raw_vals:
            continue
        normalized_filters[mapped_key] = _coerce_filter_values(spec, raw_vals)

    if req.olap_mode in ("ROLLUP", "CUBE", "GROUPING_SETS"):
        if not all_dims:
            raise ValueError(f"olap_mode='{req.olap_mode}' requires at least one row or column dimension")
        if len(all_dims) > 31:
            raise ValueError("PostgreSQL GROUPING() supports at most 31 dimensions")
    if req.olap_mode == "CUBE" and len(all_dims) > 6:
        raise ValueError("olap_mode='CUBE' is capped at 6 dimensions to prevent combinatorial explosion")

    if req.olap_mode == "WINDOW" and req.window_fn == "NONE":
        raise ValueError("olap_mode='WINDOW' requires window_fn != 'NONE'")
    if req.olap_mode != "WINDOW" and req.window_fn != "NONE":
        raise ValueError("window_fn may only be set when olap_mode='WINDOW'")

    if req.window_fn in ("MOV_AVG_3M", "YTD"):
        if not any(DIMENSIONS[d].time_hierarchy is not None for d in all_dims):
            raise ValueError(f"window_fn='{req.window_fn}' requires at least one time dimension in rows or columns")

    return ValidatedOlapPlan(
        cube=req.cube,
        rows=rows,
        columns=columns,
        all_dims=all_dims,
        measures=measures,
        filters=normalized_filters,
        calendar_mode=req.calendar_mode,
        olap_mode=req.olap_mode,
        window_fn=req.window_fn,
        limit=req.limit,
    )
