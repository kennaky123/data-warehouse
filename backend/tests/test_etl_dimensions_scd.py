from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import uuid

import pytest

from app.config import get_settings


@pytest.fixture(scope="module", autouse=True)
def _ensure_seeded_dimensions():
    """Ensure OLTP and DW dimension baseline exist even on a clean database."""
    from app.db import close_pools, get_dw_pool, get_oltp_pool
    from scripts.seed_dw_bulk import populate_dw_dimensions

    with get_oltp_pool().connection() as oconn, get_dw_pool().connection() as dconn:
        oltp_cust = oconn.execute("SELECT COUNT(*) FROM public.customers").fetchone()[0]
        dw_cust = dconn.execute("SELECT COUNT(*) FROM dw.dim_customer").fetchone()[0]
    if oltp_cust < 40 or dw_cust < 40:
        populate_dw_dimensions()
    yield
    close_pools()


def test_audit_helpers_enforce_constraints_and_jsonb_serialization(oltp_conn, dw_conn):
    from app.etl.audit import (
        EPOCH_WATERMARK,
        create_etl_run,
        finalize_etl_run,
        get_watermark,
        log_step_end,
        log_step_start,
        record_error,
        set_watermark,
    )
    from app.etl.dim_loaders import load_static_dims

    with pytest.raises(ValueError):
        create_etl_run(dw_conn, "BAD_MODE", "CLI")

    run_id = create_etl_run(dw_conn, "INCREMENTAL", "CLI")
    assert isinstance(run_id, int) and run_id > 0

    with pytest.raises(ValueError):
        log_step_start(dw_conn, run_id, "01_extract_sources", "SOURCE_EXTRACT", "INVALID_TYPE")
    with pytest.raises(ValueError):
        log_step_start(dw_conn, run_id, "01_extract_sources", "BAD_LANE", "DATA")

    step_id = log_step_start(dw_conn, run_id, "01_extract_sources", "SOURCE_EXTRACT", "DATA")
    log_step_end(
        dw_conn,
        step_id,
        status="SUCCESS",
        input_rows=10,
        output_rows=9,
        rejected_rows=1,
        detail_json={"amount": Decimal("12345.67"), "as_of": date(2026, 12, 8), "city": "Hà Nội"},
    )
    step_row = dw_conn.execute(
        "SELECT status, input_rows, output_rows, rejected_rows, detail_json->>'city' "
        "FROM meta.etl_step_logs WHERE step_log_id = %s",
        (step_id,),
    ).fetchone()
    assert step_row == ("SUCCESS", 10, 9, 1, "Hà Nội")

    err_id = record_error(
        dw_conn,
        run_id,
        source_name="stg_customers",
        natural_key="K" * 150,
        error_code="GEO_NOT_FOUND",
        error_message="Không tìm thấy địa danh",
        raw_payload={"price": Decimal("99.50"), "dt": datetime(2026, 12, 8, tzinfo=timezone.utc)},
    )
    assert err_id > 0
    saved_key = dw_conn.execute(
        "SELECT natural_key FROM meta.etl_error_log WHERE error_id = %s", (err_id,)
    ).fetchone()[0]
    assert len(saved_key) == 120

    assert get_watermark(dw_conn, "nonexistent_source_xyz") == EPOCH_WATERMARK
    wm_ts = datetime(2026, 12, 8, 10, 30, 0, tzinfo=timezone.utc)
    set_watermark(dw_conn, "test_wm_source", wm_ts, run_id)
    assert get_watermark(dw_conn, "test_wm_source") == wm_ts

    static_cnt = load_static_dims(oltp_conn, dw_conn, run_id)
    assert static_cnt >= 14  # 4 channels + 4 warehouses + 6 promotions
    assert dw_conn.execute(
        "SELECT promo_code FROM dw.dim_promotion WHERE promotion_key = 0"
    ).fetchone()[0] == "NO_PROMO"
    assert dw_conn.execute(
        "SELECT COUNT(*) FROM meta.etl_step_logs WHERE run_id = %s", (run_id,)
    ).fetchone()[0] == 1

    finalize_etl_run(dw_conn, run_id, "PARTIAL_ERROR", rows_extracted=10, rows_loaded=9, rows_rejected=1)
    run_row = dw_conn.execute(
        "SELECT status, finished_at IS NOT NULL, duration_ms >= 0, rows_rejected "
        "FROM meta.etl_runs WHERE run_id = %s",
        (run_id,),
    ).fetchone()
    assert run_row == ("PARTIAL_ERROR", True, True, 1)


