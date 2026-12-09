"""Whitelisted SQL/OLAP query builder, MV auto-router, and recursive employee tree."""

from decimal import Decimal
import itertools
import time
from typing import Any, Callable

import psycopg

from app.olap.whitelist import (
    DIMENSIONS,
    INVENTORY_JOIN_ORDER,
    MEASURES,
    MV_SPECS,
    SALES_JOIN_ORDER,
    TIME_ORDER,
    YEAR_DIMS,
    MvSpec,
    ValidatedOlapPlan,
    validate_olap_request,
    validate_pg_int4,
)
from app.schemas import OlapQueryRequest, OlapQueryResponse

_SALES_JOIN_SQL: dict[str, str] = {
    "time": "JOIN dw.dim_time t ON f.order_date_key = t.time_key",
    "product": "JOIN dw.dim_product p ON f.product_key = p.product_key",
    "subcategory": "JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key",
    "category": "JOIN dw.dim_category c ON s.category_key = c.category_key",
    "supplier": "JOIN dw.dim_supplier sup ON p.supplier_key = sup.supplier_key",
    "geography": "JOIN dw.dim_geography g ON f.shipping_city_key = g.city_key",
    "customer": "JOIN dw.dim_customer cu ON f.customer_key = cu.customer_key",
    "channel": "JOIN dw.dim_channel ch ON f.channel_key = ch.channel_key",
    "employee": "JOIN dw.dim_employee e ON f.employee_key = e.employee_key",
    "promo_bridge": "JOIN dw.bridge_order_promotion bp ON f.sales_fact_key = bp.sales_fact_key AND f.order_date_key = bp.order_date_key",
    "promotion": "JOIN dw.dim_promotion pr ON bp.promotion_key = pr.promotion_key",
    "territory_bridge": "JOIN dw.bridge_employee_territory bet ON f.employee_key = bet.employee_key",
    "territory_geo": "JOIN dw.dim_geography tg ON bet.city_key = tg.city_key",
}

_INVENTORY_JOIN_SQL: dict[str, str] = {
    "time": "JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key",
    "product": "JOIN dw.dim_product p ON inv.product_key = p.product_key",
    "subcategory": "JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key",
    "category": "JOIN dw.dim_category c ON s.category_key = c.category_key",
    "supplier": "JOIN dw.dim_supplier sup ON p.supplier_key = sup.supplier_key",
    "warehouse": "JOIN dw.dim_warehouse w ON inv.warehouse_key = w.warehouse_key",
    "geography": "JOIN dw.dim_geography g ON w.city_key = g.city_key",
}

_DRILL_SALES_MEASURES: frozenset[str] = frozenset({"net_sales_vnd", "gross_profit_vnd", "quantity", "line_count"})
_DRILL_INV_MEASURES: frozenset[str] = frozenset({"ending_stock_qty", "ending_stock_value_vnd"})


def _normalize_value(val: Any) -> Any:
    """Convert PostgreSQL Decimal values to JSON-safe Python floats."""
    if isinstance(val, Decimal):
        return float(val)
    return val


def _build_equivalent_mdx(req: OlapQueryRequest) -> str:
    """Call Task 8 MDX translator when present, otherwise return an explicit placeholder."""
    try:
        from app.olap.mdx_translator import translate_to_mdx  # type: ignore[import-not-found]
    except ImportError:
        return f"-- Equivalent MDX pending Task 8 translator (cube={req.cube})"
    return str(translate_to_mdx(req))


def _collect_joins(
    keys: set[str],
    order: tuple[str, ...],
    attr_name: str,
    exclude: set[str] | None = None,
) -> list[str]:
    """Collect minimal dependency-ordered join keys for selected dimensions and filters."""
    needed: set[str] = set()
    for key in keys:
        joins: tuple[str, ...] = getattr(DIMENSIONS[key], attr_name)
        needed.update(joins)
    if exclude:
        needed -= exclude
    return [j for j in order if j in needed]


def _build_filter_clauses(
    filters: dict[str, list[str | int]],
    expr_fn: Callable[[str], str],
) -> tuple[list[str], list[Any]]:
    """Build parameterized `= ANY(%s::...)` WHERE clauses and ordered parameter list."""
    clauses: list[str] = []
    params: list[Any] = []
    for key, vals in filters.items():
        if not vals:
            continue
        pg_type = "int[]" if DIMENSIONS[key].value_type == "int" else "text[]"
        clauses.append(f"{expr_fn(key)} = ANY(%s::{pg_type})")
        params.append(list(vals))
    return clauses, params


def _build_group_by_clause(
    dim_exprs: list[str],
    olap_mode: str,
) -> tuple[str, str | None]:
    """Build GROUP BY clause (STANDARD/ROLLUP/CUBE/GROUPING_SETS) and optional bitmask expr."""
    if not dim_exprs:
        return "", None
    joined = ", ".join(dim_exprs)
    if olap_mode == "ROLLUP":
        return f"GROUP BY ROLLUP ({joined})", f"GROUPING({joined}) AS grouping_bitmask"
    if olap_mode == "CUBE":
        return f"GROUP BY CUBE ({joined})", f"GROUPING({joined}) AS grouping_bitmask"
    if olap_mode == "GROUPING_SETS":
        if len(dim_exprs) == 1:
            sets = [f"({dim_exprs[0]})", "()"]
        else:
            sets = [f"({joined})"] + [f"({expr})" for expr in dim_exprs] + ["()"]
        return f"GROUP BY GROUPING SETS ({', '.join(sets)})", f"GROUPING({joined}) AS grouping_bitmask"
    return f"GROUP BY {joined}", None


