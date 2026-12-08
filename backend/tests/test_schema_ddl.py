from pathlib import Path
import os
import subprocess
import psycopg
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = REPO_ROOT / "sql"


def test_gitattributes_enforces_lf_for_sql_files():
    gitattributes = REPO_ROOT / ".gitattributes"
    assert gitattributes.exists(), ".gitattributes must exist at repo root to protect LF line endings on Windows"
    for name in ("sql/00_init.sql", "sql/oltp_init.sql", "sql/dw_init.sql"):
        out = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "check-attr", "text", "eol", "--", name],
            text=True,
        )
        assert "text: set" in out, f"{name} must have git text attribute set: {out}"
        assert "eol: lf" in out, f"{name} must have git eol=lf attribute set: {out}"


def test_sql_files_lf_no_bom_and_all_schema_objects_exist(oltp_conn, dw_conn):
    for name in ("00_init.sql", "oltp_init.sql", "dw_init.sql"):
        raw = (SQL_DIR / name).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"{name} must not have UTF-8 BOM"
        assert b"\r\n" not in raw, f"{name} must use LF line endings only"

    oltp_tables = {
        r[0] for r in oltp_conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        ).fetchall()
    }
    assert oltp_tables == {
        "categories", "subcategories", "suppliers", "products", "customers",
        "employees", "warehouses", "promotions", "orders", "order_items",
        "order_promotions", "inventory_balances",
    }

    oltp_indexes = {
        r[0] for r in oltp_conn.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
        ).fetchall()
    }
    assert {
        "idx_oltp_orders_updated_at",
        "idx_oltp_order_items_updated_at",
        "idx_oltp_customers_updated_at",
        "idx_oltp_products_updated_at",
    }.issubset(oltp_indexes)

    stg_tables = {
        r[0] for r in dw_conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'stg'"
        ).fetchall()
    }
    assert stg_tables == {
        "stg_geo_regions", "stg_exchange_rates", "stg_customers", "stg_products",
        "stg_employees", "stg_orders", "stg_order_items", "stg_order_promotions",
        "stg_warehouse_stock",
    }

    dw_tables = {
        r[0] for r in dw_conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'dw'"
        ).fetchall()
    }
    assert dw_tables == {
        "dim_time", "dim_geography", "dim_category", "dim_subcategory",
        "dim_supplier", "dim_product", "dim_customer", "dim_employee",
        "dim_channel", "dim_promotion", "dim_warehouse",
        "bridge_employee_territory", "fact_sales",
        "fact_sales_2023", "fact_sales_2024", "fact_sales_2025",
        "fact_sales_2026", "fact_sales_default",
        "bridge_order_promotion", "fact_inventory_snapshot",
    }

    meta_tables = {
        r[0] for r in dw_conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'meta'"
        ).fetchall()
    }
    assert meta_tables == {
        "etl_runs", "etl_step_logs", "etl_watermarks", "etl_error_log", "benchmark_runs",
    }

    mvs = {
        r[0] for r in dw_conn.execute(
            "SELECT matviewname FROM pg_matviews WHERE schemaname = 'mart'"
        ).fetchall()
    }
    assert mvs == {
        "mv_sales_monthly_category_region",
        "mv_sales_customer_segment_quarter",
        "mv_inventory_monthly_summary",
    }

    mart_indexes = {
        r[0] for r in dw_conn.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'mart'"
        ).fetchall()
    }
    assert mart_indexes == {
        "uq_mv_sales_monthly_cat_reg",
        "uq_mv_sales_cust_seg_qtr",
        "uq_mv_inv_monthly_summary",
    }

    dw_indexes = {
        r[0] for r in dw_conn.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'dw'"
        ).fetchall()
    }
    assert {
        "uq_dim_product_current", "uq_dim_customer_current",
        "idx_fact_sales_date_prod_cust", "idx_fact_sales_date_brin",
        "idx_fact_sales_channel", "idx_fact_sales_shipping_city",
        "idx_fact_sales_customer", "idx_fact_sales_product",
        "idx_fact_sales_employee", "idx_bridge_order_promo_key",
        "idx_fact_inv_prod_wh", "idx_dim_product_subcat",
        "idx_dim_product_supplier", "idx_dim_customer_city",
        "idx_dim_customer_type", "idx_dim_time_cal_ym",
        "idx_dim_time_fis_yq",
    }.issubset(dw_indexes)


