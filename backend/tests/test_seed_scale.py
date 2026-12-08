import csv
from datetime import date, datetime, timezone
from decimal import Decimal
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module", autouse=True)
def _close_pools_after_module():
    """Ensure psycopg3 pool threads close cleanly after this test module."""
    yield
    from app.db import close_pools

    close_pools()


def test_scripts_package_resolves_to_backend_scripts():
    import scripts

    assert scripts.__file__ is not None
    assert Path(scripts.__file__).resolve().parent == REPO_ROOT / "backend" / "scripts"


def test_external_files_and_oltp_seed_populated(tmp_path, oltp_conn):
    from scripts.generate_external_data import generate_all_external_files
    from scripts.seed_oltp import seed_oltp_database

    counts = generate_all_external_files(tmp_path)
    assert counts["geo_regions"] >= 20
    assert counts["exchange_rates"] >= 4000
    assert counts["warehouse_stock"] >= 120
    assert (tmp_path / "geo_regions.csv").exists()
    assert (tmp_path / "exchange_rates.csv").exists()
    assert (tmp_path / "warehouse_stock_feed.json").exists()

    oltp_counts = seed_oltp_database()
    assert oltp_counts["products"] >= 30
    assert oltp_counts["customers"] >= 40
    assert oltp_counts["employees"] >= 12

    b2c, b2b = oltp_conn.execute(
        "SELECT COUNT(*) FILTER (WHERE customer_type='B2C'), "
        "COUNT(*) FILTER (WHERE customer_type='B2B') FROM public.customers"
    ).fetchone()
    assert b2c >= 15 and b2b >= 15


def test_external_files_schema_determinism_and_ranges(tmp_path):
    from scripts.generate_external_data import generate_all_external_files

    run1 = tmp_path / "run1"
    run2 = tmp_path / "run2"
    counts1 = generate_all_external_files(run1)
    counts2 = generate_all_external_files(run2)
    assert counts1 == counts2

    filenames = (
        "geo_regions.csv",
        "exchange_rates.csv",
        "warehouse_stock_feed.json",
    )
    for name in filenames:
        raw1 = (run1 / name).read_bytes()
        raw2 = (run2 / name).read_bytes()
        assert raw1 == raw2
        assert not raw1.startswith(b"\xef\xbb\xbf")
        assert b"\r\n" not in raw1

    with (run1 / "geo_regions.csv").open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        geo_header = next(reader)
        geo_rows = list(reader)

    assert geo_header == [
        "city_name",
        "province_name",
        "region_name",
        "country_name",
        "region_code",
        "population",
    ]
    assert len(geo_rows) >= 20
    assert {row[2] for row in geo_rows} == {"Miền Bắc", "Miền Trung", "Miền Nam"}
    assert all(row[3] == "Vietnam" for row in geo_rows)
    assert all(int(row[5]) > 0 for row in geo_rows)
    geo_triples = [(row[0], row[1], row[3]) for row in geo_rows]
    assert len(set(geo_triples)) == len(geo_rows)
    cities = {row[0] for row in geo_rows}
    assert {"Hà Nội", "Đà Nẵng", "Hồ Chí Minh", "Cần Thơ"}.issubset(cities)
    assert "Atlantis City" not in cities

    with (run1 / "exchange_rates.csv").open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        fx_header = next(reader)
        fx_rows = list(reader)

    assert fx_header == ["rate_date", "currency_code", "rate_to_vnd"]
    assert len(fx_rows) == 4314
    for _, currency, rate_str in fx_rows:
        rate = Decimal(rate_str)
        if currency == "VND":
            assert rate == Decimal("1.0000")
        elif currency == "USD":
            assert Decimal("24500") <= rate <= Decimal("25400")
        elif currency == "EUR":
            assert Decimal("26500") <= rate <= Decimal("27800")
        else:
            pytest.fail(f"Unexpected currency code: {currency}")

    stock_records = json.loads((run1 / "warehouse_stock_feed.json").read_text(encoding="utf-8"))
    assert isinstance(stock_records, list)
    assert len(stock_records) == 360
    expected_keys = {
        "snapshot_date",
        "warehouse_code",
        "sku",
        "quantity_on_hand",
        "quantity_reserved",
        "units_received",
        "units_sold_day",
    }
    for rec in stock_records:
        assert set(rec.keys()) == expected_keys
        assert 0 <= rec["quantity_reserved"] <= rec["quantity_on_hand"]
        assert rec["units_received"] >= 0
        assert rec["units_sold_day"] >= 0

    one_day = generate_all_external_files(
        tmp_path / "one_day",
        date(2026, 12, 8),
        date(2026, 12, 8),
    )
    assert one_day["warehouse_stock"] == 120
    assert one_day["exchange_rates"] == 3


