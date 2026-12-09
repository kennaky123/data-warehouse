"""3-tier physical optimization benchmark runner using PostgreSQL EXPLAIN (ANALYZE, BUFFERS)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
import json
from typing import Any, Literal

import psycopg

ScenarioCode = Literal["BM_CAT_REG_MONTH", "BM_CUST_SEG_QTR", "BM_SLICE_CHANNEL_CITY"]

ALL_FACT_SALES_PARTITIONS: tuple[str, ...] = (
    "fact_sales_2023",
    "fact_sales_2024",
    "fact_sales_2025",
    "fact_sales_2026",
    "fact_sales_default",
)

TIER1_GUC_OVERRIDES: tuple[str, ...] = (
    "SET LOCAL enable_indexscan = off",
    "SET LOCAL enable_indexonlyscan = off",
    "SET LOCAL enable_bitmapscan = off",
    "SET LOCAL enable_partition_pruning = off",
    "SET LOCAL constraint_exclusion = off",
    "SET LOCAL enable_seqscan = on",
    "SET LOCAL max_parallel_workers_per_gather = 0",
)

SCAN_NODE_TYPES: frozenset[str] = frozenset(
    {
        "Seq Scan",
        "Index Scan",
        "Index Only Scan",
        "Bitmap Heap Scan",
        "Bitmap Index Scan",
        "Tid Scan",
    }
)


@dataclass(frozen=True)
class BenchmarkScenario:
    """Definition of a physical optimization benchmark scenario across DW and MV tiers."""

    scenario_code: ScenarioCode
    query_label: str
    description: str
    chapter_ref: str
    target_mv: str
    dw_sql: str
    mv_sql: str


SCENARIOS: dict[str, BenchmarkScenario] = {
    "BM_CAT_REG_MONTH": BenchmarkScenario(
        scenario_code="BM_CAT_REG_MONTH",
        query_label="2025 Monthly Sales & Profit by Category, Region & Channel",
        description=(
            "Full-year 2025 multi-join aggregation across Category, Shipping Region, and Channel "
            "comparing unoptimized full scan vs partitioned DW vs pre-aggregated MV."
        ),
        chapter_ref="Ch. 5 — Slides 4, 7–10, 20–28",
        target_mv="mart.mv_sales_monthly_category_region",
        dw_sql="""
SELECT
    t.calendar_year,
    t.calendar_month,
    c.category_name,
    g.region_name,
    ch.channel_code,
    SUM(f.net_sales_vnd) AS total_net_sales_vnd,
    SUM(f.gross_profit_vnd) AS total_gross_profit_vnd,
    SUM(f.quantity) AS total_quantity
FROM dw.fact_sales f
JOIN dw.dim_time t        ON f.order_date_key = t.time_key
JOIN dw.dim_product p     ON f.product_key = p.product_key
JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key
JOIN dw.dim_category c    ON s.category_key = c.category_key
JOIN dw.dim_geography g   ON f.shipping_city_key = g.city_key
JOIN dw.dim_channel ch    ON f.channel_key = ch.channel_key
WHERE f.order_date_key BETWEEN 20250101 AND 20251231
GROUP BY t.calendar_year, t.calendar_month, c.category_name, g.region_name, ch.channel_code
ORDER BY t.calendar_month, c.category_name, g.region_name, ch.channel_code
""".strip(),
        mv_sql="""
SELECT
    calendar_year,
    calendar_month,
    category_name,
    region_name,
    channel_code,
    SUM(total_net_sales_vnd) AS total_net_sales_vnd,
    SUM(total_gross_profit_vnd) AS total_gross_profit_vnd,
    SUM(total_quantity) AS total_quantity
