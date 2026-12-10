"""ETL Studio, BPMN Audit & SCD History REST router (/api/v1/etl/*)."""

from __future__ import annotations

from decimal import Decimal
import threading
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query
import psycopg

from app.db import get_dw_conn
from app.etl.orchestrator import run_etl
from app.schemas import (
    EtlErrorLogItem,
    EtlRunDetailResponse,
    EtlRunRequest,
    EtlRunsResponse,
    EtlRunSummary,
    EtlStepLogItem,
    EtlWatermarkItem,
    ScdHistoryResponse,
    ScdVersionItem,
)

router = APIRouter(prefix="/api/v1/etl", tags=["etl"])

_etl_run_lock = threading.Lock()


def _normalize_attr(val: Any) -> Any:
    """Convert Decimal attributes to float for consistent comparison and JSON output."""
    if isinstance(val, Decimal):
        return float(val)
    return val


def _compute_changed_fields(
    prev_attrs: dict[str, Any],
    curr_attrs: dict[str, Any],
) -> list[str]:
    """Return ordered attribute keys whose normalized values differ from the previous version."""
    return [
        key
        for key, curr_val in curr_attrs.items()
        if _normalize_attr(prev_attrs.get(key)) != _normalize_attr(curr_val)
    ]


@router.post("/run", response_model=EtlRunDetailResponse)
def trigger_etl_run(
    payload: EtlRunRequest | None = Body(default=None),
) -> EtlRunDetailResponse:
    """Execute the 9-step BPMN ETL pipeline with exclusive lock protection."""
    req = payload or EtlRunRequest()
    if not _etl_run_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="An ETL run is already in progress",
        )
    try:
        try:
            result = run_etl(mode=req.mode, trigger_source=req.trigger_source)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return EtlRunDetailResponse(**result)
    finally:
        _etl_run_lock.release()


