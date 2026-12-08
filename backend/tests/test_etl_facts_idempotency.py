from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

import pytest

from app.config import get_settings


@pytest.fixture(scope="module", autouse=True)
def _ensure_seeded_dw():
    """Ensure baseline OLTP and DW dimensions/time exist even on a clean database."""
    from app.db import close_pools, get_dw_pool, get_oltp_pool
    from scripts.seed_dw_bulk import populate_dw_dimensions

    with get_oltp_pool().connection() as oconn, get_dw_pool().connection() as dconn:
        oltp_orders = oconn.execute("SELECT COUNT(*) FROM public.orders").fetchone()[0]
        dw_cust = dconn.execute("SELECT COUNT(*) FROM dw.dim_customer").fetchone()[0]
        dw_time = dconn.execute("SELECT COUNT(*) FROM dw.dim_time WHERE time_key > 0").fetchone()[0]
    if oltp_orders < 30 or dw_cust < 40 or dw_time < 1461:
        populate_dw_dimensions()
    yield
    close_pools()


def test_fact_sales_point_in_time_scd2_binding(oltp_conn, dw_conn):
    from app.etl.fact_loaders import _lookup_scd2_version
    from app.etl.orchestrator import run_etl

    ext_dir = get_settings().external_data_dir
    suffix = uuid.uuid4().hex[:8].upper()
    old_order_no = f"PIT-OLD-{suffix}"
    new_order_no = f"PIT-NEW-{suffix}"

    # Verify pre-v1 effective_from fallback returns earliest version (v1) instead of v2
    t1 = datetime(2023, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    t_max = datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
    sample_versions = [
        (101, Decimal("100.00"), t1, t2, False),
        (202, Decimal("150.00"), t2, t_max, True),
    ]
    earliest = _lookup_scd2_version(sample_versions, datetime(2022, 6, 1, 0, 0, 0, tzinfo=timezone.utc))
    assert earliest is not None and earliest[0] == 101

    # 1. Trigger SCD2 price & cost change on product 1 at 2026-01-01T00:00:00Z.
    # Backdate product 1's hierarchy parents so GREATEST(p, sc, c, sup).updated_at == change_ts.
    change_ts = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    v1_row = dw_conn.execute(
        "SELECT product_key, unit_cost_vnd FROM dw.dim_product WHERE product_id = 1 AND is_current = TRUE"
    ).fetchone()
    assert v1_row is not None
    v1_key, v1_cost = int(v1_row[0]), Decimal(v1_row[1])
    new_price = Decimal("49990000.00")
    new_cost = (v1_cost + Decimal("2000000.00")).quantize(Decimal("0.01"))

    prod_parents = oltp_conn.execute(
        """
        SELECT p.subcategory_id, sc.category_id, p.supplier_id
        FROM public.products p
        JOIN public.subcategories sc ON sc.id = p.subcategory_id
        WHERE p.id = 1
        """
    ).fetchone()
    assert prod_parents is not None
    subcat_id, cat_id, sup_id = prod_parents
    oltp_conn.execute(
        "UPDATE public.subcategories SET updated_at = LEAST(updated_at, %s) WHERE id = %s",
        (change_ts, subcat_id),
    )
    oltp_conn.execute(
        "UPDATE public.categories SET updated_at = LEAST(updated_at, %s) WHERE id = %s",
        (change_ts, cat_id),
    )
    oltp_conn.execute(
        "UPDATE public.suppliers SET updated_at = LEAST(updated_at, %s) WHERE id = %s",
        (change_ts, sup_id),
    )
    oltp_conn.execute(
        """
        UPDATE public.products
        SET list_price_vnd = %s, unit_cost_vnd = %s, updated_at = %s
        WHERE id = 1
        """,
        (new_price, new_cost, change_ts),
    )

    # 2. Insert 1 order BEFORE change_ts (2025-06-15) and 1 order AFTER change_ts (2026-06-15)
    for order_no, order_dt, unit_price in (
        (old_order_no, datetime(2025, 6, 15, 10, 0, 0, tzinfo=timezone.utc), Decimal("39990000.00")),
        (new_order_no, datetime(2026, 6, 15, 10, 0, 0, tzinfo=timezone.utc), new_price),
    ):
        oid = oltp_conn.execute(
            """
            INSERT INTO public.orders (
                order_no, customer_id, employee_id, channel_code,
                order_date, ship_date, status, currency_code,
                shipping_city, shipping_province, shipping_country,
                freight_amount_orig, updated_at
            ) VALUES (
                %s, 1, 1, 'WEB',
                %s, %s, 'COMPLETED', 'VND',
                'Hà Nội', 'Hà Nội', 'Vietnam',
                0.00, NOW()
            ) RETURNING id
            """,
            (order_no, order_dt, order_dt + timedelta(days=2)),
        ).fetchone()[0]
        oltp_conn.execute(
            """
            INSERT INTO public.order_items (
                order_id, line_no, product_id, quantity, unit_price_orig, discount_rate, updated_at
            ) VALUES (%s, 1, 1, 2, %s, 0.0000, NOW())
            """,
            (oid, unit_price),
        )

    res = run_etl("FULL", "CLI", external_dir=ext_dir, oltp_conn=oltp_conn, dw_conn=dw_conn)
    assert res["status"] == "SUCCESS"
    assert res["rows_scd2_versioned"] >= 1

    old_fact = dw_conn.execute(
        "SELECT product_key, cogs_vnd, gross_profit_vnd, net_sales_vnd FROM dw.fact_sales WHERE order_no = %s",
        (old_order_no,),
    ).fetchone()
    new_fact = dw_conn.execute(
        "SELECT product_key, cogs_vnd, gross_profit_vnd, net_sales_vnd FROM dw.fact_sales WHERE order_no = %s",
        (new_order_no,),
    ).fetchone()
    assert old_fact is not None and new_fact is not None

    old_fact_prod_key, old_cogs, old_profit, old_net = old_fact
    new_fact_prod_key, new_cogs, new_profit, new_net = new_fact
    assert old_fact_prod_key == v1_key
    assert new_fact_prod_key != old_fact_prod_key
    assert old_cogs == (v1_cost * 2).quantize(Decimal("0.01"))
    assert new_cogs == (new_cost * 2).quantize(Decimal("0.01"))
    assert old_profit == old_net - old_cogs
    assert new_profit == new_net - new_cogs


def test_cancelled_excluded_unshipped_zero_and_missing_fx_quarantined(oltp_conn, dw_conn):
    from app.etl.orchestrator import run_etl

    ext_dir = get_settings().external_data_dir
    suffix = uuid.uuid4().hex[:8].upper()
    cancelled_no = f"CAN-{suffix}"
    unshipped_no = f"UNSH-{suffix}"
    bad_fx_no = f"NOFX-{suffix}"

    # 1. CANCELLED order -> excluded (not loaded, not error-logged)
    oid_can = oltp_conn.execute(
        """
        INSERT INTO public.orders (
            order_no, customer_id, employee_id, channel_code,
            order_date, ship_date, status, currency_code,
            shipping_city, shipping_province, shipping_country, freight_amount_orig, updated_at
        ) VALUES (
            %s, 1, 1, 'WEB',
            '2026-07-10 08:00:00+00', NULL, 'CANCELLED', 'VND',
            'Hà Nội', 'Hà Nội', 'Vietnam', 0.00, NOW()
        ) RETURNING id
        """,
        (cancelled_no,),
    ).fetchone()[0]
    oltp_conn.execute(
        "INSERT INTO public.order_items (order_id, line_no, product_id, quantity, unit_price_orig, discount_rate) "
        "VALUES (%s, 1, 1, 1, 10000000.00, 0.0000)",
        (oid_can,),
    )

    # 2. PAID order with ship_date=NULL -> loaded with ship_date_key = 0
    oid_unsh = oltp_conn.execute(
        """
        INSERT INTO public.orders (
            order_no, customer_id, employee_id, channel_code,
            order_date, ship_date, status, currency_code,
            shipping_city, shipping_province, shipping_country, freight_amount_orig, updated_at
        ) VALUES (
            %s, 1, 1, 'MOBILE',
            '2026-07-11 09:00:00+00', NULL, 'PAID', 'USD',
            'Hà Nội', 'Hà Nội', 'Vietnam', 10.00, NOW()
        ) RETURNING id
        """,
        (unshipped_no,),
    ).fetchone()[0]
    oltp_conn.execute(
        "INSERT INTO public.order_items (order_id, line_no, product_id, quantity, unit_price_orig, discount_rate) "
        "VALUES (%s, 1, 1, 1, 1000.00, 0.0500)",
        (oid_unsh,),
    )

    # 3. USD order on 2026-12-25 (exists in dim_time, missing in exchange_rates.csv which ends 2026-12-08) -> quarantined
    oid_nofx = oltp_conn.execute(
        """
        INSERT INTO public.orders (
            order_no, customer_id, employee_id, channel_code,
            order_date, ship_date, status, currency_code,
            shipping_city, shipping_province, shipping_country, freight_amount_orig, updated_at
        ) VALUES (
            %s, 1, 1, 'WEB',
            '2026-12-25 09:00:00+00', NULL, 'PAID', 'USD',
            'Hà Nội', 'Hà Nội', 'Vietnam', 5.00, NOW()
        ) RETURNING id
        """,
        (bad_fx_no,),
    ).fetchone()[0]
    oltp_conn.execute(
        "INSERT INTO public.order_items (order_id, line_no, product_id, quantity, unit_price_orig, discount_rate) "
        "VALUES (%s, 1, 1, 1, 500.00, 0.0000)",
        (oid_nofx,),
    )

    res = run_etl("FULL", "CLI", external_dir=ext_dir, oltp_conn=oltp_conn, dw_conn=dw_conn)
    assert res["status"] == "PARTIAL_ERROR"
    assert res["rows_rejected"] >= 1

    assert dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales WHERE order_no = %s", (cancelled_no,)).fetchone()[0] == 0
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales WHERE order_no = %s", (bad_fx_no,)).fetchone()[0] == 0

    ship_key = dw_conn.execute(
        "SELECT ship_date_key FROM dw.fact_sales WHERE order_no = %s", (unshipped_no,)
    ).fetchone()[0]
    assert ship_key == 0

    fx_errs = dw_conn.execute(
        "SELECT error_code, natural_key FROM meta.etl_error_log WHERE run_id = %s AND natural_key = %s",
        (res["run_id"], bad_fx_no),
    ).fetchall()
    assert len(fx_errs) == 1
    assert fx_errs[0][0] == "FX_RATE_NOT_FOUND"
    assert dw_conn.execute(
        "SELECT COUNT(*) FROM meta.etl_error_log WHERE run_id = %s AND natural_key = %s",
        (res["run_id"], cancelled_no),
    ).fetchone()[0] == 0


def test_freight_allocation_and_promo_bridge_normalization(oltp_conn, dw_conn):
    from app.etl.fact_loaders import normalize_promotion_weights
    from app.etl.orchestrator import run_etl

    # Pure unit check on 3-way unnormalized weights
    norm_3 = normalize_promotion_weights([(1, Decimal("0.5000")), (2, Decimal("0.5000")), (3, Decimal("0.5000"))])
    assert [w for _, w in norm_3] == [Decimal("0.3333"), Decimal("0.3333"), Decimal("0.3334")]
    assert sum(w for _, w in norm_3) == Decimal("1.0000")

    ext_dir = get_settings().external_data_dir
    suffix = uuid.uuid4().hex[:8].upper()
    order_no = f"FRT-{suffix}"

    oid = oltp_conn.execute(
        """
        INSERT INTO public.orders (
            order_no, customer_id, employee_id, channel_code,
            order_date, ship_date, status, currency_code,
            shipping_city, shipping_province, shipping_country, freight_amount_orig, updated_at
        ) VALUES (
            %s, 1, 1, 'WEB',
            '2026-08-15 10:00:00+00', '2026-08-17 10:00:00+00', 'COMPLETED', 'USD',
            'Hà Nội', 'Hà Nội', 'Vietnam', 15.00, NOW()
        ) RETURNING id
        """,
        (order_no,),
    ).fetchone()[0]
    # Line 1: 0 promos; Line 2: 3 promos with unnormalized weights (0.5, 0.5, 0.5)
    with oltp_conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO public.order_items (
                order_id, line_no, product_id, quantity, unit_price_orig, discount_rate
            ) VALUES (%s, %s, %s, %s, %s, %s)
            """,
            [
                (oid, 1, 1, 1, Decimal("100.00"), Decimal("0.0000")),
                (oid, 2, 2, 1, Decimal("300.00"), Decimal("0.1000")),
            ],
        )
        cur.executemany(
            """
            INSERT INTO public.order_promotions (order_id, line_no, promotion_id, allocation_weight)
            VALUES (%s, 2, %s, %s)
            """,
            [(oid, 1, Decimal("0.5000")), (oid, 2, Decimal("0.5000")), (oid, 3, Decimal("0.5000"))],
        )

    res = run_etl("FULL", "CLI", external_dir=ext_dir, oltp_conn=oltp_conn, dw_conn=dw_conn)
    assert res["status"] == "SUCCESS"

    lines = dw_conn.execute(
        """
        SELECT sales_fact_key, order_date_key, order_line_no, exchange_rate_to_vnd, freight_allocated_vnd
        FROM dw.fact_sales
        WHERE order_no = %s
        ORDER BY order_line_no
        """,
        (order_no,),
    ).fetchall()
    assert len(lines) == 2
    expected_total_freight = (Decimal("15.00") * Decimal(lines[0][3])).quantize(Decimal("0.01"))
    assert lines[0][4] + lines[1][4] == expected_total_freight
    assert lines[1][4] > lines[0][4]  # 300 USD line gets ~3x freight of 100 USD line

    # Line 1 (0 promos) -> promotion_key = 0, weight = 1.0000
    l1_bridge = dw_conn.execute(
        "SELECT promotion_key, weight_factor FROM dw.bridge_order_promotion "
        "WHERE sales_fact_key = %s AND order_date_key = %s",
        (lines[0][0], lines[0][1]),
    ).fetchall()
    assert l1_bridge == [(0, Decimal("1.0000"))]

    # Line 2 (3 promos) -> 3 positive promo keys summing to 1.0000
    l2_bridge = dw_conn.execute(
        "SELECT promotion_key, weight_factor FROM dw.bridge_order_promotion "
        "WHERE sales_fact_key = %s AND order_date_key = %s ORDER BY promotion_key",
        (lines[1][0], lines[1][1]),
    ).fetchall()
    assert len(l2_bridge) == 3
    assert all(pk > 0 for pk, _ in l2_bridge)
    assert sum(w for _, w in l2_bridge) == Decimal("1.0000")


def test_fact_inventory_upsert_valuation_and_quarantine(dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.fact_loaders import load_fact_inventory

    wh_code = dw_conn.execute("SELECT warehouse_code FROM dw.dim_warehouse ORDER BY warehouse_key LIMIT 1").fetchone()[0]
    sku, unit_cost = dw_conn.execute(
        "SELECT sku, unit_cost_vnd FROM dw.dim_product WHERE is_current = TRUE ORDER BY product_key LIMIT 1"
    ).fetchone()

    r1 = create_etl_run(dw_conn, "INCREMENTAL", "CLI")
    # Stage 2 duplicate keys in same batch (last wins -> qty 40), plus 1 bad warehouse + 1 bad sku
    with dw_conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO stg.stg_warehouse_stock (
                batch_run_id, snapshot_date, warehouse_code, sku,
                quantity_on_hand, quantity_reserved, units_received, units_sold_day
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (r1, date(2026, 12, 8), wh_code, sku, 25, 2, 5, 3),
                (r1, date(2026, 12, 8), wh_code, sku, 40, 4, 10, 6),
                (r1, date(2026, 12, 8), "WH-UNKNOWN", sku, 10, 0, 0, 0),
                (r1, date(2026, 12, 8), wh_code, "SKU-DOES-NOT-EXIST", 10, 0, 0, 0),
            ],
        )
    loaded1 = load_fact_inventory(dw_conn, r1)
    assert loaded1 == 1

    inv_row = dw_conn.execute(
        """
        SELECT inv.quantity_on_hand, inv.inventory_value_vnd
        FROM dw.fact_inventory_snapshot inv
        JOIN dw.dim_warehouse w ON w.warehouse_key = inv.warehouse_key
        JOIN dw.dim_product p ON p.product_key = inv.product_key
        WHERE inv.snapshot_date_key = 20261208 AND w.warehouse_code = %s AND p.sku = %s
        """,
        (wh_code, sku),
    ).fetchone()
    assert inv_row == (40, (Decimal(40) * Decimal(unit_cost)).quantize(Decimal("0.01")))

    err_codes = {
        r[0]
        for r in dw_conn.execute(
            "SELECT error_code FROM meta.etl_error_log WHERE run_id = %s", (r1,)
        ).fetchall()
    }
    assert {"WAREHOUSE_NOT_FOUND", "PRODUCT_NOT_FOUND"}.issubset(err_codes)

    # Re-load same key with updated quantity -> upsert in place (no duplicate PK)
    r2 = create_etl_run(dw_conn, "INCREMENTAL", "CLI")
    dw_conn.execute(
        """
        INSERT INTO stg.stg_warehouse_stock (
            batch_run_id, snapshot_date, warehouse_code, sku,
            quantity_on_hand, quantity_reserved, units_received, units_sold_day
        ) VALUES (%s, %s, %s, %s, 55, 5, 15, 2)
        """,
        (r2, date(2026, 12, 8), wh_code, sku),
    )
    loaded2 = load_fact_inventory(dw_conn, r2)
    assert loaded2 == 1
    updated_qty = dw_conn.execute(
        """
        SELECT inv.quantity_on_hand
        FROM dw.fact_inventory_snapshot inv
        JOIN dw.dim_warehouse w ON w.warehouse_key = inv.warehouse_key
        JOIN dw.dim_product p ON p.product_key = inv.product_key
        WHERE inv.snapshot_date_key = 20261208 AND w.warehouse_code = %s AND p.sku = %s
        """,
        (wh_code, sku),
    ).fetchone()[0]
    assert updated_qty == 55


def test_etl_incremental_idempotency_and_bridge_sum(oltp_conn, dw_conn):
    from app.etl.orchestrator import run_etl

    r1 = run_etl("INCREMENTAL", "CLI")
    assert r1["status"] == "SUCCESS"
    assert len(r1["steps"]) == 9
    count_after_1 = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]

    r2 = run_etl("INCREMENTAL", "CLI")
    assert r2["status"] == "SUCCESS"
    assert len(r2["steps"]) == 9
    count_after_2 = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
    assert count_after_1 == count_after_2

    diff = dw_conn.execute(
        """
        SELECT ABS(
            (SELECT COALESCE(SUM(net_sales_vnd), 0) FROM dw.fact_sales) -
            (SELECT COALESCE(SUM(f.net_sales_vnd * b.weight_factor), 0)
             FROM dw.fact_sales f
             JOIN dw.bridge_order_promotion b
               ON f.sales_fact_key = b.sales_fact_key AND f.order_date_key = b.order_date_key)
        )
        """
    ).fetchone()[0]
    assert float(diff) < 0.01


def test_orchestrator_9_steps_mv_refresh_and_watermark_retention(oltp_conn, dw_conn):
    from app.etl.audit import get_watermark
    from app.etl.orchestrator import run_etl

    ext_dir = get_settings().external_data_dir
    suffix = uuid.uuid4().hex[:8].upper()
    order_no = f"MV-{suffix}"

    # Insert a new valid order in 2026-12-08 with distinct large net_sales so MV delta is observable
    before_mv = dw_conn.execute(
        """
        SELECT COALESCE(SUM(total_net_sales_vnd), 0)
        FROM mart.mv_sales_monthly_category_region
        WHERE calendar_year = 2026 AND calendar_month = 12
        """
    ).fetchone()[0]

    oid = oltp_conn.execute(
        """
        INSERT INTO public.orders (
            order_no, customer_id, employee_id, channel_code,
            order_date, ship_date, status, currency_code,
            shipping_city, shipping_province, shipping_country, freight_amount_orig, updated_at
        ) VALUES (
            %s, 1, 1, 'WEB',
            '2026-12-08 11:00:00+00', '2026-12-08 15:00:00+00', 'COMPLETED', 'VND',
            'Hà Nội', 'Hà Nội', 'Vietnam', 0.00, NOW() + INTERVAL '1 minute'
        ) RETURNING id
        """,
        (order_no,),
    ).fetchone()[0]
    oltp_conn.execute(
        """
        INSERT INTO public.order_items (
            order_id, line_no, product_id, quantity, unit_price_orig, discount_rate, updated_at
        ) VALUES (%s, 1, 1, 1, 25000000.00, 0.0000, NOW() + INTERVAL '1 minute')
        """,
        (oid,),
    )

    r1 = run_etl("INCREMENTAL", "UI", external_dir=ext_dir, oltp_conn=oltp_conn, dw_conn=dw_conn)
    assert r1["status"] == "SUCCESS"
    assert [s["step_name"] for s in r1["steps"]] == [
        "01_extract_sources",
        "02_load_geography",
        "03_load_product_hierarchy",
        "04_load_customers",
        "05_load_employees_bridge",
        "06_load_fact_sales",
        "07_load_bridge_promotions",
        "08_load_fact_inventory",
        "09_refresh_marts",
    ]
    assert {s["bpmn_lane"] for s in r1["steps"]} == {
        "SOURCE_EXTRACT",
        "STAGING",
        "DW_TRANSFORM_LOAD",
        "MART_REFRESH",
    }

    after_mv = dw_conn.execute(
        """
        SELECT COALESCE(SUM(total_net_sales_vnd), 0)
        FROM mart.mv_sales_monthly_category_region
        WHERE calendar_year = 2026 AND calendar_month = 12
        """
    ).fetchone()[0]
    assert Decimal(after_mv) - Decimal(before_mv) >= Decimal("25000000.00")

    wm_orders_1 = get_watermark(dw_conn, "oltp_orders")
    # Second incremental run with 0 OLTP changes must retain the watermark (never regress)
    r2 = run_etl("INCREMENTAL", "UI", external_dir=ext_dir, oltp_conn=oltp_conn, dw_conn=dw_conn)
    assert r2["status"] == "SUCCESS"
    assert get_watermark(dw_conn, "oltp_orders") == wm_orders_1


def test_fact_inventory_purges_stale_scd2_product_key_on_reingest(oltp_conn, dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.dim_loaders import load_product_hierarchy
    from app.etl.extractors import extract_all_sources
    from app.etl.fact_loaders import load_fact_inventory

    ext_dir = get_settings().external_data_dir
    wh_code = dw_conn.execute("SELECT warehouse_code FROM dw.dim_warehouse ORDER BY warehouse_key LIMIT 1").fetchone()[0]
    v1_key, prod_id, sku, v1_cost = dw_conn.execute(
        "SELECT product_key, product_id, sku, unit_cost_vnd "
        "FROM dw.dim_product WHERE product_id = 1 AND is_current = TRUE"
    ).fetchone()

    # Run 1: ingest 2026-12-08 stock under v1 product_key
    r1 = create_etl_run(dw_conn, "INCREMENTAL", "CLI")
    dw_conn.execute(
        """
        INSERT INTO stg.stg_warehouse_stock (
            batch_run_id, snapshot_date, warehouse_code, sku,
            quantity_on_hand, quantity_reserved, units_received, units_sold_day
        ) VALUES (%s, %s, %s, %s, 20, 1, 5, 2)
        """,
        (r1, date(2026, 12, 8), wh_code, sku),
    )
    assert load_fact_inventory(dw_conn, r1) == 1

    # Trigger SCD2 v2 on product 1
    new_cost = (Decimal(v1_cost) + Decimal("500000.00")).quantize(Decimal("0.01"))
    oltp_conn.execute(
        "UPDATE public.products SET unit_cost_vnd = %s, updated_at = NOW() + INTERVAL '2 minutes' WHERE id = 1",
        (new_cost,),
    )
    r2 = create_etl_run(dw_conn, "INCREMENTAL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r2, "INCREMENTAL", ext_dir)
    load_product_hierarchy(dw_conn, r2)
    v2_key = dw_conn.execute(
        "SELECT product_key FROM dw.dim_product WHERE product_id = %s AND is_current = TRUE",
        (prod_id,),
    ).fetchone()[0]
    assert v2_key != v1_key

    # Run 2: re-ingest 2026-12-08 stock for same warehouse & SKU -> must replace v1 row, not double-count
    dw_conn.execute(
        "DELETE FROM stg.stg_warehouse_stock WHERE batch_run_id = %s",
        (r2,),
    )
    dw_conn.execute(
        """
        INSERT INTO stg.stg_warehouse_stock (
            batch_run_id, snapshot_date, warehouse_code, sku,
            quantity_on_hand, quantity_reserved, units_received, units_sold_day
        ) VALUES (%s, %s, %s, %s, 35, 2, 10, 4)
        """,
        (r2, date(2026, 12, 8), wh_code, sku),
    )
    assert load_fact_inventory(dw_conn, r2) == 1

    rows = dw_conn.execute(
        """
        SELECT inv.product_key, inv.quantity_on_hand, inv.inventory_value_vnd
        FROM dw.fact_inventory_snapshot inv
        JOIN dw.dim_warehouse w ON w.warehouse_key = inv.warehouse_key
        JOIN dw.dim_product p ON p.product_key = inv.product_key
        WHERE inv.snapshot_date_key = 20261208
          AND w.warehouse_code = %s
          AND p.product_id = %s
        """,
        (wh_code, prod_id),
    ).fetchall()
    assert len(rows) == 1
    assert rows[0] == (v2_key, 35, (Decimal(35) * new_cost).quantize(Decimal("0.01")))


def test_orchestrator_failed_refresh_does_not_advance_watermark(monkeypatch):
    from app.db import get_dw_pool
    from app.etl.audit import get_watermark
    from app.etl.orchestrator import run_etl

    with get_dw_pool().connection() as dconn:
        prev_row = dconn.execute(
            "SELECT last_extracted_at, last_run_id FROM meta.etl_watermarks WHERE source_name = 'oltp_orders'"
        ).fetchone()
        test_wm = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        dconn.execute(
            """
            INSERT INTO meta.etl_watermarks (source_name, last_extracted_at, last_run_id)
            VALUES ('oltp_orders', %s, NULL)
            ON CONFLICT (source_name) DO UPDATE SET
                last_extracted_at = EXCLUDED.last_extracted_at,
                last_run_id = NULL
            """,
            (test_wm,),
        )
        dconn.commit()

    def _boom(_dw_conn, _run_id):
        raise RuntimeError("Simulated Step 09 MV refresh failure")

    monkeypatch.setattr("app.etl.orchestrator.refresh_marts", _boom)

    try:
        with pytest.raises(RuntimeError, match="Simulated Step 09 MV refresh failure"):
            run_etl("INCREMENTAL", "CLI")

        with get_dw_pool().connection() as dconn:
            wm_after = get_watermark(dconn, "oltp_orders")
            failed_run = dconn.execute(
                "SELECT status, error_summary FROM meta.etl_runs ORDER BY run_id DESC LIMIT 1"
            ).fetchone()
            assert failed_run is not None
            assert failed_run[0] == "FAILED"
            assert "Simulated Step 09" in (failed_run[1] or "")
            assert wm_after == test_wm
    finally:
        with get_dw_pool().connection() as dconn:
            if prev_row is None:
                dconn.execute("DELETE FROM meta.etl_watermarks WHERE source_name = 'oltp_orders'")
            else:
                dconn.execute(
                    """
                    UPDATE meta.etl_watermarks
                    SET last_extracted_at = %s, last_run_id = %s
                    WHERE source_name = 'oltp_orders'
                    """,
                    (prev_row[0], prev_row[1]),
                )
            dconn.commit()


def test_customer_pit_quarantine_promo_replacement_and_full_idempotency(oltp_conn, dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.fact_loaders import load_bridge_promotions
    from app.etl.orchestrator import run_etl

    ext_dir = get_settings().external_data_dir
    suffix = uuid.uuid4().hex[:8].upper()

    # 1. Customer 1 SCD2 city change at 2026-01-01 + order BEFORE and AFTER
    cust_v1_key = dw_conn.execute(
        "SELECT customer_key FROM dw.dim_customer WHERE customer_id = 1 AND is_current = TRUE"
    ).fetchone()[0]
    cust_change_ts = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    oltp_conn.execute(
        """
        UPDATE public.customers
        SET city_name = 'Đà Nẵng', province_name = 'Đà Nẵng', loyalty_tier = 'GOLD', updated_at = %s
        WHERE id = 1
        """,
        (cust_change_ts,),
    )
    pit_cust_old = f"CPIT-OLD-{suffix}"
    pit_cust_new = f"CPIT-NEW-{suffix}"
    for ono, odt in (
        (pit_cust_old, datetime(2025, 5, 10, 10, 0, 0, tzinfo=timezone.utc)),
        (pit_cust_new, datetime(2026, 5, 10, 10, 0, 0, tzinfo=timezone.utc)),
    ):
        oid = oltp_conn.execute(
            """
            INSERT INTO public.orders (
                order_no, customer_id, employee_id, channel_code,
                order_date, ship_date, status, currency_code,
                shipping_city, shipping_province, shipping_country, freight_amount_orig, updated_at
            ) VALUES (
                %s, 1, 1, 'WEB', %s, %s, 'COMPLETED', 'VND',
                'Hà Nội', 'Hà Nội', 'Vietnam', 0.00, NOW()
            ) RETURNING id
            """,
            (ono, odt, odt + timedelta(days=1)),
        ).fetchone()[0]
        oltp_conn.execute(
            "INSERT INTO public.order_items (order_id, line_no, product_id, quantity, unit_price_orig, discount_rate) "
            "VALUES (%s, 1, 1, 1, 1000000.00, 0.0000)",
            (oid,),
        )

    # 2. Bad Atlantis customer (quarantined in Step 04) + order referencing it (quarantined in Step 06)
    bad_cust_id = oltp_conn.execute(
        """
        INSERT INTO public.customers (
            customer_code, full_name, email, phone, customer_type,
            age_group, profession, customer_segment, loyalty_tier,
            city_name, province_name, country_name, updated_at
        ) VALUES (
            %s, 'Atlantis Buyer', %s, '0900111222', 'B2C',
            '25-34', 'Diver', 'Mass Retail', 'STANDARD',
            'Atlantis City', 'Atlantis', 'Vietnam', NOW()
        ) RETURNING id
        """,
        (f"BAD-CUST-{suffix}", f"bad.{suffix.lower()}@techretail.local"),
    ).fetchone()[0]
    bad_cust_order = f"BCUST-{suffix}"
    oid_bad = oltp_conn.execute(
        """
        INSERT INTO public.orders (
            order_no, customer_id, employee_id, channel_code,
            order_date, ship_date, status, currency_code,
            shipping_city, shipping_province, shipping_country, freight_amount_orig, updated_at
        ) VALUES (
            %s, %s, 1, 'WEB', '2026-07-15 10:00:00+00', NULL, 'PAID', 'VND',
            'Hà Nội', 'Hà Nội', 'Vietnam', 0.00, NOW()
        ) RETURNING id
        """,
        (bad_cust_order, bad_cust_id),
    ).fetchone()[0]
    oltp_conn.execute(
        "INSERT INTO public.order_items (order_id, line_no, product_id, quantity, unit_price_orig, discount_rate) "
        "VALUES (%s, 1, 1, 1, 500000.00, 0.0000)",
        (oid_bad,),
    )

    r_full_1 = run_etl("FULL", "CLI", external_dir=ext_dir, oltp_conn=oltp_conn, dw_conn=dw_conn)
    assert r_full_1["status"] == "PARTIAL_ERROR"
    count_after_full_1 = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]

    # Repeated FULL run must be idempotent on dw.fact_sales
    r_full_2 = run_etl("FULL", "CLI", external_dir=ext_dir, oltp_conn=oltp_conn, dw_conn=dw_conn)
    assert r_full_2["status"] == "PARTIAL_ERROR"
    count_after_full_2 = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
    assert count_after_full_1 == count_after_full_2

    # Customer PIT SCD2 assertions
    ck_old = dw_conn.execute("SELECT customer_key FROM dw.fact_sales WHERE order_no = %s", (pit_cust_old,)).fetchone()[0]
    ck_new = dw_conn.execute("SELECT customer_key FROM dw.fact_sales WHERE order_no = %s", (pit_cust_new,)).fetchone()[0]
    assert ck_old == cust_v1_key
    assert ck_new != cust_v1_key

    # Quarantined customer order assertion
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales WHERE order_no = %s", (bad_cust_order,)).fetchone()[0] == 0
    cust_err = dw_conn.execute(
        "SELECT error_code FROM meta.etl_error_log WHERE run_id = %s AND natural_key = %s",
        (r_full_1["run_id"], bad_cust_order),
    ).fetchone()
    assert cust_err == ("CUSTOMER_NOT_FOUND",)

    # 3. PROMOTION_NOT_FOUND fallback to (0, 1.0000) and stale bridge deletion
    sf_key, od_key = dw_conn.execute(
        "SELECT sales_fact_key, order_date_key FROM dw.fact_sales WHERE order_no = %s",
        (pit_cust_new,),
    ).fetchone()
    dw_conn.execute(
        """
        INSERT INTO dw.bridge_order_promotion (sales_fact_key, order_date_key, promotion_key, weight_factor)
        VALUES (%s, %s, (SELECT promotion_key FROM dw.dim_promotion WHERE promotion_key > 0 LIMIT 1), 1.0000)
        ON CONFLICT (sales_fact_key, order_date_key, promotion_key) DO UPDATE SET weight_factor = 1.0000
        """,
        (sf_key, od_key),
    )
    dw_conn.execute(
        "DELETE FROM dw.bridge_order_promotion WHERE sales_fact_key = %s AND order_date_key = %s AND promotion_key = 0",
        (sf_key, od_key),
    )
    r_promo = create_etl_run(dw_conn, "INCREMENTAL", "CLI")
    dw_conn.execute(
        """
        INSERT INTO stg.stg_orders (
            batch_run_id, order_id, order_no, customer_id, employee_id, channel_code,
            order_date, ship_date, status, currency_code,
            shipping_city, shipping_province, shipping_country, freight_amount_orig, source_updated_at
        ) VALUES (
            %s, 999999, %s, 1, 1, 'WEB',
            '2026-05-10 10:00:00+00', '2026-05-11 10:00:00+00', 'COMPLETED', 'VND',
            'Hà Nội', 'Hà Nội', 'Vietnam', 0.00, NOW()
        )
        """,
        (r_promo, pit_cust_new),
    )
    dw_conn.execute(
        """
        INSERT INTO stg.stg_order_promotions (batch_run_id, order_id, line_no, promotion_id, allocation_weight)
        VALUES (%s, 999999, 1, 999999, 1.0000)
        """,
        (r_promo,),
    )
    load_bridge_promotions(dw_conn, r_promo)
    bridge_rows = dw_conn.execute(
        "SELECT promotion_key, weight_factor FROM dw.bridge_order_promotion "
        "WHERE sales_fact_key = %s AND order_date_key = %s",
        (sf_key, od_key),
    ).fetchall()
    assert bridge_rows == [(0, Decimal("1.0000"))]
    promo_errs = dw_conn.execute(
        "SELECT error_code FROM meta.etl_error_log WHERE run_id = %s",
        (r_promo,),
    ).fetchall()
    assert ("PROMOTION_NOT_FOUND",) in promo_errs