def test_oltp_seed_is_idempotent_and_preserves_demo_ids(oltp_conn):
    from scripts.seed_oltp import seed_oltp_database

    c1 = seed_oltp_database()
    c2 = seed_oltp_database()
    assert c1 == c2

    assert c2["categories"] == 4
    assert c2["subcategories"] == 12
    assert c2["suppliers"] == 8
    assert c2["products"] >= 30
    assert c2["customers"] >= 40
    assert c2["employees"] >= 12
    assert c2["warehouses"] == 4
    assert c2["promotions"] == 6
    assert c2["inventory_balances"] >= 120
    assert c2["orders"] >= 30
    assert c2["order_items"] >= 45

    cust_row = oltp_conn.execute(
        "SELECT city_name, province_name, loyalty_tier "
        "FROM public.customers WHERE id = 1"
    ).fetchone()
    assert cust_row == ("Hà Nội", "Hà Nội", "SILVER")

    prod_row = oltp_conn.execute(
        "SELECT list_price_vnd, unit_cost_vnd FROM public.products WHERE id = 1"
    ).fetchone()
    assert prod_row is not None
    list_price, unit_cost = prod_row
    assert list_price > unit_cost > 0


def test_oltp_seed_syncs_serial_sequences_for_subsequent_inserts(oltp_conn):
    from scripts.seed_oltp import seed_oltp_database

    seed_oltp_database()

    max_cust_id = oltp_conn.execute("SELECT MAX(id) FROM public.customers").fetchone()[0]
    max_prod_id = oltp_conn.execute("SELECT MAX(id) FROM public.products").fetchone()[0]
    max_order_id = oltp_conn.execute("SELECT MAX(id) FROM public.orders").fetchone()[0]

    new_cust_id = oltp_conn.execute(
        """
        INSERT INTO public.customers (
            customer_code, full_name, email, phone, customer_type,
            age_group, profession, customer_segment, loyalty_tier,
            city_name, province_name, country_name
        ) VALUES (
            'CUST-SEQ-TEST', 'Sequence Test User', 'seq.test@techretail.demo', '0999888777', 'B2C',
            '25-34', 'Engineer', 'Mass Retail', 'STANDARD',
            'Hà Nội', 'Hà Nội', 'Vietnam'
        )
        RETURNING id
        """
    ).fetchone()[0]
    assert new_cust_id > max_cust_id

    new_prod_id = oltp_conn.execute(
        """
        INSERT INTO public.products (
            sku, name, brand, subcategory_id, supplier_id,
            list_price_vnd, unit_cost_vnd
        ) VALUES (
            'SKU-SEQ-TEST', 'Sequence Test Product', 'TechBrand', 1, 1,
            1000000.00, 800000.00
        )
        RETURNING id
        """
    ).fetchone()[0]
    assert new_prod_id > max_prod_id

    new_order_id = oltp_conn.execute(
        """
        INSERT INTO public.orders (
            order_no, customer_id, employee_id, channel_code,
            status, currency_code, shipping_city, shipping_province, shipping_country
        ) VALUES (
            'ORD-SEQ-TEST', 1, 1, 'WEB',
            'PENDING', 'VND', 'Hà Nội', 'Hà Nội', 'Vietnam'
        )
        RETURNING id
        """
    ).fetchone()[0]
    assert new_order_id > max_order_id