def test_incremental_extract_respects_watermarks_and_parent_changes(oltp_conn, dw_conn, tmp_path):
    from app.etl.audit import create_etl_run, set_watermark
    from app.etl.extractors import extract_all_sources

    # Write minimal external feeds including 1 bad FX row (rate <= 0) and 1 bad stock row
    (tmp_path / "geo_regions.csv").write_text(
        "city_name,province_name,region_name,country_name,region_code,population\n"
        "Hà Nội,Hà Nội,Miền Bắc,Vietnam,NORTH,8500000\n",
        encoding="utf-8",
    )
    (tmp_path / "exchange_rates.csv").write_text(
        "rate_date,currency_code,rate_to_vnd\n"
        "2026-12-08,usd,25200.0000\n"
        "2026-12-08,EUR,-10.0000\n",
        encoding="utf-8",
    )
    (tmp_path / "warehouse_stock_feed.json").write_text(
        json.dumps([
            {
                "snapshot_date": "2026-12-08",
                "warehouse_code": "WH-HN",
                "sku": "SKU-LAP-001",
                "quantity_on_hand": 50,
                "quantity_reserved": 5,
                "units_received": 10,
                "units_sold_day": 4,
            },
            {"snapshot_date": "bad-date", "warehouse_code": "WH-HN", "sku": "SKU-LAP-001"},
        ]),
        encoding="utf-8",
    )

    # Set future-ish watermarks before making targeted OLTP mutations
    anchor = datetime.now(timezone.utc) + timedelta(minutes=5)
    run_id = create_etl_run(dw_conn, "INCREMENTAL", "CLI")
    for src in ("oltp_customers", "oltp_products", "oltp_employees", "oltp_orders"):
        set_watermark(dw_conn, src, anchor, run_id)

    after_wm = anchor + timedelta(seconds=10)
    # Touch 1 customer, 1 category (parent of Laptop products), and 1 order_item (without touching its parent order.updated_at)
    oltp_conn.execute(
        "UPDATE public.customers SET phone = '0999888777', updated_at = %s WHERE id = 1",
        (after_wm,),
    )
    oltp_conn.execute(
        "UPDATE public.categories SET description = 'Updated Laptop Desc', updated_at = %s WHERE id = 1",
        (after_wm,),
    )
    sample_order_id = oltp_conn.execute("SELECT order_id FROM public.order_items ORDER BY order_id LIMIT 1").fetchone()[0]
    expected_items = oltp_conn.execute(
        "SELECT COUNT(*) FROM public.order_items WHERE order_id = %s", (sample_order_id,)
    ).fetchone()[0]
    oltp_conn.execute(
        "UPDATE public.order_items SET updated_at = %s WHERE order_id = %s AND line_no = 1",
        (after_wm, sample_order_id),
    )

    counts = extract_all_sources(oltp_conn, dw_conn, run_id, "INCREMENTAL", tmp_path)
    assert counts["stg_geo_regions"] == 1
    assert counts["stg_exchange_rates"] == 1
    assert counts["stg_warehouse_stock"] == 1
    assert counts["stg_customers"] == 1
    assert counts["stg_products"] >= 1  # All products under category 1 extracted
    assert counts["stg_employees"] == 0
    assert counts["stg_orders"] == 1
    assert counts["stg_order_items"] == expected_items

    fx_code = dw_conn.execute(
        "SELECT currency_code FROM stg.stg_exchange_rates WHERE batch_run_id = %s", (run_id,)
    ).fetchone()[0]
    assert fx_code.strip() == "USD"

    err_codes = {
        r[0]
        for r in dw_conn.execute(
            "SELECT error_code FROM meta.etl_error_log WHERE run_id = %s", (run_id,)
        ).fetchall()
    }
    assert {"INVALID_FX_ROW", "INVALID_STOCK_ROW"}.issubset(err_codes)