FROM mart.mv_sales_monthly_category_region
WHERE calendar_year = 2025
GROUP BY calendar_year, calendar_month, category_name, region_name, channel_code
ORDER BY calendar_month, category_name, region_name, channel_code
""".strip(),
    ),
    "BM_CUST_SEG_QTR": BenchmarkScenario(
        scenario_code="BM_CUST_SEG_QTR",
        query_label="2025 Quarterly Sales by Customer Type, Segment, Loyalty & Region",
        description=(
            "Full-year 2025 quarterly customer segmentation and distinct order count "
            "joined through customer city to geography, matching customer-segment MV."
        ),
        chapter_ref="Ch. 5 — Slides 4, 23–28",
        target_mv="mart.mv_sales_customer_segment_quarter",
        dw_sql="""
SELECT
    t.calendar_year,
    t.calendar_quarter,
    cu.customer_type,
    cu.customer_segment,
    cu.loyalty_tier,
    g.region_name,
    COUNT(DISTINCT f.order_no) AS order_count,
    SUM(f.net_sales_vnd) AS total_net_sales_vnd,
    SUM(f.gross_profit_vnd) AS total_gross_profit_vnd,
    SUM(f.quantity) AS total_quantity
FROM dw.fact_sales f
JOIN dw.dim_time t      ON f.order_date_key = t.time_key
JOIN dw.dim_customer cu ON f.customer_key = cu.customer_key
JOIN dw.dim_geography g ON cu.city_key = g.city_key
WHERE f.order_date_key BETWEEN 20250101 AND 20251231
GROUP BY t.calendar_year, t.calendar_quarter, cu.customer_type, cu.customer_segment, cu.loyalty_tier, g.region_name
ORDER BY t.calendar_quarter, cu.customer_type, cu.customer_segment, cu.loyalty_tier, g.region_name
""".strip(),
        mv_sql="""
SELECT
    calendar_year,
    calendar_quarter,
    customer_type,
    customer_segment,
    loyalty_tier,
    region_name,
    order_count,
    total_net_sales_vnd,
    total_gross_profit_vnd,
    total_quantity
FROM mart.mv_sales_customer_segment_quarter
WHERE calendar_year = 2025
ORDER BY calendar_quarter, customer_type, customer_segment, loyalty_tier, region_name
""".strip(),
    ),
    "BM_SLICE_CHANNEL_CITY": BenchmarkScenario(
        scenario_code="BM_SLICE_CHANNEL_CITY",
        query_label="Q1 2025 WEB Channel Sales Slice in Miền Nam (Partition Pruning + Bitmap Scan)",
        description=(
            "Selective Q1 2025 slice for WEB channel and Miền Nam region demonstrating "
            "static Partition Pruning and Bitmap/Index Scan against unoptimized baseline and MV."
        ),
        chapter_ref="Ch. 5 — Slides 5–6, 16–24, 27–28",
        target_mv="mart.mv_sales_monthly_category_region",
        dw_sql="""
SELECT
    t.calendar_year,
    t.calendar_month,
    c.category_name,
    g.region_name,
    ch.channel_code,
    SUM(f.net_sales_vnd) AS total_net_sales_vnd,
    SUM(f.gross_profit_vnd) AS total_gross_profit_vnd,
    SUM(f.quantity) AS total_quantity
FROM dw.fact_sales f
JOIN dw.dim_time t        ON f.order_date_key = t.time_key
JOIN dw.dim_product p     ON f.product_key = p.product_key
JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key
JOIN dw.dim_category c    ON s.category_key = c.category_key
JOIN dw.dim_geography g   ON f.shipping_city_key = g.city_key
JOIN dw.dim_channel ch    ON f.channel_key = ch.channel_key
WHERE f.order_date_key BETWEEN 20250101 AND 20250331
  AND ch.channel_code = 'WEB'
  AND g.region_name = 'Miền Nam'
GROUP BY t.calendar_year, t.calendar_month, c.category_name, g.region_name, ch.channel_code
ORDER BY t.calendar_month, c.category_name
""".strip(),
        mv_sql="""
SELECT
    calendar_year,
    calendar_month,
    category_name,
    region_name,
    channel_code,
    SUM(total_net_sales_vnd) AS total_net_sales_vnd,
    SUM(total_gross_profit_vnd) AS total_gross_profit_vnd,
    SUM(total_quantity) AS total_quantity
