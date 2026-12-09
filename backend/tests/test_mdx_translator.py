import pytest


def test_mdx_catalog_has_all_10_chapter4_queries():
    from app.olap.mdx_translator import MDX_REFERENCE_CATALOG

    assert len(MDX_REFERENCE_CATALOG) == 10
    required_keys = {"id", "title", "chapter_ref", "concept", "description", "mdx"}
    for idx, entry in enumerate(MDX_REFERENCE_CATALOG, start=1):
        assert required_keys.issubset(entry.keys())
        assert entry["id"] == f"MDX-{idx:02d}"
        assert all(isinstance(entry[k], str) and len(entry[k].strip()) > 0 for k in required_keys)

    joined = "\n".join(q["mdx"] for q in MDX_REFERENCE_CATALOG)
    for kw in (
        "NON EMPTY",
        "CROSSJOIN",
        "PARALLELPERIOD",
        "TOPCOUNT",
        "DATAMEMBER",
        "FORMAT_STRING",
        "FILTER",
        "ORDER",
        "BDESC",
        "AGGREGATE",
        "EXCLUDEEMPTY",
        "DESCENDANTS",
        "CURRENTMEMBER.PARENT",
        "LAG(2)",
    ):
        assert kw in joined


def test_translate_to_mdx_reflects_calendar_mode_measures_and_filters():
    from app.olap.mdx_translator import translate_to_mdx
    from app.schemas import OlapQueryRequest

    mdx = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name"],
            columns=["fiscal_quarter"],
            measures=["net_sales_vnd", "gross_profit_vnd"],
            filters={"region_name": ["Miền Nam"]},
            calendar_mode="FISCAL",
        )
    )
    assert "Measures.[Net Sales VND]" in mdx
    assert "Measures.[Gross Profit VND]" in mdx
    assert "[Order Date].[Fiscal]" in mdx
    assert "[Geography].[Region Name].[Miền Nam]" in mdx
    assert "FROM [TechRetailSales]" in mdx
    assert "WHERE (" in mdx


def test_mdx_registries_match_whitelist_parity_and_reject_invalid_requests():
    from app.olap.mdx_translator import MDX_DIMENSIONS, MDX_MEASURES, translate_to_mdx
    from app.olap.whitelist import DIMENSIONS, MEASURES
    from app.schemas import OlapQueryRequest

    assert set(MDX_DIMENSIONS.keys()) == set(DIMENSIONS.keys())
    assert set(MDX_MEASURES.keys()) == set(MEASURES.keys())

    for bad_req in (
        OlapQueryRequest(cube="sales", rows=["unknown_dim"], measures=["net_sales_vnd"]),
        OlapQueryRequest(cube="sales", rows=["category_name"], measures=["unknown_measure"]),
        OlapQueryRequest(cube="sales", rows=["warehouse_name"], measures=["net_sales_vnd"]),
        OlapQueryRequest(
            cube="sales",
            rows=["category_name"],
            measures=["net_sales_vnd"],
            olap_mode="WINDOW",
            window_fn="NONE",
        ),
    ):
        with pytest.raises(ValueError):
            translate_to_mdx(bad_req)


def test_translate_to_mdx_subquery_for_dice_and_axis_conflict():
    from app.olap.mdx_translator import translate_to_mdx
    from app.schemas import OlapQueryRequest

    # Multi-value Dice + Axis overlap + Same-hierarchy Time filters -> Subquery, never duplicate in WHERE
    mdx_multi = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "region_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd"],
            filters={
                "region_name": ["Miền Bắc", "Miền Nam"],
                "calendar_year": [2025],
                "calendar_month": [1, 2],
                "channel_code": ["WEB"],
            },
        )
    )
    assert "FROM (" in mdx_multi
    assert "[Geography].[Region Name].[Miền Bắc]" in mdx_multi
    assert "[Geography].[Region Name].[Miền Nam]" in mdx_multi
    assert "[Order Date].[Calendar].[Calendar Year].[2025]" in mdx_multi
    assert "[Order Date].[Calendar].[Calendar Month].[1]" in mdx_multi
    assert "WHERE ( [Channel].[Channel Code].[WEB] )" in mdx_multi
    assert "[Geography].[Region Name].[Miền Bắc]" not in mdx_multi.split("WHERE")[-1]

    # Single-value filter whose hierarchy is already on ROWS must go to Subquery, not WHERE
    mdx_axis_conflict = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd"],
            filters={"category_name": ["Laptop"]},
        )
    )
    assert "FROM (" in mdx_axis_conflict
    assert "[Product].[Category Hierarchy].[Category Name].[Laptop]" in mdx_axis_conflict
    assert "\nWHERE " not in mdx_axis_conflict


