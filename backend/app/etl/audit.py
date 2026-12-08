"""BPMN ETL audit logging, watermark management, and error quarantine helpers."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

import psycopg

EPOCH_WATERMARK = datetime(1970, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

VALID_RUN_MODES: frozenset[str] = frozenset({"FULL", "INCREMENTAL"})
VALID_TRIGGER_SOURCES: frozenset[str] = frozenset({"UI", "CLI", "SCHEDULE"})
VALID_RUN_STATUSES: frozenset[str] = frozenset({"RUNNING", "SUCCESS", "PARTIAL_ERROR", "FAILED"})
VALID_BPMN_LANES: frozenset[str] = frozenset(
    {"SOURCE_EXTRACT", "STAGING", "DW_TRANSFORM_LOAD", "MART_REFRESH"}
)
VALID_TASK_TYPES: frozenset[str] = frozenset({"CONTROL", "DATA", "LOOKUP", "SCD", "MV_REFRESH"})
VALID_STEP_STATUSES: frozenset[str] = frozenset({"RUNNING", "SUCCESS", "WARNING", "FAILED"})


def _to_jsonb_str(payload: dict[str, Any] | None) -> str:
    """Serialize a dict to UTF-8 JSON safe for PostgreSQL JSONB columns."""
    data = payload if payload is not None else {}
    return json.dumps(data, default=str, ensure_ascii=False)


def _ensure_utc(ts: datetime) -> datetime:
    """Normalize a datetime to timezone-aware UTC."""
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _require_in(value: str, allowed: frozenset[str], label: str) -> None:
    """Validate enum-like string values before executing SQL."""
    if value not in allowed:
        raise ValueError(f"Invalid {label} {value!r}; expected one of {sorted(allowed)}")


def create_etl_run(
    conn: psycopg.Connection,
    mode: str,
    trigger_source: str = "UI",
) -> int:
    """Insert a RUNNING row into meta.etl_runs and return its run_id."""
    _require_in(mode, VALID_RUN_MODES, "run_mode")
    _require_in(trigger_source, VALID_TRIGGER_SOURCES, "trigger_source")

    row = conn.execute(
        """
        INSERT INTO meta.etl_runs (run_mode, trigger_source, status, started_at)
        VALUES (%s, %s, 'RUNNING', clock_timestamp())
        RETURNING run_id
        """,
        (mode, trigger_source),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create meta.etl_runs row")
    return int(row[0])


def finalize_etl_run(
    conn: psycopg.Connection,
    run_id: int,
    status: str,
    rows_extracted: int = 0,
    rows_loaded: int = 0,
    rows_scd2_versioned: int = 0,
    rows_rejected: int = 0,
    error_summary: str | None = None,
) -> None:
    """Finalize a meta.etl_runs row with status, duration_ms, and row metrics."""
    _require_in(status, VALID_RUN_STATUSES, "run status")

    cur = conn.execute(
        """
        UPDATE meta.etl_runs
        SET status = %s,
            finished_at = clock_timestamp(),
            duration_ms = GREATEST(
                0,
                ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - started_at)) * 1000)::INT
            ),
            rows_extracted = %s,
            rows_loaded = %s,
            rows_scd2_versioned = %s,
            rows_rejected = %s,
            error_summary = %s
        WHERE run_id = %s
        """,
        (
            status,
            rows_extracted,
            rows_loaded,
            rows_scd2_versioned,
            rows_rejected,
            error_summary,
            run_id,
        ),
    )
    if cur.rowcount == 0:
        raise ValueError(f"Unknown run_id={run_id} in meta.etl_runs")


def log_step_start(
    conn: psycopg.Connection,
    run_id: int,
    step_name: str,
    bpmn_lane: str,
    task_type: str,
) -> int:
    """Insert a RUNNING BPMN step row into meta.etl_step_logs and return step_log_id."""
    if not step_name or not step_name.strip():
        raise ValueError("step_name must not be empty")
    _require_in(bpmn_lane, VALID_BPMN_LANES, "bpmn_lane")
    _require_in(task_type, VALID_TASK_TYPES, "task_type")

    row = conn.execute(
        """
        INSERT INTO meta.etl_step_logs (
            run_id, step_name, bpmn_lane, task_type, status, started_at
        ) VALUES (%s, %s, %s, %s, 'RUNNING', clock_timestamp())
        RETURNING step_log_id
        """,
        (run_id, step_name.strip()[:100], bpmn_lane, task_type),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to insert meta.etl_step_logs row")
    return int(row[0])


def log_step_end(
    conn: psycopg.Connection,
    step_log_id: int,
    status: str,
    input_rows: int = 0,
    output_rows: int = 0,
    rejected_rows: int = 0,
    detail_json: dict[str, Any] | None = None,
) -> None:
    """Update a meta.etl_step_logs row with completion status, duration, and metrics."""
    _require_in(status, VALID_STEP_STATUSES, "step status")
    detail_str = _to_jsonb_str(detail_json)

    cur = conn.execute(
        """
        UPDATE meta.etl_step_logs
        SET status = %s,
            finished_at = clock_timestamp(),
            duration_ms = GREATEST(
                0,
                ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - started_at)) * 1000)::INT
            ),
            input_rows = %s,
            output_rows = %s,
            rejected_rows = %s,
            detail_json = %s::jsonb
        WHERE step_log_id = %s
        """,
        (status, input_rows, output_rows, rejected_rows, detail_str, step_log_id),
    )
    if cur.rowcount == 0:
        raise ValueError(f"Unknown step_log_id={step_log_id} in meta.etl_step_logs")


def record_error(
    conn: psycopg.Connection,
    run_id: int,
    source_name: str,
    natural_key: str,
    error_code: str,
    error_message: str,
    raw_payload: dict[str, Any],
) -> int:
    """Quarantine a rejected source record into meta.etl_error_log and return error_id."""
    payload_str = _to_jsonb_str(raw_payload)
    row = conn.execute(
        """
        INSERT INTO meta.etl_error_log (
            run_id, source_name, natural_key, error_code, error_message, raw_payload
        ) VALUES (%s, %s, %s, %s, %s, %s::jsonb)
        RETURNING error_id
        """,
        (
            run_id,
            str(source_name)[:64],
            str(natural_key)[:120],
            str(error_code)[:40],
            str(error_message),
            payload_str,
        ),
    ).fetchone()
    if row is None:
        raise RuntimeError("Failed to insert meta.etl_error_log row")
    return int(row[0])


def get_watermark(conn: psycopg.Connection, source_name: str) -> datetime:
    """Return the persisted UTC watermark for source_name, or EPOCH_WATERMARK if absent."""
    row = conn.execute(
        "SELECT last_extracted_at FROM meta.etl_watermarks WHERE source_name = %s",
        (source_name,),
    ).fetchone()
    if row is None or row[0] is None:
        return EPOCH_WATERMARK
    return _ensure_utc(row[0])


def set_watermark(
    conn: psycopg.Connection,
    source_name: str,
    ts: datetime,
    run_id: int,
) -> None:
    """Upsert the incremental extraction watermark for source_name."""
    if not source_name or not source_name.strip():
        raise ValueError("source_name must not be empty")
    normalized_ts = _ensure_utc(ts)
    conn.execute(
        """
        INSERT INTO meta.etl_watermarks (source_name, last_extracted_at, last_run_id)
        VALUES (%s, %s, %s)
        ON CONFLICT (source_name) DO UPDATE SET
            last_extracted_at = EXCLUDED.last_extracted_at,
            last_run_id = EXCLUDED.last_run_id
        """,
        (source_name.strip()[:64], normalized_ts, run_id),
    )
