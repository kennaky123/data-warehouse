import pytest


@pytest.fixture(scope="module", autouse=True)
def _verify_seeded_dw():
    """Verify baseline seeded DW rows and refreshed MVs exist before OLAP tests."""
    from app.db import close_pools, get_dw_pool

    with get_dw_pool().connection() as conn:
        sales_cnt = conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
        inv_cnt = conn.execute("SELECT COUNT(*) FROM dw.fact_inventory_snapshot").fetchone()[0]
        mv_cnt = conn.execute("SELECT COUNT(*) FROM mart.mv_sales_monthly_category_region").fetchone()[0]
    if sales_cnt == 0 or inv_cnt == 0 or mv_cnt == 0:
        raise RuntimeError(
            "techretail_dw must be seeded and MVs refreshed before running OLAP tests "
            "(run `python -m scripts.seed_dw_bulk`)."
        )
    yield
    close_pools()


def test_olap_rejects_unwhitelisted_fields(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    # 1. SQL injection in dimension axis
    with pytest.raises(ValueError):
        execute_olap_query(
            dw_conn,
            OlapQueryRequest(
                cube="sales",
                rows=["category_name; DROP TABLE dw.fact_sales"],
                columns=[],
                measures=["net_sales_vnd"],
            ),
        )

    # 2. Unknown measure / unknown filter / non-integer year filter
    with pytest.raises(ValueError):
        execute_olap_query(
            dw_conn,
            OlapQueryRequest(cube="sales", rows=["category_name"], columns=[], measures=["drop_table"]),
        )
    with pytest.raises(ValueError):
        execute_olap_query(
            dw_conn,
            OlapQueryRequest(
                cube="sales",
                rows=["category_name"],
                columns=[],
                measures=["net_sales_vnd"],
                filters={"evil_col": ["x"]},
            ),
        )
    with pytest.raises(ValueError):
        execute_olap_query(
            dw_conn,
            OlapQueryRequest(
                cube="sales",
                rows=["category_name"],
                columns=[],
                measures=["net_sales_vnd"],
                filters={"calendar_year": ["2025; DROP"]},
            ),
        )

    # 3. Cross-cube incompatible dimensions & measures + invalid WINDOW pairing
    for req in (
        OlapQueryRequest(cube="sales", rows=["warehouse_name"], measures=["net_sales_vnd"]),
        OlapQueryRequest(cube="inventory", rows=["customer_type"], measures=["ending_stock_qty"]),
        OlapQueryRequest(cube="drill_across", rows=["channel_code"], measures=["net_sales_vnd"]),
        OlapQueryRequest(cube="sales", rows=["category_name"], measures=["ending_stock_qty"]),
        OlapQueryRequest(cube="sales", rows=["category_name"], measures=["stock_turnover_ratio"]),
        OlapQueryRequest(
            cube="sales",
            rows=["category_name"],
            measures=["net_sales_vnd"],
            olap_mode="WINDOW",
            window_fn="NONE",
        ),
    ):
        with pytest.raises(ValueError):
            execute_olap_query(dw_conn, req)


def test_olap_supports_rollup_cube_window_fiscal_and_mart_routing(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    # MV1 routing: mart.mv_sales_monthly_category_region
    res_mv = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "region_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd", "gross_profit_vnd"],
            olap_mode="STANDARD",
        ),
    )
    assert res_mv.source_layer == "mart"
    assert len(res_mv.rows) > 0
    assert res_mv.execution_ms >= 0
    assert isinstance(res_mv.equivalent_mdx, str) and len(res_mv.equivalent_mdx) > 0

    # MV2 routing: mart.mv_sales_customer_segment_quarter
    res_seg_mv = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["customer_type", "customer_segment"],
            columns=["calendar_quarter"],
            measures=["net_sales_vnd"],
            olap_mode="STANDARD",
        ),
    )
    assert res_seg_mv.source_layer == "mart"
    assert len(res_seg_mv.rows) > 0

    # Alternative Hierarchy (KPI Q01): Calendar -> Fiscal (April 1 start)
    res_fiscal = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd", "gross_profit_vnd"],
            calendar_mode="FISCAL",
            olap_mode="STANDARD",
        ),
    )
    assert "fiscal_year" in res_fiscal.columns
    fiscal_years = {r["fiscal_year"] for r in res_fiscal.rows}
    assert 2022 in fiscal_years  # Jan-Mar 2023 falls in FY2022

    # ROLLUP / CUBE / GROUPING SETS (KPIs Q02, Q03)
    for mode in ("ROLLUP", "CUBE", "GROUPING_SETS"):
        r = execute_olap_query(
            dw_conn,
            OlapQueryRequest(
                cube="sales",
                rows=["channel_code", "category_name"],
                columns=["region_name"],
                measures=["net_sales_vnd"],
                olap_mode=mode,
            ),
        )
        assert r.source_layer == "dw"
        assert mode.replace("_", " ") in r.executed_sql
        assert "grouping_bitmask" in r.columns
        assert any(row["grouping_bitmask"] > 0 for row in r.rows)

    # Window MOV_AVG_3M (KPI Q10)
    r_win = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "calendar_year", "calendar_month"],
            columns=[],
            measures=["net_sales_vnd"],
            olap_mode="WINDOW",
            window_fn="MOV_AVG_3M",
        ),
    )
    assert "ROWS BETWEEN 2 PRECEDING AND CURRENT ROW" in r_win.executed_sql
    assert "mov_avg_3m" in r_win.columns
    assert len(r_win.rows) > 0