FROM mart.mv_sales_monthly_category_region
WHERE calendar_year = 2025
  AND calendar_month BETWEEN 1 AND 3
  AND channel_code = 'WEB'
  AND region_name = 'Miền Nam'
GROUP BY calendar_year, calendar_month, category_name, region_name, channel_code
ORDER BY calendar_month, category_name
""".strip(),
    ),
}


class _RollbackTier(Exception):
    """Internal control-flow exception to roll back Tier 1 savepoint GUC overrides."""


def _decode_json_doc(raw: Any) -> dict[str, Any]:
    """Normalize a JSONB or EXPLAIN JSON payload into a single dict."""
    payload = json.loads(raw) if isinstance(raw, str) else raw
    if isinstance(payload, list):
        if len(payload) > 0 and isinstance(payload[0], dict):
            return payload[0]
        raise RuntimeError(f"Unexpected EXPLAIN list payload: {payload!r}")
    if isinstance(payload, dict):
        return payload
    raise RuntimeError(f"Unexpected EXPLAIN payload type: {type(payload).__name__}")


def _run_explain_json(dw_conn: psycopg.Connection, query_sql: str) -> dict[str, Any]:
    """Execute EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) for a static scenario query."""
    row = dw_conn.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query_sql}").fetchone()
    if row is None:
        raise RuntimeError("EXPLAIN returned no rows")
    raw_payload = json.loads(row[0]) if isinstance(row[0], str) else row[0]
    if not (isinstance(raw_payload, list) and len(raw_payload) > 0 and isinstance(raw_payload[0], dict)):
        raise RuntimeError(f"Invalid EXPLAIN FORMAT JSON output: {raw_payload!r}")
    return raw_payload[0]


def _run_unoptimized_tier(dw_conn: psycopg.Connection, query_sql: str) -> dict[str, Any]:
    """Run Tier 1 inside a rolled-back savepoint so SET LOCAL GUC overrides never leak."""
    result: dict[str, Any] | None = None
    try:
        with dw_conn.transaction():
            for stmt in TIER1_GUC_OVERRIDES:
                dw_conn.execute(stmt)
            result = _run_explain_json(dw_conn, query_sql)
            raise _RollbackTier()
    except _RollbackTier:
        pass
    if result is None:
        raise RuntimeError("Tier 1 EXPLAIN did not return a plan document")
    return result


def _iter_plan_nodes(node: dict[str, Any] | None) -> Iterator[dict[str, Any]]:
    """Depth-first iterate all PostgreSQL plan nodes starting at root."""
    if not isinstance(node, dict):
        return
    yield node
    children = node.get("Plans")
    if isinstance(children, list):
        for child in children:
            yield from _iter_plan_nodes(child)


def extract_scanned_partitions(explain_doc: dict[str, Any]) -> list[str]:
    """Extract sorted fact_sales partition names scanned in an EXPLAIN JSON document."""
    partitions: set[str] = set()
    for node in _iter_plan_nodes(explain_doc.get("Plan")):
        rel = node.get("Relation Name")
        if isinstance(rel, str) and (
            rel in ALL_FACT_SALES_PARTITIONS or rel.startswith("fact_sales_")
        ):
            partitions.add(rel)
    return sorted(partitions)


def extract_scan_metadata(explain_doc: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Extract sorted scan node types and index names used in an EXPLAIN JSON document."""
    scan_types: set[str] = set()
    indexes_used: set[str] = set()
    for node in _iter_plan_nodes(explain_doc.get("Plan")):
        node_type = node.get("Node Type")
        if isinstance(node_type, str) and node_type in SCAN_NODE_TYPES:
            scan_types.add(node_type)
        index_name = node.get("Index Name")
        if isinstance(index_name, str) and index_name:
            indexes_used.add(index_name)
    return sorted(scan_types), sorted(indexes_used)