def test_scd1_overwrite_and_scd2_versioning_no_overlap(oltp_conn, dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.dim_loaders import load_customers, load_geography
    from app.etl.extractors import extract_all_sources

    ext_dir = get_settings().external_data_dir

    # Baseline unchanged run after Task 4 -> 0 SCD2 versions
    r0 = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r0, "FULL", ext_dir)
    load_geography(dw_conn, r0)
    loaded0, scd2_0, rej0 = load_customers(dw_conn, r0)
    assert scd2_0 == 0 and rej0 == 0 and loaded0 == 0

    # 1. SCD Type 1: update phone & full_name -> version_num stays 1, phone updates in place
    oltp_conn.execute(
        "UPDATE public.customers SET phone = '0911222333', full_name = 'Nguyễn Minh Anh (SCD1)', updated_at = NOW() WHERE id = 1"
    )
    r1 = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r1, "FULL", ext_dir)
    loaded1, scd2_1, rej1 = load_customers(dw_conn, r1)
    assert loaded1 == 1 and scd2_1 == 0 and rej1 == 0
    v1_rows = dw_conn.execute(
        "SELECT version_num, is_current, phone, full_name FROM dw.dim_customer WHERE customer_id = 1 ORDER BY version_num"
    ).fetchall()
    assert len(v1_rows) == 1
    assert v1_rows[0] == (1, True, "0911222333", "Nguyễn Minh Anh (SCD1)")

    # 2. SCD Type 2: change city_name/province_name & loyalty_tier -> v1 closed, v2 opened without gap/overlap
    oltp_conn.execute(
        """
        UPDATE public.customers
        SET city_name = 'Đà Nẵng', province_name = 'Đà Nẵng', loyalty_tier = 'PLATINUM',
            updated_at = '2026-12-08 12:00:00+00'
        WHERE id = 1
        """
    )
    r2 = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r2, "FULL", ext_dir)
    loaded2, scd2_2, rej2 = load_customers(dw_conn, r2)
    assert loaded2 == 1 and scd2_2 == 1 and rej2 == 0

    # 3. Unchanged re-run -> stays at 2 versions, 1 current row
    r3 = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r3, "FULL", ext_dir)
    loaded3, scd2_3, rej3 = load_customers(dw_conn, r3)
    assert loaded3 == 0 and scd2_3 == 0 and rej3 == 0

    versions = [
        {
            "version_num": r[0],
            "is_current": r[1],
            "effective_from": r[2],
            "effective_to": r[3],
            "loyalty_tier": r[4],
        }
        for r in dw_conn.execute(
            """
            SELECT version_num, is_current, effective_from, effective_to, loyalty_tier
            FROM dw.dim_customer
            WHERE customer_id = 1
            ORDER BY version_num
            """
        ).fetchall()
    ]
    assert len(versions) == 2
    assert versions[0]["version_num"] == 1 and versions[0]["is_current"] is False
    assert versions[1]["version_num"] == 2 and versions[1]["is_current"] is True
    assert versions[0]["effective_to"] == versions[1]["effective_from"]
    assert versions[0]["effective_to"] > versions[0]["effective_from"]
    assert versions[1]["loyalty_tier"] == "PLATINUM"