def test_default_postgres_db_remains_clean(postgres_conn):
    public_tables = postgres_conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
    ).fetchall()
    assert public_tables == []

    dw_schemas = postgres_conn.execute(
        "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('stg', 'dw', 'mart', 'meta')"
    ).fetchall()
    assert dw_schemas == []


def test_unknown_members_exist_and_sequences_start_at_one(dw_conn):
    row_time = dw_conn.execute(
        "SELECT time_key, full_date FROM dw.dim_time WHERE time_key = 0"
    ).fetchone()
    assert row_time == (0, None)

    row_geo = dw_conn.execute(
        "SELECT city_key, city_name FROM dw.dim_geography WHERE city_key = 0"
    ).fetchone()
    assert row_geo == (0, "Unknown")

    row_promo = dw_conn.execute(
        "SELECT promotion_key, promotion_id, promo_code FROM dw.dim_promotion WHERE promotion_key = 0"
    ).fetchone()
    assert row_promo == (0, 0, "NO_PROMO")

    new_city_key = dw_conn.execute(
        """
        INSERT INTO dw.dim_geography (city_name, province_name, region_name, region_code, country_name, population)
        VALUES ('__test_city__', '__test_prov__', 'Miền Bắc', 'NORTH', 'Vietnam', 100)
        RETURNING city_key
        """
    ).fetchone()[0]
    assert new_city_key >= 1

    new_promo_key = dw_conn.execute(
        """
        INSERT INTO dw.dim_promotion (promotion_id, promo_code, promo_name, promo_type, discount_pct)
        VALUES (999999, '__TEST__', 'Test Promo', 'VOUCHER', 0.1000)
        RETURNING promotion_key
        """
    ).fetchone()[0]
    assert new_promo_key >= 1


def test_customer_b2c_b2b_constraints_reject_invalid_combinations(oltp_conn, dw_conn):
    oltp_cases = [
        ("BAD-1", "bad1@test.local", "B2C", "25-34", "Engineer", "Tech", "SMB"),
        ("BAD-2", "bad2@test.local", "B2B", "25-34", "Engineer", "Tech", "SMB"),
        ("BAD-3", "bad3@test.local", "B2C", None, "Engineer", None, None),
    ]
    for code, email, ctype, age, prof, ind, csize in oltp_cases:
        with pytest.raises(psycopg.errors.CheckViolation):
            with oltp_conn.transaction():
                oltp_conn.execute(
                    """
                    INSERT INTO public.customers (
                        customer_code, full_name, email, phone, customer_type,
                        age_group, profession, industry, company_size,
                        customer_segment, loyalty_tier, city_name, province_name
                    ) VALUES (%s, 'Test', %s, '0900', %s, %s, %s, %s, %s, 'Retail', 'SILVER', 'Hà Nội', 'Hà Nội')
                    """,
                    (code, email, ctype, age, prof, ind, csize),
                )

    dw_cases = [
        (9991, "BAD-1", "B2C", "25-34", "Engineer", "Tech", "SMB"),
        (9992, "BAD-2", "B2B", "25-34", None, "Tech", "SMB"),
        (9993, "BAD-3", "B2B", None, None, None, "SMB"),
    ]
    for cid, code, ctype, age, prof, ind, csize in dw_cases:
        with pytest.raises(psycopg.errors.CheckViolation):
            with dw_conn.transaction():
                dw_conn.execute(
                    """
                    INSERT INTO dw.dim_customer (
                        customer_id, customer_code, full_name, email, phone,
                        customer_type, age_group, profession, industry, company_size,
                        customer_segment, loyalty_tier, city_key, effective_from, row_hash
                    ) VALUES (
                        %s, %s, 'Test', 'bad@test.local', '0900',
                        %s, %s, %s, %s, %s,
                        'Retail', 'SILVER', 0, NOW(), repeat('a', 64)
                    )
                    """,
                    (cid, code, ctype, age, prof, ind, csize),
                )