def test_drill_across_semi_additive_and_zero_stock(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    # KPI Q12: Drill-across without explicitly requesting `quantity`
    res = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="drill_across",
            rows=["calendar_year", "calendar_month", "category_name", "region_name"],
            columns=[],
            measures=["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
            filters={"calendar_year": [2025]},
        ),
    )
    assert res.source_layer == "dw"
    assert "MAX(inv.snapshot_date_key)" in res.executed_sql
    assert "NULLIF(" in res.executed_sql
    assert len(res.rows) > 0

    # Remove Jan 2025 inventory inside rollback-isolated dw_conn to force 0 stock
    dw_conn.execute(
        "DELETE FROM dw.fact_inventory_snapshot WHERE snapshot_date_key BETWEEN 20250101 AND 20250131"
    )
    res_zero = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="drill_across",
            rows=["calendar_year", "calendar_month", "category_name", "region_name"],
            columns=[],
            measures=["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
            filters={"calendar_year": [2025], "calendar_month": [1]},
        ),
    )
    assert len(res_zero.rows) > 0
    assert all(r["ending_stock_qty"] == 0 for r in res_zero.rows)
    assert all(r["stock_turnover_ratio"] is None for r in res_zero.rows)


def test_employee_recursive_tree_and_b2c_b2b_generalized_and_promo_bridge(dw_conn):
    from app.olap.query_builder import execute_olap_query, get_employee_tree
    from app.schemas import OlapQueryRequest

    # KPI Q06: Recursive employee hierarchy
    tree = get_employee_tree(dw_conn)
    assert len(tree) >= 12
    assert tree[0]["depth"] == 0
    assert tree[0]["team_size"] == len(tree)
    assert tree[0]["team_net_sales_vnd"] >= tree[0]["personal_net_sales_vnd"]
    assert all(node["territory_count"] >= 1 for node in tree)

    # Filtered subtree + year slice
    sub_mgr = next(n for n in tree if n["depth"] == 1 and n["team_size"] > 1)
    subtree = get_employee_tree(dw_conn, manager_key=sub_mgr["employee_key"], calendar_year=2025)
    assert 1 < len(subtree) < len(tree)
    assert subtree[0]["employee_key"] == sub_mgr["employee_key"]
    assert subtree[0]["depth"] == 0

    # KPI Q04: Generalized Hierarchy B2C & B2B
    r_b2c = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["age_group", "profession"],
            columns=[],
            measures=["net_sales_vnd", "avg_order_value"],
            filters={"customer_type": ["B2C"]},
        ),
    )
    assert len(r_b2c.rows) > 0
    assert all(r["age_group"] is not None and r["profession"] is not None for r in r_b2c.rows)

    r_b2b = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["industry", "company_size"],
            columns=[],
            measures=["net_sales_vnd", "avg_order_value"],
            filters={"customer_type": ["B2B"]},
        ),
    )
    assert len(r_b2b.rows) > 0
    assert all(r["industry"] is not None and r["company_size"] is not None for r in r_b2b.rows)

    fact_total = float(dw_conn.execute("SELECT COALESCE(SUM(net_sales_vnd), 0) FROM dw.fact_sales").fetchone()[0])

    # KPI Q08: M:N Promotion Bridge weighted total matches fact_sales (NFR-04)
    r_promo = execute_olap_query(
        dw_conn,
        OlapQueryRequest(cube="sales", rows=["promo_code"], columns=[], measures=["net_sales_vnd", "discount_rate"]),
    )
    assert "weight_factor" in r_promo.executed_sql
    promo_sum = sum(r["net_sales_vnd"] for r in r_promo.rows)
    assert abs(promo_sum - fact_total) < 0.01

    # KPI Q07: Nonstrict Employee Territory Bridge weighted total matches fact_sales
    r_terr = execute_olap_query(
        dw_conn,
        OlapQueryRequest(cube="sales", rows=["territory_city"], columns=[], measures=["net_sales_vnd"]),
    )
    assert "weight_factor" in r_terr.executed_sql
    terr_sum = sum(r["net_sales_vnd"] for r in r_terr.rows)
    assert abs(terr_sum - fact_total) < 0.01