def extract_buffer_stats(explain_doc: dict[str, Any]) -> dict[str, int]:
    """Read cumulative buffer counters from the root Plan node only (no child double-counting)."""
    root = explain_doc.get("Plan")
    if not isinstance(root, dict):
        root = {}
    shared_hit = int(root.get("Shared Hit Blocks", 0))
    shared_read = int(root.get("Shared Read Blocks", 0))
    temp_read = int(root.get("Temp Read Blocks", 0))
    temp_written = int(root.get("Temp Written Blocks", 0))
    return {
        "shared_hit": shared_hit,
        "shared_read": shared_read,
        "total_blocks": shared_hit + shared_read,
        "temp_read": temp_read,
        "temp_written": temp_written,
    }


def compute_speedup_factor(baseline_ms: float, optimized_ms: float) -> float:
    """Compute speedup ratio with a 0.01 ms floor to prevent division by zero."""
    return round(float(baseline_ms) / max(float(optimized_ms), 0.01), 2)


def build_pruning_proof(
    explain_unoptimized: dict[str, Any],
    explain_optimized: dict[str, Any],
    explain_mv: dict[str, Any],
) -> dict[str, Any]:
    """Build partition pruning proof, scan metadata, and root buffer comparison across 3 tiers."""
    unopt_parts = extract_scanned_partitions(explain_unoptimized)
    opt_parts = extract_scanned_partitions(explain_optimized)
    pruned_parts = [p for p in ALL_FACT_SALES_PARTITIONS if p not in opt_parts]
    pruning_verified = (
        len(opt_parts) > 0
        and len(opt_parts) < len(ALL_FACT_SALES_PARTITIONS)
        and (len(unopt_parts) == 0 or len(opt_parts) < len(unopt_parts))
    )
    scan_types, indexes_used = extract_scan_metadata(explain_optimized)
    buffers = {
        "unoptimized": extract_buffer_stats(explain_unoptimized),
        "optimized": extract_buffer_stats(explain_optimized),
        "mv": extract_buffer_stats(explain_mv),
    }
    return {
        "all_partitions": list(ALL_FACT_SALES_PARTITIONS),
        "unoptimized_scanned_partitions": unopt_parts,
        "optimized_scanned_partitions": opt_parts,
        "pruned_partitions": pruned_parts,
        "pruning_verified": pruning_verified,
        "optimized_scan_types": scan_types,
        "optimized_indexes_used": indexes_used,
        "buffers": buffers,
        "summary": (
            f"Scanned {len(opt_parts)}/{len(ALL_FACT_SALES_PARTITIONS)} partitions "
            f"({', '.join(opt_parts) or 'none'}); pruned {len(pruned_parts)} partition(s)."
        ),
    }


