"""9-step BPMN ETL orchestrator coordinating extractors, SCD dims, facts, bridges, and MVs."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any, Literal

import psycopg
from psycopg import sql

from app.config import get_settings
from app.db import get_dw_pool, get_oltp_pool
from app.etl.audit import (
    VALID_RUN_MODES,
    VALID_TRIGGER_SOURCES,
    _ensure_utc,
    create_etl_run,
    finalize_etl_run,
    get_watermark,
    set_watermark,
)
from app.etl.dim_loaders import (
    load_customers,
    load_employees_and_bridge,
    load_geography,
    load_product_hierarchy,
    load_static_dims,
)
from app.etl.extractors import extract_all_sources
from app.etl.fact_loaders import (
    load_bridge_promotions,
    load_fact_inventory,
    load_fact_sales,
    refresh_marts,
)

WATERMARK_TABLES: tuple[tuple[str, str], ...] = (
    ("oltp_customers", "stg_customers"),
    ("oltp_products", "stg_products"),
    ("oltp_employees", "stg_employees"),
    ("oltp_orders", "stg_orders"),
)


def _advance_watermarks(dw_conn: psycopg.Connection, run_id: int) -> None:
    """Advance source watermarks monotonically for non-empty staged increments."""
    for wm_name, stg_table in WATERMARK_TABLES:
        row = dw_conn.execute(
            sql.SQL(
                "SELECT MAX(source_updated_at) FROM stg.{} WHERE batch_run_id = %s"
            ).format(sql.Identifier(stg_table)),
            (run_id,),
        ).fetchone()
        max_ts = row[0] if row is not None else None
        if max_ts is None:
            continue
        current_wm = get_watermark(dw_conn, wm_name)
        candidate_wm = _ensure_utc(max_ts)
        set_watermark(dw_conn, wm_name, max(candidate_wm, current_wm), run_id)


def _fetch_run_payload(dw_conn: psycopg.Connection, run_id: int) -> dict[str, Any]:
    """Read persisted run metadata, ordered 9 BPMN steps, and quarantined error rows."""
    run_row = dw_conn.execute(
        """
        SELECT run_id, run_mode, trigger_source, status,
               started_at, finished_at, duration_ms,
               rows_extracted, rows_loaded, rows_scd2_versioned,
               rows_rejected, error_summary
        FROM meta.etl_runs
        WHERE run_id = %s
        """,
        (run_id,),
    ).fetchone()
    if run_row is None:
        raise RuntimeError(f"ETL run_id={run_id} missing from meta.etl_runs")

    step_rows = dw_conn.execute(
        """
        SELECT step_log_id, run_id, step_name, bpmn_lane, task_type, status,
               started_at, finished_at, duration_ms,
               input_rows, output_rows, rejected_rows, detail_json
        FROM meta.etl_step_logs
        WHERE run_id = %s
        ORDER BY step_log_id ASC
        """,
        (run_id,),
    ).fetchall()

    error_rows = dw_conn.execute(
        """
        SELECT error_id, run_id, source_name, natural_key,
               error_code, error_message, raw_payload, created_at
        FROM meta.etl_error_log
        WHERE run_id = %s
        ORDER BY error_id ASC
        """,
        (run_id,),
    ).fetchall()

    return {
        "run_id": int(run_row[0]),
        "run_mode": str(run_row[1]),
        "trigger_source": str(run_row[2]),
        "status": str(run_row[3]),
        "started_at": run_row[4],
        "finished_at": run_row[5],
        "duration_ms": run_row[6],
        "rows_extracted": int(run_row[7]),
        "rows_loaded": int(run_row[8]),
        "rows_scd2_versioned": int(run_row[9]),
        "rows_rejected": int(run_row[10]),
        "error_summary": run_row[11],
        "steps": [
            {
                "step_log_id": int(s[0]),
                "run_id": int(s[1]),
                "step_name": str(s[2]),
                "bpmn_lane": str(s[3]),
                "task_type": str(s[4]),
                "status": str(s[5]),
                "started_at": s[6],
                "finished_at": s[7],
                "duration_ms": s[8],
                "input_rows": int(s[9]),
                "output_rows": int(s[10]),
                "rejected_rows": int(s[11]),
                "detail_json": s[12] or {},
            }
            for s in step_rows
        ],
        "errors": [
            {
                "error_id": int(e[0]),
                "run_id": int(e[1]),
                "source_name": str(e[2]),
                "natural_key": str(e[3]),
                "error_code": str(e[4]),
                "error_message": str(e[5]),
                "raw_payload": e[6] or {},
                "created_at": e[7],
            }
            for e in error_rows
        ],
    }


def run_etl(
    mode: Literal["FULL", "INCREMENTAL"],
    trigger_source: Literal["UI", "CLI", "SCHEDULE"] = "UI",
    *,
    external_dir: Path | None = None,
    oltp_conn: psycopg.Connection | None = None,
    dw_conn: psycopg.Connection | None = None,
) -> dict[str, Any]:
    """Execute the complete 9-step BPMN ETL pipeline and return the run summary payload."""
    if mode not in VALID_RUN_MODES:
        raise ValueError(f"Invalid mode {mode!r}; expected one of {sorted(VALID_RUN_MODES)}")
    if trigger_source not in VALID_TRIGGER_SOURCES:
        raise ValueError(
            f"Invalid trigger_source {trigger_source!r}; expected one of {sorted(VALID_TRIGGER_SOURCES)}"
        )

    ext_dir = Path(external_dir) if external_dir is not None else get_settings().external_data_dir
    owns_dw = dw_conn is None

    with contextlib.ExitStack() as stack:
        active_oltp = (
            oltp_conn
            if oltp_conn is not None
            else stack.enter_context(get_oltp_pool().connection())
        )
        active_dw = (
            dw_conn
            if dw_conn is not None
            else stack.enter_context(get_dw_pool().connection())
        )

        run_id = create_etl_run(active_dw, mode, trigger_source)
        if owns_dw:
            active_dw.commit()

        try:
            extracted_counts = extract_all_sources(active_oltp, active_dw, run_id, mode, ext_dir)
            geo_loaded, _ = load_geography(active_dw, run_id)
            prod_loaded, prod_scd2, _ = load_product_hierarchy(active_dw, run_id)
            cust_loaded, cust_scd2, _ = load_customers(active_dw, run_id)
            emp_loaded = load_employees_and_bridge(active_dw, run_id)
            load_static_dims(active_oltp, active_dw, run_id)
            sales_loaded, _ = load_fact_sales(active_dw, run_id)
            bridge_loaded = load_bridge_promotions(active_dw, run_id)
            inv_loaded = load_fact_inventory(active_dw, run_id)

            if owns_dw:
                active_dw.commit()

            refresh_marts(active_dw, run_id)
            _advance_watermarks(active_dw, run_id)

            rows_extracted = sum(extracted_counts.values())
            rows_loaded = (
                geo_loaded
                + prod_loaded
                + cust_loaded
                + emp_loaded
                + sales_loaded
                + bridge_loaded
                + inv_loaded
            )
            rows_scd2_versioned = prod_scd2 + cust_scd2
            rows_rejected = int(
                active_dw.execute(
                    "SELECT COUNT(*) FROM meta.etl_error_log WHERE run_id = %s",
                    (run_id,),
                ).fetchone()[0]
            )
            final_status = "PARTIAL_ERROR" if rows_rejected > 0 else "SUCCESS"
            error_summary = (
                f"{rows_rejected} record(s) quarantined in meta.etl_error_log"
                if rows_rejected > 0
                else None
            )
            finalize_etl_run(
                active_dw,
                run_id,
                final_status,
                rows_extracted=rows_extracted,
                rows_loaded=rows_loaded,
                rows_scd2_versioned=rows_scd2_versioned,
                rows_rejected=rows_rejected,
                error_summary=error_summary,
            )
            if owns_dw:
                active_dw.commit()
        except Exception as exc:
            if owns_dw:
                active_dw.rollback()
                active_dw.execute(
                    """
                    UPDATE meta.etl_step_logs
                    SET status = 'FAILED',
                        finished_at = clock_timestamp(),
                        duration_ms = GREATEST(
                            0,
                            ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - started_at)) * 1000)::INT
                        )
                    WHERE run_id = %s AND status = 'RUNNING'
                    """,
                    (run_id,),
                )
                finalize_etl_run(
                    active_dw,
                    run_id,
                    "FAILED",
                    error_summary=str(exc)[:500],
                )
                active_dw.commit()
            raise

        return _fetch_run_payload(active_dw, run_id)