def _build_order_by_clause(dim_exprs: list[str], has_bitmask: bool) -> str:
    """Build deterministic ORDER BY clause placing detailed rows before subtotals."""
    if not dim_exprs:
        return ""
    parts: list[str] = []
    if has_bitmask:
        parts.append("grouping_bitmask ASC")
    parts.extend(f"{expr} ASC NULLS LAST" for expr in dim_exprs)
    return "ORDER BY " + ", ".join(parts)


def _wrap_window_over_base(
    ctes: list[str],
    base_select_sql: str,
    plan: ValidatedOlapPlan,
) -> str:
    """Wrap an aggregated query as `base_agg` and project WINDOW analytics columns."""
    target = plan.measures[0]
    time_dims = [d for d in TIME_ORDER if d in plan.all_dims]
    non_time_dims = [d for d in plan.all_dims if DIMENSIONS[d].time_hierarchy is None]

    if plan.window_fn == "MOV_AVG_3M":
        part = (
            f"PARTITION BY {', '.join(f'base.{d}' for d in non_time_dims)} "
            if non_time_dims
            else ""
        )
        order = ", ".join(f"base.{d} ASC" for d in time_dims)
        win_selects = [
            f"ROUND(AVG(base.{target}) OVER ({part}ORDER BY {order} "
            "ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)::NUMERIC, 2) AS mov_avg_3m"
        ]
        outer_order_cols = [f"base.{d} ASC" for d in non_time_dims] + [f"base.{d} ASC" for d in time_dims]
    elif plan.window_fn == "YTD":
        year_dims = [d for d in time_dims if d in YEAR_DIMS]
        sub_year_dims = [d for d in time_dims if d not in YEAR_DIMS]
        part_cols = non_time_dims + year_dims
        part = (
            f"PARTITION BY {', '.join(f'base.{d}' for d in part_cols)} "
            if part_cols
            else ""
        )
        order_cols = sub_year_dims if sub_year_dims else time_dims
        order = ", ".join(f"base.{d} ASC" for d in order_cols)
        win_selects = [
            f"ROUND(SUM(base.{target}) OVER ({part}ORDER BY {order} "
            "ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)::NUMERIC, 2) AS ytd_total"
        ]
        outer_order_cols = [f"base.{d} ASC" for d in non_time_dims] + [f"base.{d} ASC" for d in time_dims]
    elif plan.window_fn == "RANK":
        part_dims = [plan.all_dims[0]] if len(plan.all_dims) > 1 else []
        part = (
            f"PARTITION BY {', '.join(f'base.{d}' for d in part_dims)} "
            if part_dims
            else ""
        )
        win_selects = [
            f"RANK() OVER ({part}ORDER BY base.{target} DESC NULLS LAST) AS rank_pos",
            f"ROUND(base.{target}::NUMERIC / NULLIF(SUM(base.{target}) OVER ({part}), 0), 4) AS share_of_partition",
        ]
        remaining_dims = [d for d in plan.all_dims if d not in part_dims]
        outer_order_cols = (
            [f"base.{d} ASC" for d in part_dims]
            + ["rank_pos ASC"]
            + [f"base.{d} ASC" for d in remaining_dims]
        )
    else:
        raise ValueError(f"Unsupported window_fn '{plan.window_fn}'")

    all_ctes = list(ctes) + [f"base_agg AS (\n{base_select_sql}\n)"]
    order_sql = f"\nORDER BY {', '.join(outer_order_cols)}" if outer_order_cols else ""
    return (
        "WITH "
        + ",\n".join(all_ctes)
        + "\nSELECT base.*, "
        + ", ".join(win_selects)
        + "\nFROM base_agg base"
        + order_sql
        + "\nLIMIT %s"
    )


def _select_mv(plan: ValidatedOlapPlan) -> MvSpec | None:
    """Choose the first eligible Materialized View for STANDARD non-window queries."""
    if plan.olap_mode != "STANDARD" or plan.window_fn != "NONE":
        return None
    if plan.cube not in ("sales", "inventory"):
        return None

    dim_set = set(plan.all_dims)
    filter_set = set(plan.filters.keys())
    all_touched = dim_set | filter_set
    measure_set = set(plan.measures)

    for mv in MV_SPECS:
        if mv.cube != plan.cube:
            continue
        if not all_touched.issubset(mv.dimensions):
            continue
        if not measure_set.issubset(mv.measures.keys()):
            continue
        if mv.forbidden_with_region and "region_name" in all_touched:
            continue
        if mv.requires_any_dim is not None and not (all_touched & mv.requires_any_dim):
            continue
        if mv.requires_all_dims_or_pinned_filters is not None:
            if not all(
                (req_d in dim_set) or (len(plan.filters.get(req_d, [])) == 1)
                for req_d in mv.requires_all_dims_or_pinned_filters
            ):
                continue
        return mv
    return None


def _compile_mv_query(plan: ValidatedOlapPlan, mv: MvSpec) -> tuple[str, list[Any], str]:
    """Compile a parameterized SELECT against a pre-aggregated mart Materialized View."""
    dim_cols = [f"mv.{d}" for d in plan.all_dims]
    select_parts = [f"mv.{d} AS {d}" for d in plan.all_dims] + [
        f"{mv.measures[m]} AS {m}" for m in plan.measures
    ]
    where_clauses, params = _build_filter_clauses(plan.filters, lambda k: f"mv.{k}")
    where_sql = f"\nWHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    group_sql = f"\nGROUP BY {', '.join(dim_cols)}" if dim_cols else ""
    order_sql = f"\nORDER BY {', '.join(f'{c} ASC' for c in dim_cols)}" if dim_cols else ""
    params.append(plan.limit)
    sql = (
        f"SELECT {', '.join(select_parts)}\n"
        f"FROM {mv.name} mv"
        f"{where_sql}"
        f"{group_sql}"
        f"{order_sql}\n"
        "LIMIT %s"
    )
    return sql, params, "mart"