def test_oltp_seed_covers_hierarchies_currencies_promos_and_inventory(oltp_conn):
    from scripts.seed_oltp import seed_oltp_database

    seed_oltp_database()

    category_names = {
        row[0] for row in oltp_conn.execute("SELECT name FROM public.categories").fetchall()
    }
    assert {"Laptop", "Smartphone"}.issubset(category_names)

    supplier_rows = oltp_conn.execute(
        "SELECT origin_country, origin_region FROM public.suppliers"
    ).fetchall()
    assert {r[0] for r in supplier_rows} == {"Vietnam", "Japan", "USA", "Korea", "Germany"}
    assert len({r[1] for r in supplier_rows}) >= 4

    emp_tree_rows = oltp_conn.execute(
        """
        WITH RECURSIVE emp_tree AS (
            SELECT id, manager_id, 0 AS depth
            FROM public.employees
            WHERE manager_id IS NULL
            UNION ALL
            SELECT e.id, e.manager_id, t.depth + 1
            FROM public.employees e
            JOIN emp_tree t ON e.manager_id = t.id
        )
        SELECT t.id, t.depth,
               NOT EXISTS (SELECT 1 FROM public.employees c WHERE c.manager_id = t.id) AS is_leaf,
               cardinality(e.assigned_cities) AS city_count
        FROM emp_tree t
        JOIN public.employees e ON e.id = t.id
        """
    ).fetchall()
    assert max(r[1] for r in emp_tree_rows) == 3
    leaf_depths = {r[1] for r in emp_tree_rows if r[2]}
    assert len(leaf_depths) >= 3
    assert {1, 2, 3}.issubset(leaf_depths)
    assert any(r[3] == 3 for r in emp_tree_rows)

    promo_types = {
        row[0] for row in oltp_conn.execute("SELECT promo_type FROM public.promotions").fetchall()
    }
    assert promo_types == {"SEASONAL", "VOUCHER", "B2B_CONTRACT", "FLASH_SALE"}

    starter_orders = oltp_conn.execute(
        """
        SELECT TRIM(currency_code), channel_code, ship_date, status
        FROM public.orders
        WHERE order_no LIKE 'ORD-%'
        """
    ).fetchall()
    assert {r[0] for r in starter_orders} == {"VND", "USD", "EUR"}
    assert {r[1] for r in starter_orders} == {"WEB", "MOBILE", "B2B_PORTAL", "POS"}
    assert any(r[2] is None for r in starter_orders)
    assert any(r[3] == "CANCELLED" for r in starter_orders)

    promo_agg = oltp_conn.execute(
        """
        SELECT oi.order_id, oi.line_no,
               COUNT(op.promotion_id) AS promo_cnt,
               COALESCE(SUM(op.allocation_weight), 0) AS weight_sum
        FROM public.order_items oi
        JOIN public.orders o ON o.id = oi.order_id
        LEFT JOIN public.order_promotions op
          ON op.order_id = oi.order_id AND op.line_no = oi.line_no
        WHERE o.order_no LIKE 'ORD-%'
        GROUP BY oi.order_id, oi.line_no
        """
    ).fetchall()
    promo_counts = {r[2] for r in promo_agg}
    assert 0 in promo_counts
    assert 2 in promo_counts
    assert 3 in promo_counts
    three_promo_rows = [r for r in promo_agg if r[2] == 3]
    assert all(r[3] == Decimal("1.0000") for r in three_promo_rows)

    inv_rows = oltp_conn.execute(
        "SELECT quantity_on_hand FROM public.inventory_balances"
    ).fetchall()
    assert len(inv_rows) == 120
    assert all(r[0] >= 20 for r in inv_rows)