def run_benchmark(
    dw_conn: psycopg.Connection,
    scenario_code: ScenarioCode,
) -> dict[str, Any]:
    """Execute 3 benchmark tiers for a whitelisted scenario and insert into meta.benchmark_runs."""
    if not isinstance(scenario_code, str) or scenario_code not in SCENARIOS:
        raise ValueError(f"Unknown benchmark scenario_code: {scenario_code!r}")

    scenario = SCENARIOS[scenario_code]
    explain_unopt = _run_unoptimized_tier(dw_conn, scenario.dw_sql)
    explain_opt = _run_explain_json(dw_conn, scenario.dw_sql)
    explain_mv = _run_explain_json(dw_conn, scenario.mv_sql)

    unoptimized_ms = round(float(explain_unopt["Execution Time"]), 3)
    indexed_partitioned_ms = round(float(explain_opt["Execution Time"]), 3)
    mv_ms = round(float(explain_mv["Execution Time"]), 3)

    speedup_factor = compute_speedup_factor(unoptimized_ms, mv_ms)
    partition_speedup_factor = compute_speedup_factor(unoptimized_ms, indexed_partitioned_ms)
    pruning_proof = build_pruning_proof(explain_unopt, explain_opt, explain_mv)
    scanned_partitions = pruning_proof["optimized_scanned_partitions"]

    row = dw_conn.execute(
        """
        INSERT INTO meta.benchmark_runs (
            scenario_code,
            query_label,
            unoptimized_ms,
            indexed_partitioned_ms,
            mv_ms,
            speedup_factor,
            explain_unoptimized,
            explain_optimized,
            explain_mv
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb)
        RETURNING benchmark_id, created_at
        """,
        (
            scenario.scenario_code,
            scenario.query_label,
            unoptimized_ms,
            indexed_partitioned_ms,
            mv_ms,
            speedup_factor,
            json.dumps(explain_unopt, default=str, ensure_ascii=False),
            json.dumps(explain_opt, default=str, ensure_ascii=False),
            json.dumps(explain_mv, default=str, ensure_ascii=False),
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to insert row into meta.benchmark_runs")

    benchmark_id, created_at = row
    return {
        "benchmark_id": int(benchmark_id),
        "scenario_code": scenario.scenario_code,
        "query_label": scenario.query_label,
        "description": scenario.description,
        "chapter_ref": scenario.chapter_ref,
        "target_mv": scenario.target_mv,
        "dw_sql": scenario.dw_sql,
        "mv_sql": scenario.mv_sql,
        "unoptimized_ms": unoptimized_ms,
        "indexed_partitioned_ms": indexed_partitioned_ms,
        "mv_ms": mv_ms,
        "speedup_factor": speedup_factor,
        "partition_speedup_factor": partition_speedup_factor,
        "scanned_partitions": scanned_partitions,
        "pruning_proof": pruning_proof,
        "explain_unoptimized": explain_unopt,
        "explain_optimized": explain_opt,
        "explain_mv": explain_mv,
        "created_at": created_at.isoformat() if isinstance(created_at, datetime) else created_at,
    }


def get_benchmark_history(
    dw_conn: psycopg.Connection,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Fetch recent benchmark runs ordered newest-first and reconstruct pruning proof metadata."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 200:
        raise ValueError(f"Invalid benchmark history limit: {limit!r}; expected int in 1..200")

    rows = dw_conn.execute(
        """
        SELECT
            benchmark_id,
            scenario_code,
            query_label,
            unoptimized_ms,
            indexed_partitioned_ms,
            mv_ms,
            speedup_factor,
            explain_unoptimized,
            explain_optimized,
            explain_mv,
            created_at
        FROM meta.benchmark_runs
        ORDER BY created_at DESC, benchmark_id DESC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        (
            benchmark_id,
            code,
            query_label,
            unopt_ms_raw,
            opt_ms_raw,
            mv_ms_raw,
            speedup_raw,
            raw_unopt,
            raw_opt,
            raw_mv,
            created_at,
        ) = row
        exp_unopt = _decode_json_doc(raw_unopt)
        exp_opt = _decode_json_doc(raw_opt)
        exp_mv = _decode_json_doc(raw_mv)

        unopt_ms = float(unopt_ms_raw)
        opt_ms = float(opt_ms_raw)
        mv_ms = float(mv_ms_raw)
        speedup_factor = float(speedup_raw)
        partition_speedup_factor = compute_speedup_factor(unopt_ms, opt_ms)
        pruning_proof = build_pruning_proof(exp_unopt, exp_opt, exp_mv)
        scenario = SCENARIOS.get(code)

        results.append(
            {
                "benchmark_id": int(benchmark_id),
                "scenario_code": code,
                "query_label": query_label,
                "description": scenario.description if scenario else "",
                "chapter_ref": scenario.chapter_ref if scenario else "",
                "target_mv": scenario.target_mv if scenario else "",
                "dw_sql": scenario.dw_sql if scenario else "",
                "mv_sql": scenario.mv_sql if scenario else "",
                "unoptimized_ms": unopt_ms,
                "indexed_partitioned_ms": opt_ms,
                "mv_ms": mv_ms,
                "speedup_factor": speedup_factor,
                "partition_speedup_factor": partition_speedup_factor,
                "scanned_partitions": pruning_proof["optimized_scanned_partitions"],
                "pruning_proof": pruning_proof,
                "explain_unoptimized": exp_unopt,
                "explain_optimized": exp_opt,
                "explain_mv": exp_mv,
                "created_at": created_at.isoformat() if isinstance(created_at, datetime) else created_at,
            }
        )
    return results