def _compile_sales_dw_query(plan: ValidatedOlapPlan) -> tuple[str, list[Any], str]:
    """Compile a parameterized ROLAP query over dw.fact_sales and joined dimensions."""
    touched_dims = set(plan.all_dims) | set(plan.filters.keys())
    join_keys = _collect_joins(touched_dims, SALES_JOIN_ORDER, "joins_sales")
    join_set = set(join_keys)

    has_promo = "promo_bridge" in join_set
    has_terr = "territory_bridge" in join_set
    if has_promo and has_terr:
        weight_expr: str | None = "(bp.weight_factor * bet.weight_factor)"
    elif has_promo:
        weight_expr = "bp.weight_factor"
    elif has_terr:
        weight_expr = "bet.weight_factor"
    else:
        weight_expr = None

    dim_exprs = [DIMENSIONS[d].sql_expr_sales for d in plan.all_dims]
    assert all(e is not None for e in dim_exprs)
    dim_expr_list = [str(e) for e in dim_exprs]

    select_parts = [f"{DIMENSIONS[d].sql_expr_sales} AS {d}" for d in plan.all_dims]
    for m in plan.measures:
        mspec = MEASURES[m]
        if weight_expr is not None and mspec.sql_expr_weighted is not None:
            m_expr = mspec.sql_expr_weighted.format(w=weight_expr)
        else:
            m_expr = mspec.sql_expr_dw
        select_parts.append(f"{m_expr} AS {m}")

    is_window = plan.olap_mode == "WINDOW"
    effective_group_mode = "STANDARD" if is_window else plan.olap_mode
    group_sql, bitmask_expr = _build_group_by_clause(dim_expr_list, effective_group_mode)
    if bitmask_expr is not None:
        select_parts.append(bitmask_expr)

    joins_sql = "\n".join(_SALES_JOIN_SQL[j] for j in join_keys)
    where_clauses, params = _build_filter_clauses(
        plan.filters, lambda k: str(DIMENSIONS[k].sql_expr_sales)
    )

    lines = [
        f"SELECT {', '.join(select_parts)}",
        "FROM dw.fact_sales f",
    ]
    if joins_sql:
        lines.append(joins_sql)
    if where_clauses:
        lines.append("WHERE " + " AND ".join(where_clauses))
    if group_sql:
        lines.append(group_sql)

    if is_window:
        base_sql = "\n".join(lines)
        sql = _wrap_window_over_base([], base_sql, plan)
        params.append(plan.limit)
        return sql, params, "dw"

    order_sql = _build_order_by_clause(dim_expr_list, has_bitmask=(bitmask_expr is not None))
    if order_sql:
        lines.append(order_sql)
    lines.append("LIMIT %s")
    params.append(plan.limit)
    return "\n".join(lines), params, "dw"


def _expand_grouping_sets(all_dims: tuple[str, ...], olap_mode: str) -> list[tuple[str, ...]]:
    """Expand ROLLUP, CUBE, or GROUPING_SETS into explicit dimension tuples."""
    if olap_mode == "ROLLUP":
        return [all_dims[:k] for k in range(len(all_dims), -1, -1)]
    if olap_mode == "CUBE":
        return [
            combo
            for r in range(len(all_dims), -1, -1)
            for combo in itertools.combinations(all_dims, r)
        ]
    if olap_mode == "GROUPING_SETS":
        if len(all_dims) == 1:
            return [all_dims, ()]
        return [all_dims] + [(d,) for d in all_dims] + [()]
    return [all_dims]


def _group_sets_by_time_scope(
    all_dims: tuple[str, ...],
    olap_mode: str,
) -> list[tuple[tuple[str, ...], list[tuple[str, ...]]]]:
    """Group expanded grouping sets by their active time-dimension subset."""
    time_dims = tuple(d for d in all_dims if DIMENSIONS[d].time_hierarchy is not None)
    grouped: dict[tuple[str, ...], list[tuple[str, ...]]] = {}
    for gset in _expand_grouping_sets(all_dims, olap_mode):
        t_scope = tuple(d for d in time_dims if d in gset)
        grouped.setdefault(t_scope, []).append(gset)
    return list(grouped.items())


def _build_scoped_grouping_branch(
    all_dims: tuple[str, ...],
    time_scope: tuple[str, ...],
    sets_for_scope: list[tuple[str, ...]],
    dim_expr_fn: Callable[[str], str],
    measure_selects: list[str],
    from_sql: str,
    where_clauses: list[str],
) -> str:
    """Build one time-scoped SELECT branch with exact GROUPING bitmask calculation."""
    n = len(all_dims)
    time_dims_set = {d for d in all_dims if DIMENSIONS[d].time_hierarchy is not None}
    time_scope_set = set(time_scope)
    non_time_in_scope = [
        d for d in all_dims if d not in time_dims_set and any(d in s for s in sets_for_scope)
    ]
    non_time_set = set(non_time_in_scope)

    select_parts: list[str] = []
    const_mask = 0
    bit_terms: list[str] = []
    for idx, d in enumerate(all_dims):
        bit_weight = 1 << (n - 1 - idx)
        if d in time_dims_set:
            if d in time_scope_set:
                select_parts.append(f"{dim_expr_fn(d)} AS {d}")
            else:
                select_parts.append(f"NULL::INT AS {d}")
                const_mask += bit_weight
        else:
            if d in non_time_set:
                select_parts.append(f"{dim_expr_fn(d)} AS {d}")
                bit_terms.append(f"(GROUPING({dim_expr_fn(d)}) * {bit_weight})")
            else:
                select_parts.append(f"NULL::TEXT AS {d}")
                const_mask += bit_weight

    select_parts.extend(measure_selects)
    if bit_terms:
        expr_parts = ([str(const_mask)] if const_mask else []) + bit_terms
        select_parts.append(f"({' + '.join(expr_parts)}) AS grouping_bitmask")
    else:
        select_parts.append(f"{const_mask} AS grouping_bitmask")

    lines = [f"SELECT {', '.join(select_parts)}", from_sql]
    if where_clauses:
        lines.append("WHERE " + " AND ".join(where_clauses))

    if time_scope or non_time_in_scope:
        gset_strs = []
        for gset in sets_for_scope:
            exprs = [dim_expr_fn(d) for d in all_dims if d in gset]
            gset_strs.append(f"({', '.join(exprs)})")
        lines.append(f"GROUP BY GROUPING SETS ({', '.join(gset_strs)})")

    return "\n".join(lines)


