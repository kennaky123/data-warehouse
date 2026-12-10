"""Physical Optimization Benchmark Lab REST router (/api/v1/benchmark/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
import psycopg

from app.benchmark.runner import SCENARIOS, get_benchmark_history, run_benchmark
from app.db import get_dw_conn
from app.schemas import (
    BenchmarkHistoryResponse,
    BenchmarkRunRequest,
    BenchmarkRunResponse,
    BenchmarkScenarioSummary,
)

router = APIRouter(prefix="/api/v1/benchmark", tags=["benchmark"])


@router.post("/run", response_model=BenchmarkRunResponse)
def execute_benchmark_run(
    req: BenchmarkRunRequest,
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> BenchmarkRunResponse:
    """Run all 3 physical optimization tiers and commit the persisted benchmark run."""
    try:
        with dw_conn.transaction():
            payload = run_benchmark(dw_conn, req.scenario_code)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return BenchmarkRunResponse(**payload)


@router.get("/history", response_model=BenchmarkHistoryResponse)
def read_benchmark_history(
    limit: int = Query(default=20, ge=1, le=200),
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> BenchmarkHistoryResponse:
    """Return available benchmark scenarios and persisted historical benchmark runs."""
    scenarios = [
        BenchmarkScenarioSummary(
            scenario_code=s.scenario_code,
            query_label=s.query_label,
            description=s.description,
            chapter_ref=s.chapter_ref,
            target_mv=s.target_mv,
        )
        for s in SCENARIOS.values()
    ]
    try:
        runs = get_benchmark_history(dw_conn, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return BenchmarkHistoryResponse(
        scenarios=scenarios,
        runs=[BenchmarkRunResponse(**r) for r in runs],
    )