def test_window_functions_rank_mov_avg_and_ytd(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    # KPI Q09: RANK & share within category
    r_rank = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "product_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd"],
            filters={"calendar_year": [2025]},
            olap_mode="WINDOW",
            window_fn="RANK",
            limit=200,
        ),
    )
    assert "RANK() OVER" in r_rank.executed_sql
    assert "rank_pos" in r_rank.columns and "share_of_partition" in r_rank.columns
    assert any(row["rank_pos"] == 1 for row in r_rank.rows)

    # KPI Q10: YTD cumulative sum
    r_ytd = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "calendar_year", "calendar_month"],
            columns=[],
            measures=["net_sales_vnd"],
            filters={"calendar_year": [2025], "category_name": ["Laptop"]},
            olap_mode="WINDOW",
            window_fn="YTD",
        ),
    )
    assert "ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW" in r_ytd.executed_sql
    assert "ytd_total" in r_ytd.columns
    ordered = sorted(r_ytd.rows, key=lambda x: x["calendar_month"])
    assert len(ordered) == 12
    for idx in range(1, len(ordered)):
        assert ordered[idx]["ytd_total"] >= ordered[idx - 1]["ytd_total"]
    assert abs(ordered[-1]["ytd_total"] - sum(r["net_sales_vnd"] for r in ordered)) < 0.01


def test_inventory_semi_additive_mart_routing_and_year_rollup(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    # KPI Q11: Monthly warehouse x category routes to mart.mv_inventory_monthly_summary
    r_mv = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="inventory",
            rows=["calendar_year", "calendar_month", "warehouse_name", "category_name"],
            columns=[],
            measures=["ending_stock_qty", "ending_stock_value_vnd"],
            filters={"calendar_year": [2025]},
        ),
    )
    assert r_mv.source_layer == "mart"
    assert len(r_mv.rows) > 0

    # Year rollup MUST NOT route to MV or sum 12 months; equals Dec 2025 ending stock
    r_yr = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="inventory",
            rows=["calendar_year"],
            columns=[],
            measures=["ending_stock_qty"],
            filters={"calendar_year": [2025]},
        ),
    )
    assert r_yr.source_layer == "dw"
    assert "MAX(inv.snapshot_date_key)" in r_yr.executed_sql
    assert len(r_yr.rows) == 1

    last_month = max(r["calendar_month"] for r in r_mv.rows)
    dec_stock = sum(r["ending_stock_qty"] for r in r_mv.rows if r["calendar_month"] == last_month)
    assert r_yr.rows[0]["ending_stock_qty"] == dec_stock


