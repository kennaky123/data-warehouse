import csv
from datetime import date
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