def test_oltp_and_external_referential_integrity(tmp_path, oltp_conn):
    from scripts.generate_external_data import generate_all_external_files
    from scripts.seed_oltp import seed_oltp_database

    generate_all_external_files(tmp_path)
    seed_oltp_database()

    with (tmp_path / "geo_regions.csv").open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        geo_rows = list(reader)
    geo_triples = {(r["city_name"], r["province_name"], r["country_name"]) for r in geo_rows}
    geo_cities = {r["city_name"] for r in geo_rows}

    with (tmp_path / "exchange_rates.csv").open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fx_keys = {(r["rate_date"], r["currency_code"]) for r in reader}

    stock_rows = json.loads((tmp_path / "warehouse_stock_feed.json").read_text(encoding="utf-8"))

    cust_geos = set(
        oltp_conn.execute(
            "SELECT city_name, province_name, country_name FROM public.customers"
        ).fetchall()
    )
    assert cust_geos.issubset(geo_triples)

    wh_geos = set(
        oltp_conn.execute(
            "SELECT city_name, province_name, country_name FROM public.warehouses"
        ).fetchall()
    )
    assert wh_geos.issubset(geo_triples)

    order_geos = set(
        oltp_conn.execute(
            "SELECT shipping_city, shipping_province, shipping_country FROM public.orders"
        ).fetchall()
    )
    assert order_geos.issubset(geo_triples)

    emp_cities = {
        r[0]
        for r in oltp_conn.execute(
            "SELECT unnest(assigned_cities) FROM public.employees"
        ).fetchall()
    }
    assert emp_cities.issubset(geo_cities)

    wh_codes = {
        r[0] for r in oltp_conn.execute("SELECT warehouse_code FROM public.warehouses").fetchall()
    }
    product_skus = {
        r[0] for r in oltp_conn.execute("SELECT sku FROM public.products").fetchall()
    }
    assert {r["warehouse_code"] for r in stock_rows}.issubset(wh_codes)
    assert {r["sku"] for r in stock_rows}.issubset(product_skus)

    order_fx_keys = {
        (r[0], r[1])
        for r in oltp_conn.execute(
            """
            SELECT TO_CHAR(order_date AT TIME ZONE 'UTC', 'YYYY-MM-DD'),
                   TRIM(currency_code)
            FROM public.orders
            WHERE order_no LIKE 'ORD-%'
            """
        ).fetchall()
    }
    assert order_fx_keys.issubset(fx_keys)


@pytest.fixture(scope="module")
def dw_bulk_seeded() -> dict[str, int]:
    """Ensure Task 4 DW dimensions, bulk facts, and MVs are seeded before DW tests."""
    from scripts.seed_dw_bulk import seed_dw_bulk

    return seed_dw_bulk()


def test_dw_bulk_seed_meets_nfr01_scale_and_partitions(dw_bulk_seeded, dw_conn):
    sales_count = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
    inv_count = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_inventory_snapshot").fetchone()[0]
    assert sales_count >= 150000
    assert inv_count >= 30000
    for part in ("dw.fact_sales_2023", "dw.fact_sales_2024", "dw.fact_sales_2025", "dw.fact_sales_2026"):
        cnt = dw_conn.execute(f"SELECT COUNT(*) FROM {part}").fetchone()[0]
        assert cnt >= 25000
    default_cnt = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales_default").fetchone()[0]
    assert default_cnt == 0

    fiscal_apr = dw_conn.execute(
        "SELECT fiscal_month, fiscal_quarter, fiscal_year FROM dw.dim_time WHERE time_key = 20250401"
    ).fetchone()
    assert fiscal_apr == (1, 1, 2025)
    fiscal_mar = dw_conn.execute(
        "SELECT fiscal_month, fiscal_quarter, fiscal_year FROM dw.dim_time WHERE time_key = 20250331"
    ).fetchone()
    assert fiscal_mar == (12, 4, 2024)