def test_translate_to_mdx_empty_rows_and_all_cubes():
    from app.olap.mdx_translator import translate_to_mdx
    from app.schemas import OlapQueryRequest

    mdx_grand = translate_to_mdx(
        OlapQueryRequest(cube="sales", rows=[], columns=[], measures=["net_sales_vnd"])
    )
    assert "ON COLUMNS" in mdx_grand
    assert "ON ROWS" not in mdx_grand
    assert "FROM [TechRetailSales]" in mdx_grand

    mdx_inv = translate_to_mdx(
        OlapQueryRequest(
            cube="inventory",
            rows=["warehouse_name", "category_name"],
            columns=["calendar_month"],
            measures=["ending_stock_qty", "ending_stock_value_vnd"],
            filters={"calendar_year": [2025]},
        )
    )
    assert "FROM [TechRetailInventory]" in mdx_inv
    assert "[Snapshot Date].[Calendar].[Calendar Month].MEMBERS" in mdx_inv
    assert "[Snapshot Date].[Calendar].[Calendar Year].[2025]" in mdx_inv
    assert "CROSSJOIN(" in mdx_inv

    mdx_drill = translate_to_mdx(
        OlapQueryRequest(
            cube="drill_across",
            rows=["calendar_year", "category_name", "region_name"],
            columns=[],
            measures=["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
        )
    )
    assert "FROM [TechRetailConstellation]" in mdx_drill
    assert "Measures.[Stock Turnover Ratio]" in mdx_drill
    assert "IIF(" in mdx_drill


def test_translate_to_mdx_calculated_members_and_window_functions():
    from app.olap.mdx_translator import translate_to_mdx
    from app.schemas import OlapQueryRequest

    # Non-additive calculated members guard divide-by-zero with IIF + FORMAT_STRING
    mdx_calc = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["customer_type"],
            columns=[],
            measures=["net_sales_vnd", "avg_order_value", "discount_rate", "gross_margin_pct"],
        )
    )
    assert "WITH " in mdx_calc
    assert "MEMBER Measures.[Avg Order Value]" in mdx_calc
    assert "MEMBER Measures.[Discount Rate]" in mdx_calc
    assert "MEMBER Measures.[Gross Margin %]" in mdx_calc
    assert "IIF(" in mdx_calc
    assert "FORMAT_STRING" in mdx_calc

    # Window MOV_AVG_3M (LAG(2))
    mdx_mov = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "calendar_year", "calendar_month"],
            measures=["net_sales_vnd"],
            olap_mode="WINDOW",
            window_fn="MOV_AVG_3M",
        )
    )
    assert "Measures.[MovAvg 3M]" in mdx_mov
    assert "LAG(2)" in mdx_mov

    # Window YTD (PERIODSTODATE)
    mdx_ytd = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "calendar_year", "calendar_month"],
            measures=["net_sales_vnd"],
            calendar_mode="FISCAL",
            olap_mode="WINDOW",
            window_fn="YTD",
        )
    )
    assert "Measures.[YTD Total]" in mdx_ytd
    assert "PERIODSTODATE([Order Date].[Fiscal].[Fiscal Year]" in mdx_ytd

    # Window RANK (RANK + ORDER BDESC + Share Of Partition %)
    mdx_rank = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "product_name"],
            measures=["net_sales_vnd"],
            olap_mode="WINDOW",
            window_fn="RANK",
        )
    )
    assert "Measures.[Rank Pos]" in mdx_rank
    assert "Measures.[Share Of Partition %]" in mdx_rank
    assert "ORDER(" in mdx_rank and "BDESC" in mdx_rank

    # ROLLUP / CUBE include [All] subtotal members
    for mode in ("ROLLUP", "CUBE", "GROUPING_SETS"):
        mdx_agg = translate_to_mdx(
            OlapQueryRequest(
                cube="sales",
                rows=["channel_code", "category_name"],
                columns=["region_name"],
                measures=["net_sales_vnd"],
                olap_mode=mode,
            )
        )
        assert f"-- SQL/OLAP Mode: {mode}" in mdx_agg
        assert ".[All]" in mdx_agg


def test_translate_to_mdx_escapes_special_chars_and_wires_query_builder(dw_conn):
    from app.olap.mdx_translator import translate_to_mdx
    from app.olap.query_builder import execute_olap_query
    from app.schemas import OlapQueryRequest

    mdx_esc = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name"],
            measures=["net_sales_vnd"],
            filters={"region_name": ["Miền [Nam]\nTest"]},
        )
    )
    assert "[Geography].[Region Name].[Miền [Nam]] Test]" in mdx_esc

    # Mart-routed query
    res_mart = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "region_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd"],
        ),
    )
    assert res_mart.source_layer == "mart"
    assert "pending Task 8" not in res_mart.equivalent_mdx
    assert "FROM [TechRetailSales]" in res_mart.equivalent_mdx
    assert "Measures.[Net Sales VND]" in res_mart.equivalent_mdx

    # DW-routed query with FISCAL + WINDOW
    res_dw = execute_olap_query(
        dw_conn,
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "calendar_year", "calendar_month"],
            measures=["net_sales_vnd"],
            calendar_mode="FISCAL",
            olap_mode="WINDOW",
            window_fn="MOV_AVG_3M",
        ),
    )
    assert res_dw.source_layer == "dw"
    assert "Measures.[MovAvg 3M]" in res_dw.equivalent_mdx
    assert "[Order Date].[Fiscal]" in res_dw.equivalent_mdx