def test_product_scd1_scd2_and_hash_parity_with_bulk_seed(oltp_conn, dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.dim_loaders import (
        compute_customer_row_hash,
        compute_product_row_hash,
        load_product_hierarchy,
    )
    from app.etl.extractors import extract_all_sources
    from scripts.seed_dw_bulk import (
        compute_customer_row_hash as bulk_cust_hash,
        compute_product_row_hash as bulk_prod_hash,
    )

    assert compute_product_row_hash(Decimal("1000"), Decimal("750.5"), 2, 3) == bulk_prod_hash(
        Decimal("1000.00"), Decimal("750.50"), 2, 3
    )
    assert compute_customer_row_hash("B2C", "25-34", "Dev", None, None, "Retail", "GOLD", 1) == bulk_cust_hash(
        "B2C", "25-34", "Dev", None, None, "Retail", "GOLD", 1
    )

    ext_dir = get_settings().external_data_dir

    # Baseline unchanged run -> 0 versions created
    r0 = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r0, "FULL", ext_dir)
    loaded0, scd2_0, rej0 = load_product_hierarchy(dw_conn, r0)
    assert loaded0 == 0 and scd2_0 == 0 and rej0 == 0

    # SCD1 on product 1 (name change)
    oltp_conn.execute(
        "UPDATE public.products SET name = 'MacBook Pro 14 M4 (Refreshed)', updated_at = NOW() WHERE id = 1"
    )
    r1 = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r1, "FULL", ext_dir)
    loaded1, scd2_1, _ = load_product_hierarchy(dw_conn, r1)
    assert loaded1 == 1 and scd2_1 == 0

    # SCD2 on product 1 (price change with timestamp <= v1 effective_from to test monotonicity guard)
    oltp_conn.execute(
        """
        UPDATE public.products
        SET list_price_vnd = 45990000.00, unit_cost_vnd = 35000000.00,
            updated_at = '2022-01-01 00:00:00+00'
        WHERE id = 1
        """
    )
    r2 = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, r2, "FULL", ext_dir)
    loaded2, scd2_2, _ = load_product_hierarchy(dw_conn, r2)
    assert loaded2 == 1 and scd2_2 == 1

    versions = dw_conn.execute(
        """
        SELECT version_num, is_current, effective_from, effective_to, list_price_vnd
        FROM dw.dim_product
        WHERE product_id = 1
        ORDER BY version_num
        """
    ).fetchall()
    assert len(versions) == 2
    assert versions[0][0] == 1 and versions[0][1] is False
    assert versions[1][0] == 2 and versions[1][1] is True
    assert versions[0][3] == versions[1][2]
    assert versions[0][3] > versions[0][2]
    assert versions[1][4] == Decimal("45990000.00")


def test_employee_bridge_weights_sum_to_one(oltp_conn, dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.dim_loaders import load_employees_and_bridge, load_geography
    from app.etl.extractors import extract_all_sources

    ext_dir = get_settings().external_data_dir
    run_id = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, run_id, "FULL", ext_dir)
    load_geography(dw_conn, run_id)
    emp_loaded = load_employees_and_bridge(dw_conn, run_id)
    assert emp_loaded >= 12

    sums = dw_conn.execute(
        "SELECT employee_key, COUNT(*), SUM(weight_factor), COUNT(*) FILTER (WHERE is_primary) "
        "FROM dw.bridge_employee_territory GROUP BY employee_key"
    ).fetchall()
    assert len(sums) >= 12
    assert any(cnt == 3 for _, cnt, _, _ in sums)
    for _, _, total, primary_cnt in sums:
        assert total == Decimal("1.0000")
        assert primary_cnt == 1


def test_employee_territory_update_prunes_and_quarantines_unknown_city(oltp_conn, dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.dim_loaders import load_employees_and_bridge
    from app.etl.extractors import extract_all_sources

    # Employee 1 originally has 3 cities; reduce to 2 valid + 1 unknown city
    oltp_conn.execute(
        """
        UPDATE public.employees
        SET assigned_cities = ARRAY['Hà Nội', 'Hồ Chí Minh', 'Atlantis City'], updated_at = NOW()
        WHERE id = 1
        """
    )
    run_id = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, run_id, "FULL", get_settings().external_data_dir)
    load_employees_and_bridge(dw_conn, run_id)

    emp1_rows = dw_conn.execute(
        """
        SELECT g.city_name, b.is_primary, b.weight_factor
        FROM dw.bridge_employee_territory b
        JOIN dw.dim_employee e ON e.employee_key = b.employee_key
        JOIN dw.dim_geography g ON g.city_key = b.city_key
        WHERE e.employee_id = 1
        ORDER BY b.is_primary DESC, g.city_name
        """
    ).fetchall()
    assert len(emp1_rows) == 2
    assert {r[0] for r in emp1_rows} == {"Hà Nội", "Hồ Chí Minh"}
    assert sum(r[2] for r in emp1_rows) == Decimal("1.0000")

    err = dw_conn.execute(
        "SELECT error_code FROM meta.etl_error_log WHERE run_id = %s AND source_name = 'stg_employees'",
        (run_id,),
    ).fetchone()
    assert err is not None and err[0] == "TERRITORY_GEO_NOT_FOUND"