def _compile_inventory_dw_query(plan: ValidatedOlapPlan) -> tuple[str, list[Any], str]:
    """Compile a semi-additive inventory query using MAX(inv.snapshot_date_key) CTE."""
    time_dims = [d for d in plan.all_dims if DIMENSIONS[d].time_hierarchy is not None]
    time_filters = {k: v for k, v in plan.filters.items() if DIMENSIONS[k].time_hierarchy is not None}
    non_time_filters = {k: v for k, v in plan.filters.items() if DIMENSIONS[k].time_hierarchy is None}

    if plan.olap_mode in ("ROLLUP", "CUBE", "GROUPING_SETS") and time_dims:
        all_time_cols = [f"t.{d}" for d in time_dims]
        dates_where, time_params = _build_filter_clauses(
            time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
        )
        dates_where_sql = f"\n    WHERE {' AND '.join(dates_where)}" if dates_where else ""
        dates_cte = (
            "inv_dates AS (\n"
            f"    SELECT inv.snapshot_date_key, {', '.join(all_time_cols)}\n"
            "    FROM dw.fact_inventory_snapshot inv\n"
            "    JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key"
            f"{dates_where_sql}\n"
            ")"
        )

        scopes = _group_sets_by_time_scope(plan.all_dims, plan.olap_mode)
        ctes = [dates_cte]
        branches: list[str] = []
        params: list[Any] = list(time_params)

        measure_selects = [f"{MEASURES[m].sql_expr_dw} AS {m}" for m in plan.measures]
        for idx, (time_scope, sets_for_scope) in enumerate(scopes):
            ipe_name = f"inv_period_end_{idx}"
            t_cols = [f"inv.{d}" for d in time_scope]
            ipe_prefix = f"{', '.join(t_cols)}, " if t_cols else ""
            ipe_group = f"\n    GROUP BY {', '.join(t_cols)}" if t_cols else ""
            ctes.append(
                f"{ipe_name} AS (\n"
                f"    SELECT {ipe_prefix}MAX(inv.snapshot_date_key) AS last_snapshot_date_key\n"
                "    FROM inv_dates inv"
                f"{ipe_group}\n"
                ")"
            )

            active_non_time = {
                d for s in sets_for_scope for d in s if DIMENSIONS[d].time_hierarchy is None
            }
            join_keys = _collect_joins(
                set(time_scope) | active_non_time | set(non_time_filters.keys()),
                INVENTORY_JOIN_ORDER,
                "joins_inventory",
            )
            from_lines = [
                f"FROM {ipe_name} ipe",
                "JOIN dw.fact_inventory_snapshot inv ON inv.snapshot_date_key = ipe.last_snapshot_date_key",
            ] + [_INVENTORY_JOIN_SQL[j] for j in join_keys]
            non_time_clauses, non_time_params = _build_filter_clauses(
                non_time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
            )
            params.extend(non_time_params)

            branch_sql = _build_scoped_grouping_branch(
                plan.all_dims,
                time_scope,
                sets_for_scope,
                lambda k: str(DIMENSIONS[k].sql_expr_inventory),
                measure_selects,
                "\n".join(from_lines),
                non_time_clauses,
            )
            branches.append(f"(\n{branch_sql}\n)")

        order_sql = _build_order_by_clause(list(plan.all_dims), has_bitmask=True)
        params.append(plan.limit)
        sql = (
            "WITH "
            + ",\n".join(ctes)
            + "\n"
            + "\nUNION ALL\n".join(branches)
            + f"\n{order_sql}\nLIMIT %s"
        )
        return sql, params, "dw"

    time_selects = [f"t.{d}" for d in time_dims]
    ipe_select_prefix = f"{', '.join(time_selects)}, " if time_selects else ""
    ipe_where_clauses, time_params = _build_filter_clauses(
        time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
    )
    ipe_where_sql = f"\n    WHERE {' AND '.join(ipe_where_clauses)}" if ipe_where_clauses else ""
    ipe_group_sql = f"\n    GROUP BY {', '.join(time_selects)}" if time_selects else ""

    ipe_cte = (
        "inv_period_end AS (\n"
        f"    SELECT {ipe_select_prefix}MAX(inv.snapshot_date_key) AS last_snapshot_date_key\n"
        "    FROM dw.fact_inventory_snapshot inv\n"
        "    JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key"
        f"{ipe_where_sql}"
        f"{ipe_group_sql}\n"
        ")"
    )

    touched_for_joins = set(plan.all_dims) | set(non_time_filters.keys())
    join_keys = _collect_joins(touched_for_joins, INVENTORY_JOIN_ORDER, "joins_inventory")
    joins_sql = "\n".join(_INVENTORY_JOIN_SQL[j] for j in join_keys)

    dim_expr_list = [str(DIMENSIONS[d].sql_expr_inventory) for d in plan.all_dims]
    select_parts = [f"{DIMENSIONS[d].sql_expr_inventory} AS {d}" for d in plan.all_dims] + [
        f"{MEASURES[m].sql_expr_dw} AS {m}" for m in plan.measures
    ]

    is_window = plan.olap_mode == "WINDOW"
    effective_group_mode = "STANDARD" if is_window else plan.olap_mode
    group_sql, bitmask_expr = _build_group_by_clause(dim_expr_list, effective_group_mode)
    if bitmask_expr is not None:
        select_parts.append(bitmask_expr)

    non_time_clauses, non_time_params = _build_filter_clauses(
        non_time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
    )
    params: list[Any] = time_params + non_time_params

    lines = [
        f"SELECT {', '.join(select_parts)}",
        "FROM inv_period_end ipe",
        "JOIN dw.fact_inventory_snapshot inv ON inv.snapshot_date_key = ipe.last_snapshot_date_key",
    ]
    if joins_sql:
        lines.append(joins_sql)
    if non_time_clauses:
        lines.append("WHERE " + " AND ".join(non_time_clauses))
    if group_sql:
        lines.append(group_sql)

    if is_window:
        base_sql = "\n".join(lines)
        sql = _wrap_window_over_base([ipe_cte], base_sql, plan)
        params.append(plan.limit)
        return sql, params, "dw"

    order_sql = _build_order_by_clause(dim_expr_list, has_bitmask=(bitmask_expr is not None))
    if order_sql:
        lines.append(order_sql)
    lines.append("LIMIT %s")
    params.append(plan.limit)
    sql = f"WITH {ipe_cte}\n" + "\n".join(lines)
    return sql, params, "dw"