def test_scd2_partial_unique_and_meta_task_type_constraints(dw_conn):
    dw_conn.execute(
        """
        INSERT INTO dw.dim_customer (
            customer_id, customer_code, full_name, email, phone,
            customer_type, age_group, profession, industry, company_size,
            customer_segment, loyalty_tier, city_key,
            effective_from, effective_to, is_current, version_num, row_hash
        ) VALUES
        (8888, 'CUST-8888', 'Historic', 'h@test.local', '0901', 'B2C', '25-34', 'Dev', NULL, NULL,
         'Mass', 'STANDARD', 0, '2024-01-01+00', '2025-01-01+00', FALSE, 1, repeat('a', 64)),
        (8888, 'CUST-8888', 'Current', 'h@test.local', '0901', 'B2C', '25-34', 'Dev', NULL, NULL,
         'Mass', 'GOLD', 0, '2025-01-01+00', '9999-12-31 23:59:59+00', TRUE, 2, repeat('b', 64))
        """
    )

    with pytest.raises(psycopg.errors.UniqueViolation):
        with dw_conn.transaction():
            dw_conn.execute(
                """
                INSERT INTO dw.dim_customer (
                    customer_id, customer_code, full_name, email, phone,
                    customer_type, age_group, profession, industry, company_size,
                    customer_segment, loyalty_tier, city_key,
                    effective_from, is_current, version_num, row_hash
                ) VALUES (
                    8888, 'CUST-8888', 'Dup', 'h@test.local', '0901',
                    'B2C', '25-34', 'Dev', NULL, NULL,
                    'Mass', 'PLATINUM', 0, NOW(), TRUE, 3, repeat('c', 64)
                )
                """
            )

    run_id = dw_conn.execute(
        "INSERT INTO meta.etl_runs (run_mode, trigger_source, status) VALUES ('FULL', 'CLI', 'RUNNING') RETURNING run_id"
    ).fetchone()[0]

    dw_conn.execute(
        """
        INSERT INTO meta.etl_step_logs (run_id, step_name, bpmn_lane, task_type, status)
        VALUES (%s, '00_init', 'SOURCE_EXTRACT', 'CONTROL', 'SUCCESS')
        """,
        (run_id,),
    )

    with pytest.raises(psycopg.errors.CheckViolation):
        with dw_conn.transaction():
            dw_conn.execute(
                """
                INSERT INTO meta.etl_step_logs (run_id, step_name, bpmn_lane, task_type, status)
                VALUES (%s, 'bad_step', 'SOURCE_EXTRACT', 'INVALID', 'SUCCESS')
                """,
                (run_id,),
            )


def test_fact_sales_partition_bounds_and_mv_concurrent_refresh_ready(dw_conn):
    bounds = dict(
        dw_conn.execute(
            """
            SELECT c.relname, pg_get_expr(c.relpartbound, c.oid)
            FROM pg_inherits i
            JOIN pg_class c ON c.oid = i.inhrelid
            JOIN pg_class p ON p.oid = i.inhparent
            JOIN pg_namespace n ON n.oid = p.relnamespace
            WHERE n.nspname = 'dw' AND p.relname = 'fact_sales'
            """
        ).fetchall()
    )
    assert bounds == {
        "fact_sales_2023": "FOR VALUES FROM (20230101) TO (20240101)",
        "fact_sales_2024": "FOR VALUES FROM (20240101) TO (20250101)",
        "fact_sales_2025": "FOR VALUES FROM (20250101) TO (20260101)",
        "fact_sales_2026": "FOR VALUES FROM (20260101) TO (20270101)",
        "fact_sales_default": "DEFAULT",
    }

    mv_rows = dw_conn.execute(
        "SELECT matviewname, ispopulated FROM pg_matviews WHERE schemaname = 'mart'"
    ).fetchall()
    assert len(mv_rows) == 3
    assert all(populated is True for _, populated in mv_rows)

    dw_dsn = os.getenv(
        "DW_DSN", "postgresql://techretail:techretail_pass@localhost:5432/techretail_dw"
    )
    with psycopg.connect(dw_dsn, autocommit=True) as auto_conn:
        for mv_name, _ in mv_rows:
            auto_conn.execute(f"REFRESH MATERIALIZED VIEW CONCURRENTLY mart.{mv_name}")


def test_health_endpoint_reports_both_databases(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["oltp_ok"] is True
    assert body["dw_ok"] is True
    assert isinstance(body["fact_sales_count"], int)
    assert body["fact_sales_count"] >= 0


