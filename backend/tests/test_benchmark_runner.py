import pytest


def test_benchmark_proves_partition_pruning_2025(dw_conn):
    from app.benchmark.runner import run_benchmark

    res = run_benchmark(dw_conn, "BM_SLICE_CHANNEL_CITY")
    assert res["scenario_code"] == "BM_SLICE_CHANNEL_CITY"
    assert res["speedup_factor"] >= 3.0
    assert "fact_sales_2025" in res["scanned_partitions"]
    for excluded in ("fact_sales_2023", "fact_sales_2024", "fact_sales_2026", "fact_sales_default"):
        assert excluded not in res["scanned_partitions"]
    assert res["pruning_proof"]["pruning_verified"] is True


def test_benchmark_mv_under_30ms_and_persisted(dw_conn):
    from app.benchmark.runner import run_benchmark

    res = run_benchmark(dw_conn, "BM_CAT_REG_MONTH")
    assert res["mv_ms"] < 30.0
    assert res["speedup_factor"] >= 3.0
    saved = dw_conn.execute(
        "SELECT COUNT(*) FROM meta.benchmark_runs WHERE benchmark_id = %s",
        (res["benchmark_id"],),
    ).fetchone()[0]
    assert saved == 1

    for key in ("explain_unoptimized", "explain_optimized", "explain_mv"):
        assert "Plan" in res[key]
        assert "Execution Time" in res[key]


def test_all_three_scenarios_prune_partitions_and_match_mv_totals(dw_conn):
    from app.benchmark.runner import SCENARIOS, run_benchmark

    for code in ("BM_CAT_REG_MONTH", "BM_CUST_SEG_QTR", "BM_SLICE_CHANNEL_CITY"):
        res = run_benchmark(dw_conn, code)
        assert res["mv_ms"] < 30.0
        assert res["speedup_factor"] >= 3.0
        assert res["partition_speedup_factor"] > 0
        assert res["scanned_partitions"] == ["fact_sales_2025"]

        unopt_parts = set(res["pruning_proof"]["unoptimized_scanned_partitions"])
        assert {"fact_sales_2023", "fact_sales_2024", "fact_sales_2025", "fact_sales_2026"}.issubset(
            unopt_parts
        )

        scenario = SCENARIOS[code]
        dw_cur = dw_conn.execute(scenario.dw_sql)
        dw_cols = [d.name for d in dw_cur.description]
        dw_rows = dw_cur.fetchall()

        mv_cur = dw_conn.execute(scenario.mv_sql)
        mv_cols = [d.name for d in mv_cur.description]
        mv_rows = mv_cur.fetchall()

        assert dw_cols == mv_cols
        assert len(dw_rows) == len(mv_rows) > 0

        sales_idx = dw_cols.index("total_net_sales_vnd")
        dw_total = sum(float(r[sales_idx]) for r in dw_rows)
        mv_total = sum(float(r[sales_idx]) for r in mv_rows)
        assert abs(dw_total - mv_total) < 0.01