def _compile_drill_across_query(plan: ValidatedOlapPlan) -> tuple[str, list[Any], str]:
    """Compile a conformed FULL OUTER JOIN drill-across query across Sales & Inventory."""
    need_turnover = "stock_turnover_ratio" in plan.measures
    sales_measures = [m for m in plan.measures if m in _DRILL_SALES_MEASURES]
    inv_measures = [m for m in plan.measures if m in _DRILL_INV_MEASURES]

    touched = set(plan.all_dims) | set(plan.filters.keys())

    # 1. sales_agg CTE
    sales_joins = _collect_joins(touched, SALES_JOIN_ORDER, "joins_sales")
    sales_selects = [f"{DIMENSIONS[d].sql_expr_sales} AS {d}" for d in plan.all_dims]
    for m in sales_measures:
        sales_selects.append(f"{MEASURES[m].sql_expr_dw} AS {m}")
    if need_turnover:
        sales_selects.append("COALESCE(SUM(f.quantity), 0) AS _sold_qty")

    sales_where, sales_params = _build_filter_clauses(
        plan.filters, lambda k: str(DIMENSIONS[k].sql_expr_sales)
    )
    sales_group = (
        f"\n    GROUP BY {', '.join(str(DIMENSIONS[d].sql_expr_sales) for d in plan.all_dims)}"
        if plan.all_dims
        else ""
    )
    sales_joins_sql = ("\n    " + "\n    ".join(_SALES_JOIN_SQL[j] for j in sales_joins)) if sales_joins else ""
    sales_where_sql = f"\n    WHERE {' AND '.join(sales_where)}" if sales_where else ""
    sales_cte = (
        "sales_agg AS (\n"
        f"    SELECT {', '.join(sales_selects)}\n"
        "    FROM dw.fact_sales f"
        f"{sales_joins_sql}"
        f"{sales_where_sql}"
        f"{sales_group}\n"
        ")"
    )

    # 2. inv_period_end CTE (semi-additive guard)
    time_dims = [d for d in plan.all_dims if DIMENSIONS[d].time_hierarchy is not None]
    time_filters = {k: v for k, v in plan.filters.items() if DIMENSIONS[k].time_hierarchy is not None}
    non_time_filters = {k: v for k, v in plan.filters.items() if DIMENSIONS[k].time_hierarchy is None}

    time_selects = [f"t.{d}" for d in time_dims]
    ipe_prefix = f"{', '.join(time_selects)}, " if time_selects else ""
    ipe_where, inv_time_params = _build_filter_clauses(
        time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
    )
    ipe_where_sql = f"\n    WHERE {' AND '.join(ipe_where)}" if ipe_where else ""
    ipe_group_sql = f"\n    GROUP BY {', '.join(time_selects)}" if time_selects else ""
    ipe_cte = (
        "inv_period_end AS (\n"
        f"    SELECT {ipe_prefix}MAX(inv.snapshot_date_key) AS last_snapshot_date_key\n"
        "    FROM dw.fact_inventory_snapshot inv\n"
        "    JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key"
        f"{ipe_where_sql}"
        f"{ipe_group_sql}\n"
        ")"
    )

    # 3. inv_agg CTE
    inv_touched = set(plan.all_dims) | set(non_time_filters.keys())
    inv_joins = _collect_joins(inv_touched, INVENTORY_JOIN_ORDER, "joins_inventory")
    inv_selects = [f"{DIMENSIONS[d].sql_expr_inventory} AS {d}" for d in plan.all_dims]
    for m in inv_measures:
        inv_selects.append(f"{MEASURES[m].sql_expr_dw} AS {m}")
    if need_turnover:
        inv_selects.append("COALESCE(SUM(inv.quantity_on_hand), 0) AS _ending_stock_qty")

    inv_where, inv_nontime_params = _build_filter_clauses(
        non_time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
    )
    inv_group = (
        f"\n    GROUP BY {', '.join(str(DIMENSIONS[d].sql_expr_inventory) for d in plan.all_dims)}"
        if plan.all_dims
        else ""
    )
    inv_joins_sql = ("\n    " + "\n    ".join(_INVENTORY_JOIN_SQL[j] for j in inv_joins)) if inv_joins else ""
    inv_where_sql = f"\n    WHERE {' AND '.join(inv_where)}" if inv_where else ""
    inv_cte = (
        "inv_agg AS (\n"
        f"    SELECT {', '.join(inv_selects)}\n"
        "    FROM inv_period_end ipe\n"
        "    JOIN dw.fact_inventory_snapshot inv ON inv.snapshot_date_key = ipe.last_snapshot_date_key"
        f"{inv_joins_sql}"
        f"{inv_where_sql}"
        f"{inv_group}\n"
        ")"
    )

    params: list[Any] = sales_params + inv_time_params + inv_nontime_params
    join_clause = (
        f"FULL OUTER JOIN inv_agg i ON {' AND '.join(f's.{d} = i.{d}' for d in plan.all_dims)}"
        if plan.all_dims
        else "CROSS JOIN inv_agg i"
    )

    if plan.olap_mode in ("ROLLUP", "CUBE", "GROUPING_SETS"):
        if time_dims:
            all_time_cols = [f"t.{d}" for d in time_dims]
            dates_where, inv_time_params = _build_filter_clauses(
                time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
            )
            dates_where_sql = f"\n    WHERE {' AND '.join(dates_where)}" if dates_where else ""
            dates_cte = (
                "inv_dates AS (\n"
                f"    SELECT inv.snapshot_date_key, {', '.join(all_time_cols)}\n"
                "    FROM dw.fact_inventory_snapshot inv\n"
                "    JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key"
                f"{dates_where_sql}\n"
                ")"
            )

            ctes = [sales_cte, dates_cte]
            branches: list[str] = []
            params = sales_params + inv_time_params
            scopes = _group_sets_by_time_scope(plan.all_dims, plan.olap_mode)

            outer_measure_selects: list[str] = []
            for m in plan.measures:
                if m == "line_count":
                    outer_measure_selects.append("COALESCE(SUM(dj.line_count), 0) AS line_count")
                elif m in ("quantity", "ending_stock_qty"):
                    outer_measure_selects.append(f"COALESCE(SUM(dj.{m}), 0) AS {m}")
                elif m in ("net_sales_vnd", "gross_profit_vnd", "ending_stock_value_vnd"):
                    outer_measure_selects.append(f"ROUND(COALESCE(SUM(dj.{m}), 0)::NUMERIC, 2) AS {m}")
                elif m == "stock_turnover_ratio":
                    outer_measure_selects.append(
                        "ROUND(COALESCE(SUM(dj._sold_qty), 0)::NUMERIC / NULLIF(COALESCE(SUM(dj._ending_stock_qty), 0), 0), 2) AS stock_turnover_ratio"
                    )

            for idx, (time_scope, sets_for_scope) in enumerate(scopes):
                ipe_name = f"inv_period_end_{idx}"
                t_cols = [f"inv.{d}" for d in time_scope]
                ipe_prefix_s = f"{', '.join(t_cols)}, " if t_cols else ""
                ipe_group_s = f"\n    GROUP BY {', '.join(t_cols)}" if t_cols else ""
                ctes.append(
                    f"{ipe_name} AS (\n"
                    f"    SELECT {ipe_prefix_s}MAX(inv.snapshot_date_key) AS last_snapshot_date_key\n"
                    "    FROM inv_dates inv"
                    f"{ipe_group_s}\n"
                    ")"
                )

                active_non_time = [
                    d for d in plan.all_dims
                    if DIMENSIONS[d].time_hierarchy is None and any(d in s for s in sets_for_scope)
                ]
                scope_dims = [d for d in plan.all_dims if d in time_scope or d in active_non_time]

                # Roll up sales_agg to scope_dims
                s_scope_selects = [f"sa.{d} AS {d}" for d in scope_dims]
                for m in sales_measures:
                    if m == "line_count":
                        s_scope_selects.append("COALESCE(SUM(sa.line_count), 0) AS line_count")
                    elif m == "quantity":
                        s_scope_selects.append("COALESCE(SUM(sa.quantity), 0) AS quantity")
                    else:
                        s_scope_selects.append(f"ROUND(COALESCE(SUM(sa.{m}), 0)::NUMERIC, 2) AS {m}")
                if need_turnover:
                    s_scope_selects.append("COALESCE(SUM(sa._sold_qty), 0) AS _sold_qty")
                s_scope_group = (
                    f"\n    GROUP BY {', '.join(f'sa.{d}' for d in scope_dims)}"
                    if scope_dims
                    else ""
                )
                sales_scope_name = f"sales_scope_{idx}"
                ctes.append(
                    f"{sales_scope_name} AS (\n"
                    f"    SELECT {', '.join(s_scope_selects)}\n"
                    "    FROM sales_agg sa"
                    f"{s_scope_group}\n"
                    ")"
                )

                # Aggregate inventory at this time_scope's MAX(snapshot_date_key)
                inv_scope_joins = _collect_joins(
                    set(scope_dims) | set(non_time_filters.keys()),
                    INVENTORY_JOIN_ORDER,
                    "joins_inventory",
                )
                inv_scope_selects = [f"{DIMENSIONS[d].sql_expr_inventory} AS {d}" for d in scope_dims]
                for m in inv_measures:
                    inv_scope_selects.append(f"{MEASURES[m].sql_expr_dw} AS {m}")
                if need_turnover:
                    inv_scope_selects.append("COALESCE(SUM(inv.quantity_on_hand), 0) AS _ending_stock_qty")
                inv_sc_where, inv_sc_params = _build_filter_clauses(
                    non_time_filters, lambda k: str(DIMENSIONS[k].sql_expr_inventory)
                )
                params.extend(inv_sc_params)
                inv_sc_joins_sql = (
                    ("\n    " + "\n    ".join(_INVENTORY_JOIN_SQL[j] for j in inv_scope_joins))
                    if inv_scope_joins
                    else ""
                )
                inv_sc_where_sql = f"\n    WHERE {' AND '.join(inv_sc_where)}" if inv_sc_where else ""
                inv_sc_group = (
                    f"\n    GROUP BY {', '.join(str(DIMENSIONS[d].sql_expr_inventory) for d in scope_dims)}"
                    if scope_dims
                    else ""
                )
                inv_scope_name = f"inv_agg_{idx}"
                ctes.append(
                    f"{inv_scope_name} AS (\n"
                    f"    SELECT {', '.join(inv_scope_selects)}\n"
                    f"    FROM {ipe_name} ipe\n"
                    "    JOIN dw.fact_inventory_snapshot inv ON inv.snapshot_date_key = ipe.last_snapshot_date_key"
                    f"{inv_sc_joins_sql}"
                    f"{inv_sc_where_sql}"
                    f"{inv_sc_group}\n"
                    ")"
                )

                sc_join = (
                    f"FULL OUTER JOIN {inv_scope_name} i ON {' AND '.join(f's.{d} = i.{d}' for d in scope_dims)}"
                    if scope_dims
                    else f"CROSS JOIN {inv_scope_name} i"
                )
                dj_selects = [f"COALESCE(s.{d}, i.{d}) AS {d}" for d in scope_dims]
                for m in sales_measures:
                    dj_selects.append(f"COALESCE(s.{m}, 0) AS {m}")
                for m in inv_measures:
                    dj_selects.append(f"COALESCE(i.{m}, 0) AS {m}")
                if need_turnover:
                    dj_selects.append("COALESCE(s._sold_qty, 0) AS _sold_qty")
                    dj_selects.append("COALESCE(i._ending_stock_qty, 0) AS _ending_stock_qty")
                dj_name = f"drill_joined_{idx}"
                ctes.append(
                    f"{dj_name} AS (\n"
                    f"    SELECT {', '.join(dj_selects)}\n"
                    f"    FROM {sales_scope_name} s\n"
                    f"    {sc_join}\n"
                    ")"
                )

                branch_sql = _build_scoped_grouping_branch(
                    plan.all_dims,
                    time_scope,
                    sets_for_scope,
                    lambda k: f"dj.{k}",
                    outer_measure_selects,
                    f"FROM {dj_name} dj",
                    [],
                )
                branches.append(f"(\n{branch_sql}\n)")

            order_sql = _build_order_by_clause(list(plan.all_dims), has_bitmask=True)
            params.append(plan.limit)
            sql = (
                "WITH "
                + ",\n".join(ctes)
                + "\n"
                + "\nUNION ALL\n".join(branches)
                + f"\n{order_sql}\nLIMIT %s"
            )
            return sql, params, "dw"

        joined_selects = [f"COALESCE(s.{d}, i.{d}) AS {d}" for d in plan.all_dims]
        for m in sales_measures:
            joined_selects.append(f"COALESCE(s.{m}, 0) AS {m}")
        for m in inv_measures:
            joined_selects.append(f"COALESCE(i.{m}, 0) AS {m}")
        if need_turnover:
            joined_selects.append("COALESCE(s._sold_qty, 0) AS _sold_qty")
            joined_selects.append("COALESCE(i._ending_stock_qty, 0) AS _ending_stock_qty")

        joined_cte = (
            "drill_joined AS (\n"
            f"    SELECT {', '.join(joined_selects)}\n"
            "    FROM sales_agg s\n"
            f"    {join_clause}\n"
            ")"
        )
        dim_exprs = [f"dj.{d}" for d in plan.all_dims]
        group_sql, bitmask_expr = _build_group_by_clause(dim_exprs, plan.olap_mode)
        outer_selects = [f"dj.{d} AS {d}" for d in plan.all_dims]
        for m in plan.measures:
            if m == "line_count":
                outer_selects.append("COALESCE(SUM(dj.line_count), 0) AS line_count")
            elif m == "quantity" or m == "ending_stock_qty":
                outer_selects.append(f"COALESCE(SUM(dj.{m}), 0) AS {m}")
            elif m in ("net_sales_vnd", "gross_profit_vnd", "ending_stock_value_vnd"):
                outer_selects.append(f"ROUND(COALESCE(SUM(dj.{m}), 0)::NUMERIC, 2) AS {m}")
            elif m == "stock_turnover_ratio":
                outer_selects.append(
                    "ROUND(COALESCE(SUM(dj._sold_qty), 0)::NUMERIC / NULLIF(COALESCE(SUM(dj._ending_stock_qty), 0), 0), 2) AS stock_turnover_ratio"
                )
        if bitmask_expr is not None:
            outer_selects.append(bitmask_expr)
        order_sql = _build_order_by_clause(dim_exprs, has_bitmask=(bitmask_expr is not None))
        sql = (
            f"WITH {sales_cte},\n{ipe_cte},\n{inv_cte},\n{joined_cte}\n"
            f"SELECT {', '.join(outer_selects)}\n"
            "FROM drill_joined dj\n"
            f"{group_sql}\n"
            f"{order_sql}\n"
            "LIMIT %s"
        )
        params.append(plan.limit)
        return sql, params, "dw"

    outer_selects = [f"COALESCE(s.{d}, i.{d}) AS {d}" for d in plan.all_dims]
    for m in plan.measures:
        if m in _DRILL_SALES_MEASURES:
            outer_selects.append(f"COALESCE(s.{m}, 0) AS {m}")
        elif m in _DRILL_INV_MEASURES:
            outer_selects.append(f"COALESCE(i.{m}, 0) AS {m}")
        elif m == "stock_turnover_ratio":
            outer_selects.append(
                "ROUND(COALESCE(s._sold_qty, 0)::NUMERIC / NULLIF(COALESCE(i._ending_stock_qty, 0), 0), 2) AS stock_turnover_ratio"
            )

    base_lines = [
        f"SELECT {', '.join(outer_selects)}",
        "FROM sales_agg s",
        join_clause,
    ]

    if plan.olap_mode == "WINDOW":
        sql = _wrap_window_over_base([sales_cte, ipe_cte, inv_cte], "\n".join(base_lines), plan)
        params.append(plan.limit)
        return sql, params, "dw"

    if plan.all_dims:
        base_lines.append("ORDER BY " + ", ".join(f"{d} ASC" for d in plan.all_dims))
    base_lines.append("LIMIT %s")
    params.append(plan.limit)
    sql = f"WITH {sales_cte},\n{ipe_cte},\n{inv_cte}\n" + "\n".join(base_lines)
    return sql, params, "dw"