def test_dw_dimensions_scd2_baseline_and_unknown_members(dw_bulk_seeded, dw_conn):
    from scripts.seed_dw_bulk import compute_customer_row_hash, compute_product_row_hash

    unk_time = dw_conn.execute(
        "SELECT time_key, full_date FROM dw.dim_time WHERE time_key = 0"
    ).fetchone()
    assert unk_time == (0, None)
    dated_time_cnt = dw_conn.execute(
        "SELECT COUNT(*) FROM dw.dim_time WHERE time_key > 0"
    ).fetchone()[0]
    assert dated_time_cnt >= 1461

    unk_geo = dw_conn.execute(
        "SELECT city_key, city_name FROM dw.dim_geography WHERE city_key = 0"
    ).fetchone()
    assert unk_geo == (0, "Unknown")
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.dim_geography WHERE city_key > 0").fetchone()[0] >= 21

    unk_promo = dw_conn.execute(
        "SELECT promotion_key, promotion_id, promo_code FROM dw.dim_promotion WHERE promotion_key = 0"
    ).fetchone()
    assert unk_promo == (0, 0, "NO_PROMO")
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.dim_promotion WHERE promotion_key > 0").fetchone()[0] >= 6

    channels = {
        r[0] for r in dw_conn.execute("SELECT channel_code FROM dw.dim_channel").fetchall()
    }
    assert channels == {"WEB", "MOBILE", "B2B_PORTAL", "POS"}
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.dim_category").fetchone()[0] == 4
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.dim_subcategory").fetchone()[0] == 12
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.dim_supplier").fetchone()[0] == 8
    assert dw_conn.execute("SELECT COUNT(*) FROM dw.dim_warehouse").fetchone()[0] == 4

    emp_cnt, mgr_cnt = dw_conn.execute(
        "SELECT COUNT(*), COUNT(manager_key) FROM dw.dim_employee"
    ).fetchone()
    assert emp_cnt == 12
    assert mgr_cnt == 11

    prod_rows = dw_conn.execute(
        """
        SELECT list_price_vnd, unit_cost_vnd, subcategory_key, supplier_key,
               effective_from, is_current, version_num, row_hash
        FROM dw.dim_product
        """
    ).fetchall()
    assert len(prod_rows) == 30
    expected_eff = datetime(2023, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    for price, cost, subcat_k, supp_k, eff_from, is_curr, ver, rhash in prod_rows:
        assert eff_from == expected_eff
        assert is_curr is True
        assert ver == 1
        assert len(rhash) == 64
        assert rhash == compute_product_row_hash(price, cost, subcat_k, supp_k)

    cust_rows = dw_conn.execute(
        """
        SELECT customer_type, age_group, profession, industry, company_size,
               customer_segment, loyalty_tier, city_key,
               effective_from, is_current, version_num, row_hash
        FROM dw.dim_customer
        """
    ).fetchall()
    assert len(cust_rows) == 40
    for ctype, age, prof, ind, csize, seg, tier, city_k, eff_from, is_curr, ver, rhash in cust_rows:
        assert eff_from == expected_eff
        assert is_curr is True
        assert ver == 1
        assert len(rhash) == 64
        assert rhash == compute_customer_row_hash(ctype, age, prof, ind, csize, seg, tier, city_k)


def test_dw_bulk_seed_bridge_weights_and_financial_invariants(dw_bulk_seeded, dw_conn):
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

    zero_promo_cnt = dw_conn.execute(
        "SELECT COUNT(*) FROM dw.bridge_order_promotion WHERE promotion_key = 0"
    ).fetchone()[0]
    assert zero_promo_cnt > 0

    promo_cardinalities = {
        r[0]
        for r in dw_conn.execute(
            """
            SELECT cnt FROM (
                SELECT sales_fact_key, order_date_key, COUNT(*) AS cnt
                FROM dw.bridge_order_promotion
                WHERE promotion_key > 0
                GROUP BY sales_fact_key, order_date_key
            ) sub
            """
        ).fetchall()
    }
    assert {1, 2, 3}.issubset(promo_cardinalities)

    emp_sums = dw_conn.execute(
        "SELECT employee_key, SUM(weight_factor) FROM dw.bridge_employee_territory GROUP BY employee_key"
    ).fetchall()
    assert len(emp_sums) == 12
    assert all(total == Decimal("1.0000") for _, total in emp_sums)

    unshipped_cnt = dw_conn.execute(
        "SELECT COUNT(*) FROM dw.fact_sales WHERE ship_date_key = 0"
    ).fetchone()[0]
    assert unshipped_cnt > 0

    non_bulk = dw_conn.execute(
        "SELECT COUNT(*) FROM dw.fact_sales WHERE etl_batch_id = 0 AND order_no NOT LIKE 'BULK-%'"
    ).fetchone()[0]
    assert non_bulk == 0

    bad_profit = dw_conn.execute(
        "SELECT COUNT(*) FROM dw.fact_sales WHERE gross_profit_vnd <> net_sales_vnd - cogs_vnd"
    ).fetchone()[0]
    assert bad_profit == 0

    bad_inv_val = dw_conn.execute(
        """
        SELECT COUNT(*)
        FROM dw.fact_inventory_snapshot inv
        JOIN dw.dim_product p ON p.product_key = inv.product_key
        WHERE inv.inventory_value_vnd <> ROUND(inv.quantity_on_hand * p.unit_cost_vnd, 2)
        """
    ).fetchone()[0]
    assert bad_inv_val == 0


def test_dw_bulk_seed_syncs_fact_sales_sequence(dw_bulk_seeded, dw_conn):
    max_key = dw_conn.execute("SELECT MAX(sales_fact_key) FROM dw.fact_sales").fetchone()[0]
    assert max_key is not None and max_key >= 150000

    row = dw_conn.execute(
        """
        INSERT INTO dw.fact_sales (
            order_date_key, ship_date_key, customer_key, product_key,
            employee_key, shipping_city_key, channel_key,
            order_no, order_line_no, currency_code,
            quantity, unit_price_vnd, exchange_rate_to_vnd, discount_rate,
            gross_amount_vnd, discount_amount_vnd, net_sales_vnd,
            cogs_vnd, gross_profit_vnd, freight_allocated_vnd, etl_batch_id
        )
        SELECT
            20250401, 20250403,
            (SELECT customer_key FROM dw.dim_customer WHERE is_current = TRUE LIMIT 1),
            (SELECT product_key FROM dw.dim_product WHERE is_current = TRUE LIMIT 1),
            (SELECT employee_key FROM dw.dim_employee LIMIT 1),
            (SELECT city_key FROM dw.dim_geography WHERE city_key > 0 LIMIT 1),
            (SELECT channel_key FROM dw.dim_channel LIMIT 1),
            'SEQ-TEST-0001', 1, 'VND',
            1, 1000000.00, 1.0000, 0.0000,
            1000000.00, 0.00, 1000000.00,
            800000.00, 200000.00, 0.00, 0
        RETURNING sales_fact_key
        """
    ).fetchone()
    assert row[0] > max_key


def test_dw_bulk_seed_is_idempotent_and_refreshes_marts(dw_conn):
    from scripts.seed_dw_bulk import seed_dw_bulk

    c1 = seed_dw_bulk()
    c2 = seed_dw_bulk()
    assert c1 == c2
    assert c2["fact_sales"] >= 150000
    assert c2["fact_inventory_snapshot"] >= 30000

    max_bulk_inv_date = dw_conn.execute(
        "SELECT MAX(snapshot_date_key) FROM dw.fact_inventory_snapshot WHERE etl_batch_id = 0"
    ).fetchone()[0]
    assert max_bulk_inv_date <= 20261130

    for mv in (
        "mart.mv_sales_monthly_category_region",
        "mart.mv_sales_customer_segment_quarter",
        "mart.mv_inventory_monthly_summary",
    ):
        assert dw_conn.execute(f"SELECT COUNT(*) FROM {mv}").fetchone()[0] > 0

    analyzed = {
        r[0]: r[1]
        for r in dw_conn.execute(
            """
            SELECT relname, last_analyze
            FROM pg_stat_user_tables
            WHERE schemaname = 'dw' AND relname IN ('fact_sales_2025', 'fact_inventory_snapshot')
            """
        ).fetchall()
    }
    assert analyzed.get("fact_sales_2025") is not None
    assert analyzed.get("fact_inventory_snapshot") is not None