@router.get("/runs", response_model=EtlRunsResponse)
def list_etl_runs(
    limit: int = Query(default=20, ge=1, le=100),
    run_id: int | None = Query(default=None, ge=1),
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> EtlRunsResponse:
    """List recent ETL runs, BPMN step logs for the selected/latest run, errors, and watermarks."""
    run_rows = dw_conn.execute(
        """
        SELECT run_id, run_mode, trigger_source, status,
               started_at, finished_at, duration_ms,
               rows_extracted, rows_loaded, rows_scd2_versioned,
               rows_rejected, error_summary
        FROM meta.etl_runs
        ORDER BY run_id DESC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()

    runs = [
        EtlRunSummary(
            run_id=int(r[0]),
            run_mode=str(r[1]),
            trigger_source=str(r[2]),
            status=str(r[3]),
            started_at=r[4],
            finished_at=r[5],
            duration_ms=r[6],
            rows_extracted=int(r[7]),
            rows_loaded=int(r[8]),
            rows_scd2_versioned=int(r[9]),
            rows_rejected=int(r[10]),
            error_summary=r[11],
        )
        for r in run_rows
    ]

    if run_id is not None:
        exists = dw_conn.execute(
            "SELECT 1 FROM meta.etl_runs WHERE run_id = %s",
            (run_id,),
        ).fetchone()
        if exists is None:
            raise HTTPException(status_code=404, detail=f"ETL run_id={run_id} not found")
        selected_run_id: int | None = run_id
    else:
        selected_run_id = runs[0].run_id if runs else None

    latest_steps: list[EtlStepLogItem] = []
    if selected_run_id is not None:
        step_rows = dw_conn.execute(
            """
            SELECT step_log_id, run_id, step_name, bpmn_lane, task_type, status,
                   started_at, finished_at, duration_ms,
                   input_rows, output_rows, rejected_rows, detail_json
            FROM meta.etl_step_logs
            WHERE run_id = %s
            ORDER BY step_log_id ASC
            """,
            (selected_run_id,),
        ).fetchall()
        latest_steps = [
            EtlStepLogItem(
                step_log_id=int(s[0]),
                run_id=int(s[1]),
                step_name=str(s[2]),
                bpmn_lane=str(s[3]),
                task_type=str(s[4]),
                status=str(s[5]),
                started_at=s[6],
                finished_at=s[7],
                duration_ms=s[8],
                input_rows=int(s[9]),
                output_rows=int(s[10]),
                rejected_rows=int(s[11]),
                detail_json=s[12] or {},
            )
            for s in step_rows
        ]

    if run_id is not None:
        error_rows = dw_conn.execute(
            """
            SELECT error_id, run_id, source_name, natural_key,
                   error_code, error_message, raw_payload, created_at
            FROM meta.etl_error_log
            WHERE run_id = %s
            ORDER BY error_id DESC
            LIMIT 100
            """,
            (run_id,),
        ).fetchall()
    else:
        error_rows = dw_conn.execute(
            """
            SELECT error_id, run_id, source_name, natural_key,
                   error_code, error_message, raw_payload, created_at
            FROM meta.etl_error_log
            ORDER BY error_id DESC
            LIMIT 100
            """
        ).fetchall()

    errors = [
        EtlErrorLogItem(
            error_id=int(e[0]),
            run_id=int(e[1]),
            source_name=str(e[2]),
            natural_key=str(e[3]),
            error_code=str(e[4]),
            error_message=str(e[5]),
            raw_payload=e[6] or {},
            created_at=e[7],
        )
        for e in error_rows
    ]

    wm_rows = dw_conn.execute(
        """
        SELECT source_name, last_extracted_at, last_run_id
        FROM meta.etl_watermarks
        ORDER BY source_name ASC
        """
    ).fetchall()
    watermarks = [
        EtlWatermarkItem(
            source_name=str(w[0]),
            last_extracted_at=w[1],
            last_run_id=int(w[2]) if w[2] is not None else None,
        )
        for w in wm_rows
    ]

    return EtlRunsResponse(
        runs=runs,
        selected_run_id=selected_run_id,
        latest_steps=latest_steps,
        errors=errors,
        watermarks=watermarks,
    )


@router.get("/scd-history", response_model=ScdHistoryResponse)
def get_scd_history(
    entity: Literal["customer", "product"] = Query(...),
    id: int = Query(..., ge=1),
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> ScdHistoryResponse:
    """Return full SCD Type 1/2 version timeline and per-version diffs for a customer or product."""
    if entity == "customer":
        rows = dw_conn.execute(
            """
            SELECT c.customer_key, c.customer_id, c.customer_code, c.version_num,
                   c.is_current, c.effective_from, c.effective_to, c.row_hash,
                   c.full_name, c.email, c.phone, c.customer_type,
                   c.age_group, c.profession, c.industry, c.company_size,
                   c.customer_segment, c.loyalty_tier,
                   g.city_name, g.province_name, g.country_name
            FROM dw.dim_customer c
            JOIN dw.dim_geography g ON c.city_key = g.city_key
            WHERE c.customer_id = %s
            ORDER BY c.version_num ASC, c.customer_key ASC
            """,
            (id,),
        ).fetchall()
        attr_keys = (
            "full_name",
            "email",
            "phone",
            "customer_type",
            "age_group",
            "profession",
            "industry",
            "company_size",
            "customer_segment",
            "loyalty_tier",
            "city_name",
            "province_name",
            "country_name",
        )
        display_attr = "full_name"
    else:
        rows = dw_conn.execute(
            """
            SELECT p.product_key, p.product_id, p.sku, p.version_num,
                   p.is_current, p.effective_from, p.effective_to, p.row_hash,
                   p.product_name, p.brand, c.category_name, sc.subcategory_name,
                   s.supplier_name, s.origin_country,
                   p.list_price_vnd, p.unit_cost_vnd, p.is_discontinued
            FROM dw.dim_product p
            JOIN dw.dim_subcategory sc ON p.subcategory_key = sc.subcategory_key
            JOIN dw.dim_category c ON sc.category_key = c.category_key
            JOIN dw.dim_supplier s ON p.supplier_key = s.supplier_key
            WHERE p.product_id = %s
            ORDER BY p.version_num ASC, p.product_key ASC
            """,
            (id,),
        ).fetchall()
        attr_keys = (
            "product_name",
            "brand",
            "category_name",
            "subcategory_name",
            "supplier_name",
            "origin_country",
            "list_price_vnd",
            "unit_cost_vnd",
            "is_discontinued",
        )
        display_attr = "product_name"

    if not rows:
        raise HTTPException(status_code=404, detail=f"{entity} id={id} not found in DW")

    versions: list[ScdVersionItem] = []
    prev_attrs: dict[str, Any] | None = None
    current_version: int | None = None
    current_item: ScdVersionItem | None = None

    for row in rows:
        attrs = {
            key: _normalize_attr(val)
            for key, val in zip(attr_keys, row[8:])
        }
        changed = [] if prev_attrs is None else _compute_changed_fields(prev_attrs, attrs)
        item = ScdVersionItem(
            surrogate_key=int(row[0]),
            natural_id=int(row[1]),
            natural_code=str(row[2]),
            version_num=int(row[3]),
            is_current=bool(row[4]),
            effective_from=row[5],
            effective_to=row[6],
            row_hash=str(row[7]).strip(),
            attributes=attrs,
            changed_from_prev=changed,
        )
        versions.append(item)
        if item.is_current:
            current_version = item.version_num
            current_item = item
        prev_attrs = attrs

    ref_item = current_item or versions[-1]
    return ScdHistoryResponse(
        entity=entity,
        natural_id=ref_item.natural_id,
        natural_code=ref_item.natural_code,
        display_name=str(ref_item.attributes[display_attr]),
        version_count=len(versions),
        current_version=current_version,
        versions=versions,
    )