def test_rank_partition_semantics_and_multi_axis():
    from app.olap.mdx_translator import translate_to_mdx
    from app.schemas import OlapQueryRequest

    # KPI Q09 pattern: rows=["category_name", "product_name"], columns=["calendar_year"]
    mdx_q09 = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "product_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd"],
            olap_mode="WINDOW",
            window_fn="RANK",
        )
    )
    rank_line = next(line for line in mdx_q09.splitlines() if "MEMBER Measures.[Rank Pos]" in line)
    share_line = next(line for line in mdx_q09.splitlines() if "MEMBER Measures.[Share Of Partition %]" in line)
    assert "[Product].[Category Hierarchy].[Product Name]" in rank_line
    assert "[Calendar Year]" not in rank_line
    assert "ANCESTOR([Product].[Category Hierarchy].CURRENTMEMBER, [Product].[Category Hierarchy].[Category Name])" in share_line
    assert "[Order Date].[Calendar].[All]" in share_line
    assert "[Product].[Category Hierarchy].[All]" not in share_line

    # Cross-hierarchy partition: rows=["region_name", "category_name"] -> denominator resets Category, not Geography
    mdx_cross = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["region_name", "category_name"],
            measures=["net_sales_vnd"],
            olap_mode="WINDOW",
            window_fn="RANK",
        )
    )
    cross_share = next(line for line in mdx_cross.splitlines() if "MEMBER Measures.[Share Of Partition %]" in line)
    assert "[Product].[Category Hierarchy].[All]" in cross_share
    assert "[Geography].[All]" not in cross_share


def test_same_hierarchy_levels_collapse_without_duplicate_axis_crossjoin():
    from app.olap.mdx_translator import translate_to_mdx
    from app.schemas import OlapQueryRequest

    # Same hierarchy on ROWS (B2C Age Group + Profession) must not CROSSJOIN itself
    mdx_b2c = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["age_group", "profession"],
            measures=["net_sales_vnd"],
        )
    )
    rows_line = next(line for line in mdx_b2c.splitlines() if "ON ROWS" in line)
    assert "CROSSJOIN(" not in rows_line
    assert "[Customer].[B2C Hierarchy].[Profession].MEMBERS" in rows_line

    # Same hierarchy across ROWS and COLUMNS must not place [Order Date].[Calendar] on both axes
    mdx_cross_axis = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["calendar_year"],
            columns=["calendar_month"],
            measures=["net_sales_vnd"],
        )
    )
    cols_line = next(line for line in mdx_cross_axis.splitlines() if "ON COLUMNS" in line)
    rows_line_2 = next(line for line in mdx_cross_axis.splitlines() if "ON ROWS" in line)
    assert "[Order Date].[Calendar]" in rows_line_2
    assert "[Order Date].[Calendar]" not in cols_line


def test_nested_subquery_layers_and_ytd_without_explicit_year():
    from app.olap.mdx_translator import translate_to_mdx
    from app.schemas import OlapQueryRequest

    mdx_multi = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "region_name"],
            columns=["calendar_year"],
            measures=["net_sales_vnd"],
            filters={
                "region_name": ["Miền Bắc", "Miền Nam"],
                "calendar_year": [2025],
                "calendar_month": [1, 2],
            },
        )
    )
    select_lines = [line for line in mdx_multi.splitlines() if "SELECT " in line]
    # Outer SELECT + 2 nested subquery SELECT layers (Calendar Year and Calendar Month separated)
    assert len(select_lines) == 3
    for sline in select_lines:
        assert not ("Calendar Year" in sline and "Calendar Month" in sline)

    # Ruling 2: YTD without year dimension on axes in CALENDAR and FISCAL modes
    mdx_ytd_cal = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "calendar_month"],
            measures=["net_sales_vnd"],
            calendar_mode="CALENDAR",
            olap_mode="WINDOW",
            window_fn="YTD",
        )
    )
    assert "PERIODSTODATE([Order Date].[Calendar].[Calendar Year], [Order Date].[Calendar].CURRENTMEMBER)" in mdx_ytd_cal

    mdx_ytd_fis = translate_to_mdx(
        OlapQueryRequest(
            cube="sales",
            rows=["category_name", "calendar_month"],
            measures=["net_sales_vnd"],
            calendar_mode="FISCAL",
            olap_mode="WINDOW",
            window_fn="YTD",
        )
    )
    assert "PERIODSTODATE([Order Date].[Fiscal].[Fiscal Year], [Order Date].[Fiscal].CURRENTMEMBER)" in mdx_ytd_fis