def _compile_query(plan: ValidatedOlapPlan) -> tuple[str, list[Any], str]:
    """Route and compile a validated OLAP plan into parameterized PostgreSQL SQL."""
    mv = _select_mv(plan)
    if mv is not None:
        return _compile_mv_query(plan, mv)
    if plan.cube == "sales":
        return _compile_sales_dw_query(plan)
    if plan.cube == "inventory":
        return _compile_inventory_dw_query(plan)
    return _compile_drill_across_query(plan)


def execute_olap_query(dw_conn: psycopg.Connection, req: OlapQueryRequest) -> OlapQueryResponse:
    """Validate, compile, and execute a read-only parameterized SQL/OLAP query."""
    plan = validate_olap_request(req)
    sql, params, source_layer = _compile_query(plan)

    t0 = time.perf_counter()
    with dw_conn.cursor() as cur:
        cur.execute(sql, params)
        raw_rows = cur.fetchall()
        col_names = [desc[0] for desc in (cur.description or ())]
    execution_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    rows: list[dict[str, Any]] = [
        {col: _normalize_value(val) for col, val in zip(col_names, row)}
        for row in raw_rows
    ]

    return OlapQueryResponse(
        columns=col_names,
        rows=rows,
        executed_sql=sql,
        equivalent_mdx=_build_equivalent_mdx(req),
        execution_ms=execution_ms,
        source_layer=source_layer,  # type: ignore[arg-type]
    )