def test_customer_unknown_city_quarantined(oltp_conn, dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.dim_loaders import load_customers, load_geography
    from app.etl.extractors import extract_all_sources

    suffix = uuid.uuid4().hex[:8].upper()
    bad_code = f"BAD-{suffix}"
    oltp_conn.execute(
        """
        INSERT INTO public.customers (
            customer_code, full_name, email, phone, customer_type,
            age_group, profession, customer_segment, loyalty_tier,
            city_name, province_name, country_name
        ) VALUES (
            %s, 'Atlantis Tester', %s, '0900000000', 'B2C',
            '25-34', 'Engineer', 'Tech Enthusiast', 'SILVER',
            'Atlantis City', 'Atlantis', 'Ocean'
        )
        """,
        (bad_code, f"bad.{suffix.lower()}@techretail.local"),
    )

    run_id = create_etl_run(dw_conn, "FULL", "CLI")
    extract_all_sources(oltp_conn, dw_conn, run_id, "FULL", get_settings().external_data_dir)
    load_geography(dw_conn, run_id)
    _, _, rejected = load_customers(dw_conn, run_id)

    assert rejected == 1
    err = dw_conn.execute(
        "SELECT error_code, natural_key FROM meta.etl_error_log WHERE run_id = %s", (run_id,)
    ).fetchone()
    assert err == ("GEO_NOT_FOUND", bad_code)

    step_status = dw_conn.execute(
        "SELECT status, rejected_rows FROM meta.etl_step_logs WHERE run_id = %s AND step_name = '04_load_customers'",
        (run_id,),
    ).fetchone()
    assert step_status == ("WARNING", 1)


def test_bad_geo_and_mixed_customer_quarantined_while_valid_rows_load(dw_conn):
    from app.etl.audit import create_etl_run
    from app.etl.dim_loaders import load_customers, load_geography

    run_id = create_etl_run(dw_conn, "FULL", "CLI")
    # Stage 1 valid new city + 1 negative population city + 1 blank city_name
    with dw_conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO stg.stg_geo_regions (
                batch_run_id, city_name, province_name, region_name, country_name, region_code, population
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (run_id, "  Phú Quốc  ", " Kiên Giang ", "Miền Nam", "Vietnam", "SOUTH", 180000),
                (run_id, "BadPopCity", "BadProv", "Miền Nam", "Vietnam", "SOUTH", -50),
                (run_id, "   ", "NoCityProv", "Miền Bắc", "Vietnam", "NORTH", 1000),
            ],
        )
    geo_loaded, geo_rejected = load_geography(dw_conn, run_id)
    assert geo_loaded == 1 and geo_rejected == 2
    assert dw_conn.execute(
        "SELECT population FROM dw.dim_geography WHERE city_name = 'Phú Quốc'"
    ).fetchone()[0] == 180000

    # Stage 1 valid B2C customer in Phú Quốc + 1 invalid mixed B2C/B2B row directly in stg_customers
    now_ts = datetime.now(timezone.utc)
    with dw_conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO stg.stg_customers (
                batch_run_id, customer_id, customer_code, full_name, email, phone,
                customer_type, age_group, profession, industry, company_size,
                customer_segment, loyalty_tier, city_name, province_name, country_name, source_updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                (
                    run_id, 99001, "CUST-PQ-01", "Lê Phú Quốc", "pq@test.local", "0901",
                    "B2C", "25-34", "Designer", None, None,
                    "Retail", "SILVER", "Phú Quốc", "Kiên Giang", "Vietnam", now_ts,
                ),
                (
                    run_id, 99002, "CUST-MIX-02", "Mixed Type", "mix@test.local", "0902",
                    "B2C", "25-34", "Designer", "Tech", "SMB",
                    "Retail", "SILVER", "Phú Quốc", "Kiên Giang", "Vietnam", now_ts,
                ),
            ],
        )
    cust_loaded, _, cust_rejected = load_customers(dw_conn, run_id)
    assert cust_loaded == 1 and cust_rejected == 1
    assert dw_conn.execute(
        "SELECT COUNT(*) FROM dw.dim_customer WHERE customer_id = 99001 AND is_current = TRUE"
    ).fetchone()[0] == 1
    err_codes = {
        r[0]
        for r in dw_conn.execute(
            "SELECT error_code FROM meta.etl_error_log WHERE run_id = %s", (run_id,)
        ).fetchall()
    }
    assert {"INVALID_GEO_ROW", "INVALID_CUSTOMER_TYPE"}.issubset(err_codes)