def test_explain_parser_handles_elided_append_root_buffers_and_zero_ms_floor():
    from app.benchmark.runner import (
        build_pruning_proof,
        compute_speedup_factor,
        extract_buffer_stats,
        extract_scan_metadata,
        extract_scanned_partitions,
    )

    # PostgreSQL 16 often elides Append when static pruning leaves a single partition
    single_partition_doc = {
        "Plan": {
            "Node Type": "Aggregate",
            "Shared Hit Blocks": 120,
            "Shared Read Blocks": 5,
            "Temp Read Blocks": 0,
            "Temp Written Blocks": 0,
            "Plans": [
                {
                    "Node Type": "Bitmap Heap Scan",
                    "Relation Name": "fact_sales_2025",
                    "Shared Hit Blocks": 100,
                    "Shared Read Blocks": 4,
                    "Plans": [
                        {
                            "Node Type": "Bitmap Index Scan",
                            "Index Name": "idx_fact_sales_channel",
                            "Shared Hit Blocks": 20,
                            "Shared Read Blocks": 1,
                        }
                    ],
                }
            ],
        },
        "Execution Time": 2.5,
    }
    unopt_doc = {
        "Plan": {
            "Node Type": "Append",
            "Shared Hit Blocks": 4000,
            "Shared Read Blocks": 500,
            "Plans": [
                {"Node Type": "Seq Scan", "Relation Name": "fact_sales_2023"},
                {"Node Type": "Seq Scan", "Relation Name": "fact_sales_2024"},
                {"Node Type": "Seq Scan", "Relation Name": "fact_sales_2025"},
                {"Node Type": "Seq Scan", "Relation Name": "fact_sales_2026"},
            ],
        },
        "Execution Time": 50.0,
    }
    mv_doc = {
        "Plan": {
            "Node Type": "Seq Scan",
            "Relation Name": "mv_sales_monthly_category_region",
            "Shared Hit Blocks": 4,
            "Shared Read Blocks": 0,
        },
        "Execution Time": 0.05,
    }

    assert extract_scanned_partitions(single_partition_doc) == ["fact_sales_2025"]
    scan_types, indexes_used = extract_scan_metadata(single_partition_doc)
    assert scan_types == ["Bitmap Heap Scan", "Bitmap Index Scan"]
    assert indexes_used == ["idx_fact_sales_channel"]

    # Root-only buffers must not double-count child node blocks (120+5=125, not 125+104+21)
    buf = extract_buffer_stats(single_partition_doc)
    assert buf == {
        "shared_hit": 120,
        "shared_read": 5,
        "total_blocks": 125,
        "temp_read": 0,
        "temp_written": 0,
    }

    proof = build_pruning_proof(unopt_doc, single_partition_doc, mv_doc)
    assert proof["pruning_verified"] is True
    assert proof["optimized_scanned_partitions"] == ["fact_sales_2025"]
    assert "fact_sales_2023" in proof["pruned_partitions"]

    # Sub-ms floor avoids division by zero
    assert compute_speedup_factor(12.5, 0.0) == 1250.0
    assert compute_speedup_factor(12.5, 0.004) == 1250.0


def test_benchmark_rejects_invalid_scenario_and_history_limit():
    from app.benchmark.runner import get_benchmark_history, run_benchmark

    for bad_code in ("BM_UNKNOWN", "", "BM_CAT_REG_MONTH; DROP TABLE meta.benchmark_runs"):
        with pytest.raises(ValueError):
            run_benchmark(None, bad_code)  # type: ignore[arg-type]

    for bad_limit in (0, -1, 201, True, "10"):
        with pytest.raises(ValueError):
            get_benchmark_history(None, limit=bad_limit)  # type: ignore[arg-type]


def test_benchmark_guc_isolation_buffers_and_history_ordering(dw_conn):
    from app.benchmark.runner import get_benchmark_history, run_benchmark

    res1 = run_benchmark(dw_conn, "BM_CUST_SEG_QTR")
    res2 = run_benchmark(dw_conn, "BM_SLICE_CHANNEL_CITY")

    # Tier 1 SET LOCAL flags must never leak into the caller connection
    for guc in (
        "enable_partition_pruning",
        "enable_indexscan",
        "enable_indexonlyscan",
        "enable_bitmapscan",
    ):
        val = dw_conn.execute(f"SHOW {guc}").fetchone()[0]
        assert val == "on"

    buffers = res2["pruning_proof"]["buffers"]
    assert buffers["unoptimized"]["total_blocks"] > buffers["mv"]["total_blocks"] >= 0

    history = get_benchmark_history(dw_conn, limit=2)
    assert len(history) == 2
    assert history[0]["benchmark_id"] == res2["benchmark_id"]
    assert history[1]["benchmark_id"] == res1["benchmark_id"]
    assert history[0]["scanned_partitions"] == ["fact_sales_2025"]
    assert history[0]["pruning_proof"]["pruning_verified"] is True
    assert history[0]["partition_speedup_factor"] == res2["partition_speedup_factor"]