def test_parallel_supplier_and_non_additive_measures_and_empty_slice(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    # KPI Q05: Parallel Supplier Hierarchy + non-additive ratios
    r_par = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["country_name", "origin_country", "origin_region"],
            columns=[],
            measures=["net_sales_vnd", "gross_margin_pct", "discount_rate", "line_count"],
        ),
    )
    assert len(r_par.rows) > 0
    assert all(0.0 <= row["discount_rate"] <= 1.0 for row in r_par.rows if row["discount_rate"] is not None)

    # Empty slice (App_flow.md Edge Case / MDX NON EMPTY)
    r_empty = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name"],
            columns=[],
            measures=["net_sales_vnd"],
            filters={"region_name": ["Atlantis"]},
        ),
    )
    assert r_empty.rows == []
    assert r_empty.columns == ["category_name", "net_sales_vnd"]
    assert r_empty.execution_ms >= 0


def test_semi_additive_rollup_and_drill_across_rollup_do_not_oversum_time(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    r_std_yr = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="inventory",
            rows=["calendar_year"],
            measures=["ending_stock_qty", "ending_stock_value_vnd"],
            filters={"calendar_year": [2025]},
        ),
    )
    true_2025_qty = r_std_yr.rows[0]["ending_stock_qty"]
    true_2025_val = r_std_yr.rows[0]["ending_stock_value_vnd"]

    r_inv_rollup = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="inventory",
            rows=["calendar_year", "calendar_month", "warehouse_name"],
            measures=["ending_stock_qty", "ending_stock_value_vnd"],
            filters={"calendar_year": [2025]},
            olap_mode="ROLLUP",
            limit=500,
        ),
    )
    yr_sub = next(r for r in r_inv_rollup.rows if r["grouping_bitmask"] == 3)
    grand = next(r for r in r_inv_rollup.rows if r["grouping_bitmask"] == 7)
    assert yr_sub["ending_stock_qty"] == true_2025_qty
    assert abs(yr_sub["ending_stock_value_vnd"] - true_2025_val) < 0.01
    assert grand["ending_stock_qty"] == true_2025_qty

    r_drill_yr = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="drill_across",
            rows=["calendar_year"],
            measures=["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
            filters={"calendar_year": [2025]},
        ),
    )
    true_turnover = r_drill_yr.rows[0]["stock_turnover_ratio"]

    r_drill_rollup = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="drill_across",
            rows=["calendar_year", "calendar_month", "category_name"],
            measures=["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
            filters={"calendar_year": [2025]},
            olap_mode="ROLLUP",
            limit=500,
        ),
    )
    drill_yr_sub = next(r for r in r_drill_rollup.rows if r["grouping_bitmask"] == 3)
    assert drill_yr_sub["ending_stock_qty"] == true_2025_qty
    assert drill_yr_sub["stock_turnover_ratio"] == true_turnover


def test_line_count_weighted_across_promo_and_territory_bridges(dw_conn):
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    fact_lines = int(dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0])

    for rows in (["promo_code"], ["territory_city"], ["promo_code", "territory_city"]):
        res = execute_olap_query(
            dw_conn,
            OlapQueryRequest(
                cube="sales",
                rows=rows,
                measures=["net_sales_vnd", "line_count"],
                limit=5000,
            ),
        )
        total_lines = sum(r["line_count"] for r in res.rows)
        assert abs(total_lines - fact_lines) < 0.5


def test_empty_filter_lists_and_int4_overflow_rejected(dw_conn):
    from app.olap.query_builder import execute_olap_query, get_employee_tree
    from app.schemas import OlapQueryRequest

    for bad_filters in (
        {"evil_col": []},
        {"warehouse_name": []},
        {"calendar_year": [9999999999]},
    ):
        with pytest.raises(ValueError):
            execute_olap_query(
                dw_conn,
                OlapQueryRequest(
                    cube="sales",
                    rows=["category_name"],
                    measures=["net_sales_vnd"],
                    filters=bad_filters,
                ),
            )

    with pytest.raises(ValueError):
        get_employee_tree(dw_conn, manager_key=9999999999)
    with pytest.raises(ValueError):
        get_employee_tree(dw_conn, calendar_year=9999999999)