def get_employee_tree(
    dw_conn: psycopg.Connection,
    manager_key: int | None = None,
    calendar_year: int | None = None,
) -> list[dict[str, Any]]:
    """Return the recursive employee hierarchy with personal, rolled-up team sales, and territories."""
    if manager_key is not None:
        manager_key = validate_pg_int4(manager_key, "manager_key")
    if calendar_year is not None:
        calendar_year = validate_pg_int4(calendar_year, "calendar_year")

    params: list[Any] = []
    if manager_key is not None:
        root_filter = "e.employee_key = %s"
        params.append(manager_key)
    else:
        root_filter = "e.manager_key IS NULL"

    if calendar_year is not None:
        sales_time_join = "JOIN dw.dim_time t ON f.order_date_key = t.time_key"
        sales_year_where = "WHERE t.calendar_year = %s"
        params.append(calendar_year)
    else:
        sales_time_join = ""
        sales_year_where = ""

    sql = f"""
WITH RECURSIVE tree_nodes AS (
    SELECT
        e.employee_key,
        e.employee_id,
        e.employee_code,
        e.full_name,
        e.role_title,
        e.manager_key,
        0 AS depth
    FROM dw.dim_employee e
    WHERE {root_filter}
    UNION ALL
    SELECT
        c.employee_key,
        c.employee_id,
        c.employee_code,
        c.full_name,
        c.role_title,
        c.manager_key,
        tn.depth + 1 AS depth
    FROM dw.dim_employee c
    JOIN tree_nodes tn ON c.manager_key = tn.employee_key
),
emp_closure AS (
    SELECT
        tn.employee_key AS ancestor_key,
        tn.employee_key AS descendant_key
    FROM tree_nodes tn
    UNION ALL
    SELECT
        ec.ancestor_key,
        tn.employee_key AS descendant_key
    FROM emp_closure ec
    JOIN tree_nodes tn ON tn.manager_key = ec.descendant_key
),
sales_by_emp AS (
    SELECT
        f.employee_key,
        COALESCE(SUM(f.net_sales_vnd), 0) AS personal_net_sales_vnd
    FROM dw.fact_sales f
    {sales_time_join}
    {sales_year_where}
    GROUP BY f.employee_key
),
team_sales AS (
    SELECT
        ec.ancestor_key AS employee_key,
        COUNT(DISTINCT ec.descendant_key)::INT AS team_size,
        COALESCE(SUM(sbe.personal_net_sales_vnd), 0) AS team_net_sales_vnd
    FROM emp_closure ec
    LEFT JOIN sales_by_emp sbe ON sbe.employee_key = ec.descendant_key
    GROUP BY ec.ancestor_key
),
territory_counts AS (
    SELECT
        employee_key,
        COUNT(*)::INT AS territory_count
    FROM dw.bridge_employee_territory
    GROUP BY employee_key
)
SELECT
    tn.employee_key,
    tn.employee_id,
    tn.employee_code,
    tn.full_name,
    tn.role_title,
    tn.manager_key,
    tn.depth,
    COALESCE(ts.team_size, 1)::INT AS team_size,
    ROUND(COALESCE(sbe.personal_net_sales_vnd, 0)::NUMERIC, 2) AS personal_net_sales_vnd,
    ROUND(COALESCE(ts.team_net_sales_vnd, 0)::NUMERIC, 2) AS team_net_sales_vnd,
    COALESCE(tc.territory_count, 0)::INT AS territory_count
FROM tree_nodes tn
LEFT JOIN sales_by_emp sbe ON sbe.employee_key = tn.employee_key
LEFT JOIN team_sales ts ON ts.employee_key = tn.employee_key
LEFT JOIN territory_counts tc ON tc.employee_key = tn.employee_key
ORDER BY tn.depth ASC, team_net_sales_vnd DESC, tn.employee_key ASC
""".strip()

    with dw_conn.cursor() as cur:
        cur.execute(sql, params)
        raw_rows = cur.fetchall()
        col_names = [desc[0] for desc in (cur.description or ())]

    return [
        {col: _normalize_value(val) for col, val in zip(col_names, row)}
        for row in raw_rows
    ]
