from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
import os
import threading
from typing import Any

import psycopg


def _oltp_autocommit_conn() -> psycopg.Connection:
    """Open an isolated autocommit OLTP connection for cleanup teardowns."""
    dsn = os.getenv(
        "OLTP_DSN",
        "postgresql://techretail:techretail_pass@localhost:5432/techretail_oltp",
    )
    return psycopg.connect(dsn, autocommit=True, options="-c timezone=UTC")


def _cleanup_order_and_restore_inventory(
    order_no: str | None,
    product_id: int,
    inv_before: list[tuple[int, int, Any]],
) -> None:
    """Delete a test order and restore exact per-warehouse inventory rows."""
    with _oltp_autocommit_conn() as conn:
        if order_no:
            conn.execute("DELETE FROM public.orders WHERE order_no = %s", (order_no,))
        for warehouse_id, qty_on_hand, updated_at in inv_before:
            conn.execute(
                """
                UPDATE public.inventory_balances
                SET quantity_on_hand = %s, updated_at = %s
                WHERE warehouse_id = %s AND product_id = %s
                """,
                (qty_on_hand, updated_at, warehouse_id, product_id),
            )


def _snapshot_customer(conn: psycopg.Connection, customer_id: int) -> tuple[Any, ...]:
    row = conn.execute(
        """
        SELECT full_name, email, phone, customer_segment, loyalty_tier,
               city_name, province_name, country_name, updated_at
        FROM public.customers
        WHERE id = %s
        """,
        (customer_id,),
    ).fetchone()
    assert row is not None
    return row


def _restore_customer(customer_id: int, snap: tuple[Any, ...]) -> None:
    with _oltp_autocommit_conn() as conn:
        conn.execute(
            """
            UPDATE public.customers
            SET full_name = %s,
                email = %s,
                phone = %s,
                customer_segment = %s,
                loyalty_tier = %s,
                city_name = %s,
                province_name = %s,
                country_name = %s,
                updated_at = %s
            WHERE id = %s
            """,
            (*snap, customer_id),
        )


def _snapshot_product(conn: psycopg.Connection, product_id: int) -> tuple[Any, ...]:
    row = conn.execute(
        """
        SELECT name, list_price_vnd, unit_cost_vnd, is_discontinued, updated_at
        FROM public.products
        WHERE id = %s
        """,
        (product_id,),
    ).fetchone()
    assert row is not None
    return row


def _restore_product(product_id: int, snap: tuple[Any, ...]) -> None:
    with _oltp_autocommit_conn() as conn:
        conn.execute(
            """
            UPDATE public.products
            SET name = %s,
                list_price_vnd = %s,
                unit_cost_vnd = %s,
                is_discontinued = %s,
                updated_at = %s
            WHERE id = %s
            """,
            (*snap, product_id),
        )


def test_shop_catalog_returns_entities_and_supports_filters(client):
    resp = client.get("/api/v1/shop/catalog")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["products"]) >= 30
    assert len(body["customers"]) >= 40
    assert len(body["employees"]) >= 12
    assert len(body["promotions"]) >= 6
    assert set(body["categories"]) >= {"Laptop", "Smartphone", "Tablet & Audio", "Accessories"}

    first_prod = body["products"][0]
    assert first_prod["id"] == 1
    assert first_prod["stock_on_hand"] > 0

    filtered_cat_resp = client.get("/api/v1/shop/catalog", params={"category": "Laptop"})
    assert filtered_cat_resp.status_code == 200
    filtered_cat = filtered_cat_resp.json()
    assert len(filtered_cat["products"]) > 0
    assert all(p["category_name"] == "Laptop" for p in filtered_cat["products"])

    filtered_search_resp = client.get("/api/v1/shop/catalog", params={"search": "SKU-LAP-001"})
    assert filtered_search_resp.status_code == 200
    filtered_search = filtered_search_resp.json()
    assert len(filtered_search["products"]) == 1
    assert filtered_search["products"][0]["sku"] == "SKU-LAP-001"


def test_shop_order_atomic_and_multi_promo(client, oltp_conn):
    cat = client.get("/api/v1/shop/catalog").json()
    prod = cat["products"][0]
    cust = cat["customers"][0]
    emp = cat["employees"][0]
    promo_a, promo_b = cat["promotions"][0], cat["promotions"][1]

    inv_before = oltp_conn.execute(
        """
        SELECT warehouse_id, quantity_on_hand, updated_at
        FROM public.inventory_balances
        WHERE product_id = %s
        ORDER BY warehouse_id
        """,
        (prod["id"],),
    ).fetchall()
    total_before = sum(r[1] for r in inv_before)

    order_no = None
    try:
        resp = client.post(
            "/api/v1/shop/orders",
            json={
                "customer_id": cust["id"],
                "employee_id": emp["id"],
                "channel_code": "WEB",
                "currency_code": "USD",
                "items": [{"product_id": prod["id"], "quantity": 2}],
                "promotion_ids": [promo_a["id"], promo_b["id"]],
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        order_no = data["order_no"]
        assert order_no.startswith("ORD-")
        assert data["currency_code"] == "USD"
        assert 24500.0 <= data["exchange_rate_to_vnd"] <= 25400.0
        assert date.fromisoformat(data["order_date"][:10]) <= date(2026, 12, 8)
        assert data["total_orig"] > 0
        assert data["line_count"] == 1
        assert data["promotion_count"] == 2

        oltp_conn.rollback()
        order_row = oltp_conn.execute(
            "SELECT id, status, currency_code, shipping_city FROM public.orders WHERE order_no = %s",
            (order_no,),
        ).fetchone()
        assert order_row is not None
        assert order_row[1] == "PAID"
        assert order_row[2].strip() == "USD"
        assert order_row[3] == cust["city_name"]

        promo_weights = [
            Decimal(r[0])
            for r in oltp_conn.execute(
                "SELECT allocation_weight FROM public.order_promotions WHERE order_id = %s ORDER BY promotion_id",
                (order_row[0],),
            ).fetchall()
        ]
        assert promo_weights == [Decimal("0.5000"), Decimal("0.5000")]
        assert sum(promo_weights) == Decimal("1.0000")

        total_after = oltp_conn.execute(
            "SELECT COALESCE(SUM(quantity_on_hand), 0) FROM public.inventory_balances WHERE product_id = %s",
            (prod["id"],),
        ).fetchone()[0]
        assert total_after == total_before - 2
    finally:
        _cleanup_order_and_restore_inventory(order_no, prod["id"], inv_before)


def test_shop_order_three_promos_dedup_and_exact_weight_sum(client, oltp_conn):
    cat = client.get("/api/v1/shop/catalog").json()
    prod = cat["products"][0]
    cust = cat["customers"][0]
    emp = cat["employees"][0]
    p1, p2, p3 = cat["promotions"][0], cat["promotions"][1], cat["promotions"][2]

    inv_before = oltp_conn.execute(
        """
        SELECT warehouse_id, quantity_on_hand, updated_at
        FROM public.inventory_balances
        WHERE product_id = %s
        ORDER BY warehouse_id
        """,
        (prod["id"],),
    ).fetchall()

    expected_discount = min(
        Decimal("0.8000"),
        (
            Decimal(str(p1["discount_pct"]))
            + Decimal(str(p2["discount_pct"]))
            + Decimal(str(p3["discount_pct"]))
        ).quantize(Decimal("0.0001")),
    )

    order_no = None
    try:
        resp = client.post(
            "/api/v1/shop/orders",
            json={
                "customer_id": cust["id"],
                "employee_id": emp["id"],
                "channel_code": "MOBILE",
                "currency_code": "VND",
                "items": [{"product_id": prod["id"], "quantity": 1}],
                "promotion_ids": [p1["id"], p1["id"], p2["id"], p3["id"]],
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        order_no = data["order_no"]
        assert data["promotion_count"] == 3

        oltp_conn.rollback()
        order_row = oltp_conn.execute(
            "SELECT id FROM public.orders WHERE order_no = %s",
            (order_no,),
        ).fetchone()
        assert order_row is not None

        promo_rows = oltp_conn.execute(
            """
            SELECT promotion_id, allocation_weight
            FROM public.order_promotions
            WHERE order_id = %s
            ORDER BY promotion_id
            """,
            (order_row[0],),
        ).fetchall()
        weights = [Decimal(r[1]) for r in promo_rows]
        assert weights == [Decimal("0.3333"), Decimal("0.3333"), Decimal("0.3334")]
        assert sum(weights) == Decimal("1.0000")

        item_discount = oltp_conn.execute(
            "SELECT discount_rate FROM public.order_items WHERE order_id = %s AND line_no = 1",
            (order_row[0],),
        ).fetchone()
        assert item_discount is not None
        assert Decimal(item_discount[0]) == expected_discount
    finally:
        _cleanup_order_and_restore_inventory(order_no, prod["id"], inv_before)


def test_shop_order_validation_and_atomic_rollback_on_insufficient_stock(client, oltp_conn):
    cat = client.get("/api/v1/shop/catalog").json()
    prod1 = cat["products"][0]
    prod2 = cat["products"][1]
    cust = cat["customers"][0]
    emp = cat["employees"][0]

    r_missing_cust = client.post(
        "/api/v1/shop/orders",
        json={
            "customer_id": 999999,
            "employee_id": emp["id"],
            "items": [{"product_id": prod1["id"], "quantity": 1}],
        },
    )
    assert r_missing_cust.status_code == 404

    r_missing_prod = client.post(
        "/api/v1/shop/orders",
        json={
            "customer_id": cust["id"],
            "employee_id": emp["id"],
            "items": [{"product_id": 999999, "quantity": 1}],
        },
    )
    assert r_missing_prod.status_code == 404

    r_missing_promo = client.post(
        "/api/v1/shop/orders",
        json={
            "customer_id": cust["id"],
            "employee_id": emp["id"],
            "items": [{"product_id": prod1["id"], "quantity": 1}],
            "promotion_ids": [999999],
        },
    )
    assert r_missing_promo.status_code == 404

    oltp_conn.rollback()
    order_count_before = oltp_conn.execute("SELECT COUNT(*) FROM public.orders").fetchone()[0]
    stock1_before = oltp_conn.execute(
        "SELECT COALESCE(SUM(quantity_on_hand), 0) FROM public.inventory_balances WHERE product_id = %s",
        (prod1["id"],),
    ).fetchone()[0]

    need_exceed = prod2["stock_on_hand"] + 1
    exceed_items = [{"product_id": prod1["id"], "quantity": 1}]
    while need_exceed > 0:
        chunk = min(need_exceed, 1000)
        exceed_items.append({"product_id": prod2["id"], "quantity": chunk})
        need_exceed -= chunk

    r_insufficient = client.post(
        "/api/v1/shop/orders",
        json={
            "customer_id": cust["id"],
            "employee_id": emp["id"],
            "items": exceed_items,
        },
    )
    assert r_insufficient.status_code == 409

    oltp_conn.rollback()
    order_count_after = oltp_conn.execute("SELECT COUNT(*) FROM public.orders").fetchone()[0]
    stock1_after = oltp_conn.execute(
        "SELECT COALESCE(SUM(quantity_on_hand), 0) FROM public.inventory_balances WHERE product_id = %s",
        (prod1["id"],),
    ).fetchone()[0]
    assert order_count_after == order_count_before
    assert stock1_after == stock1_before


def test_demo_customer_and_product_scd_mutations_and_status(client, oltp_conn):
    cust_snap = _snapshot_customer(oltp_conn, 1)
    prod_snap = _snapshot_product(oltp_conn, 1)

    try:
        status_resp = client.get("/api/v1/demo/status")
        assert status_resp.status_code == 200
        status_body = status_resp.json()
        assert status_body["customer_oltp"]["customer_id"] == 1
        assert status_body["customer_dw_current"] is not None
        assert status_body["product_oltp"]["product_id"] == 1
        assert status_body["product_dw_current"] is not None
        initial_phone = status_body["customer_oltp"]["phone"]
        initial_city = status_body["customer_oltp"]["city_name"]
        initial_price = Decimal(str(status_body["product_oltp"]["list_price_vnd"]))
        initial_cost = Decimal(str(status_body["product_oltp"]["unit_cost_vnd"]))

        # 1-click default SCD1
        r_scd1 = client.patch("/api/v1/demo/customers/1", json={"mode": "SCD1"})
        assert r_scd1.status_code == 200
        b_scd1 = r_scd1.json()
        assert b_scd1["mode"] == "SCD1"
        assert b_scd1["customer"]["phone"] != initial_phone
        assert b_scd1["customer"]["city_name"] == initial_city

        # Cross-mode contamination checks
        r_cross_1 = client.patch(
            "/api/v1/demo/customers/1",
            json={"mode": "SCD1", "city_name": "Đà Nẵng"},
        )
        assert r_cross_1.status_code == 422

        r_cross_2 = client.patch(
            "/api/v1/demo/customers/1",
            json={"mode": "SCD2", "phone": "0900"},
        )
        assert r_cross_2.status_code == 422

        # SCD2 city change auto-resolves province_name from dim_geography
        r_scd2 = client.patch(
            "/api/v1/demo/customers/1",
            json={"mode": "SCD2", "city_name": "Đà Nẵng"},
        )
        assert r_scd2.status_code == 200
        b_scd2 = r_scd2.json()
        assert b_scd2["mode"] == "SCD2"
        assert b_scd2["customer"]["city_name"] == "Đà Nẵng"
        assert b_scd2["customer"]["province_name"] == "Đà Nẵng"

        # Unknown city without province_name rejected
        r_unknown_city = client.patch(
            "/api/v1/demo/customers/1",
            json={"mode": "SCD2", "city_name": "Atlantis City"},
        )
        assert r_unknown_city.status_code == 422

        # 1-click product default mutation
        r_prod_default = client.patch("/api/v1/demo/products/1", json={})
        assert r_prod_default.status_code == 200
        b_prod_default = r_prod_default.json()
        assert Decimal(str(b_prod_default["product"]["list_price_vnd"])) == initial_price + Decimal("1000000.00")
        assert Decimal(str(b_prod_default["product"]["unit_cost_vnd"])) == initial_cost + Decimal("500000.00")

        # Explicit product price/cost mutation
        r_prod_explicit = client.patch(
            "/api/v1/demo/products/1",
            json={"list_price_vnd": 45500000, "unit_cost_vnd": 35000000},
        )
        assert r_prod_explicit.status_code == 200
        b_prod_explicit = r_prod_explicit.json()
        assert Decimal(str(b_prod_explicit["product"]["list_price_vnd"])) == Decimal("45500000.00")
        assert Decimal(str(b_prod_explicit["product"]["unit_cost_vnd"])) == Decimal("35000000.00")

        # Verify sync flags now False
        after_status = client.get("/api/v1/demo/status").json()
        assert after_status["customer_in_sync"] is False
        assert after_status["product_in_sync"] is False

        # Missing targets -> 404
        assert client.patch("/api/v1/demo/customers/999999", json={"mode": "SCD1"}).status_code == 404
        assert client.patch("/api/v1/demo/products/999999", json={}).status_code == 404
    finally:
        _restore_customer(1, cust_snap)
        _restore_product(1, prod_snap)


def test_inject_bad_record_repeatable(client, oltp_conn):
    injected_ids: list[int] = []
    try:
        r1 = client.post("/api/v1/demo/inject-bad-record")
        r2 = client.post("/api/v1/demo/inject-bad-record")
        assert r1.status_code == 200 and r2.status_code == 200
        b1, b2 = r1.json(), r2.json()
        injected_ids.extend([b1["injected_customer_id"], b2["injected_customer_id"]])
        assert b1["injected_customer_id"] != b2["injected_customer_id"]
        assert b1["customer_code"] != b2["customer_code"]
        assert b1["email"] != b2["email"]
        assert b1["customer_code"].startswith("BAD-")
        assert b2["customer_code"].startswith("BAD-")
        assert b1["bad_city_name"] == "Atlantis City"
        assert b2["bad_city_name"] == "Atlantis City"
    finally:
        if injected_ids:
            with _oltp_autocommit_conn() as conn:
                conn.execute(
                    "DELETE FROM public.customers WHERE id = ANY(%s)",
                    (injected_ids,),
                )


def test_demo_status_returns_404_for_missing_demo_entities(client):
    r_cust = client.get("/api/v1/demo/status", params={"customer_id": 999999})
    assert r_cust.status_code == 404
    assert "999999" in str(r_cust.json().get("detail", ""))
    r_prod = client.get("/api/v1/demo/status", params={"product_id": 999999})
    assert r_prod.status_code == 404
    assert "999999" in str(r_prod.json().get("detail", ""))


def test_shop_order_partial_shipping_geo_resolves_or_rejects(client, oltp_conn):
    cat = client.get("/api/v1/shop/catalog").json()
    prod = cat["products"][0]
    cust = cat["customers"][0]
    emp = cat["employees"][0]

    inv_before = oltp_conn.execute(
        """
        SELECT warehouse_id, quantity_on_hand, updated_at
        FROM public.inventory_balances
        WHERE product_id = %s
        ORDER BY warehouse_id
        """,
        (prod["id"],),
    ).fetchall()

    created_orders: list[str] = []
    try:
        # Province without city -> 422
        r_prov_only = client.post(
            "/api/v1/shop/orders",
            json={
                "customer_id": cust["id"],
                "employee_id": emp["id"],
                "items": [{"product_id": prod["id"], "quantity": 1}],
                "shipping_province": "Đà Nẵng",
            },
        )
        if r_prov_only.status_code == 201:
            created_orders.append(r_prov_only.json()["order_no"])
        assert r_prov_only.status_code == 422

        # Unknown city without province -> 422
        r_unknown_city = client.post(
            "/api/v1/shop/orders",
            json={
                "customer_id": cust["id"],
                "employee_id": emp["id"],
                "items": [{"product_id": prod["id"], "quantity": 1}],
                "shipping_city": "Atlantis City",
            },
        )
        if r_unknown_city.status_code == 201:
            created_orders.append(r_unknown_city.json()["order_no"])
        assert r_unknown_city.status_code == 422

        # Known city without province -> auto-resolves shipping_province from dim_geography
        r_city_only = client.post(
            "/api/v1/shop/orders",
            json={
                "customer_id": cust["id"],
                "employee_id": emp["id"],
                "items": [{"product_id": prod["id"], "quantity": 1}],
                "shipping_city": "Đà Nẵng",
            },
        )
        assert r_city_only.status_code == 201
        order_no = r_city_only.json()["order_no"]
        created_orders.append(order_no)

        oltp_conn.rollback()
        row = oltp_conn.execute(
            "SELECT shipping_city, shipping_province, shipping_country FROM public.orders WHERE order_no = %s",
            (order_no,),
        ).fetchone()
        assert row == ("Đà Nẵng", "Đà Nẵng", "Vietnam")
    finally:
        for ord_no in created_orders:
            _cleanup_order_and_restore_inventory(ord_no, prod["id"], inv_before)


def test_demo_customer_scd2_rejects_province_without_city_and_checks_country(client, oltp_conn):
    cust_snap = _snapshot_customer(oltp_conn, 1)
    try:
        r_prov_only = client.patch(
            "/api/v1/demo/customers/1",
            json={"mode": "SCD2", "province_name": "Đà Nẵng"},
        )
        assert r_prov_only.status_code == 422

        r_bad_country = client.patch(
            "/api/v1/demo/customers/1",
            json={"mode": "SCD2", "city_name": "Đà Nẵng", "country_name": "Mars"},
        )
        assert r_bad_country.status_code == 422
    finally:
        _restore_customer(1, cust_snap)


def test_demo_concurrent_1click_product_updates_do_not_lose_increments(client, oltp_conn):
    prod_snap = _snapshot_product(oltp_conn, 1)
    initial_price = Decimal(prod_snap[1])
    initial_cost = Decimal(prod_snap[2])

    try:
        barrier = threading.Barrier(4)

        def _hit_patch() -> int:
            barrier.wait(timeout=5)
            resp = client.patch("/api/v1/demo/products/1", json={})
            return resp.status_code

        with ThreadPoolExecutor(max_workers=4) as executor:
            statuses = list(executor.map(lambda _: _hit_patch(), range(4)))
        assert statuses == [200, 200, 200, 200]

        oltp_conn.rollback()
        row = oltp_conn.execute(
            "SELECT list_price_vnd, unit_cost_vnd FROM public.products WHERE id = 1"
        ).fetchone()
        assert row is not None
        assert Decimal(row[0]) == initial_price + Decimal("4000000.00")
        assert Decimal(row[1]) == initial_cost + Decimal("2000000.00")
    finally:
        _restore_product(1, prod_snap)


def _dw_autocommit_conn() -> psycopg.Connection:
    """Open an isolated autocommit DW connection for Ruling 4 cleanup teardowns."""
    dsn = os.getenv(
        "DW_DSN",
        "postgresql://techretail:techretail_pass@localhost:5432/techretail_dw",
    )
    return psycopg.connect(dsn, autocommit=True, options="-c timezone=UTC")


def _snapshot_watermarks() -> list[tuple[str, Any, int | None]]:
    with _dw_autocommit_conn() as conn:
        return conn.execute(
            "SELECT source_name, last_extracted_at, last_run_id FROM meta.etl_watermarks ORDER BY source_name"
        ).fetchall()


def _cleanup_etl_run(run_id: int | None, watermarks_before: list[tuple[str, Any, int | None]]) -> None:
    """Restore watermarks FIRST (FK-safe), then purge staged rows and the test meta.etl_runs row."""
    if run_id is None:
        return
    with _dw_autocommit_conn() as conn:
        conn.execute("DELETE FROM meta.etl_watermarks")
        for src, ts, prev_run_id in watermarks_before:
            conn.execute(
                """
                INSERT INTO meta.etl_watermarks (source_name, last_extracted_at, last_run_id)
                VALUES (%s, %s, %s)
                """,
                (src, ts, prev_run_id),
            )
        for stg_table in (
            "stg_geo_regions",
            "stg_exchange_rates",
            "stg_customers",
            "stg_products",
            "stg_employees",
            "stg_orders",
            "stg_order_items",
            "stg_order_promotions",
            "stg_warehouse_stock",
        ):
            conn.execute(f"DELETE FROM stg.{stg_table} WHERE batch_run_id = %s", (run_id,))
        conn.execute("DELETE FROM meta.etl_runs WHERE run_id = %s", (run_id,))


def _cleanup_benchmark_run(benchmark_id: int | None) -> None:
    if benchmark_id is None:
        return
    with _dw_autocommit_conn() as conn:
        conn.execute("DELETE FROM meta.benchmark_runs WHERE benchmark_id = %s", (benchmark_id,))


def test_etl_olap_schema_and_benchmark_endpoints(client):
    watermarks_before = _snapshot_watermarks()
    etl_run_id: int | None = None
    benchmark_id: int | None = None
    try:
        etl_res = client.post("/api/v1/etl/run", json={"mode": "INCREMENTAL"})
        assert etl_res.status_code == 200
        etl_body = etl_res.json()
        etl_run_id = etl_body["run_id"]
        assert etl_body["status"] in ("SUCCESS", "PARTIAL_ERROR")
        assert len(etl_body["steps"]) == 9

        assert client.get("/api/v1/etl/runs").status_code == 200
        assert client.get("/api/v1/etl/scd-history", params={"entity": "customer", "id": 1}).status_code == 200

        bad_olap = client.post(
            "/api/v1/olap/query",
            json={
                "cube": "sales",
                "rows": ["invalid_col"],
                "columns": [],
                "measures": ["net_sales_vnd"],
            },
        )
        assert bad_olap.status_code == 422

        ok_olap = client.post(
            "/api/v1/olap/query",
            json={
                "cube": "sales",
                "rows": ["category_name"],
                "columns": ["calendar_year"],
                "measures": ["net_sales_vnd"],
            },
        )
        assert ok_olap.status_code == 200
        assert ok_olap.json()["source_layer"] == "mart"

        assert len(client.get("/api/v1/olap/mdx-reference").json()["queries"]) == 10
        assert client.get("/api/v1/olap/employee-tree").status_code == 200
        assert len(client.get("/api/v1/schema/metadata").json()["tables"]) >= 12

        bm = client.post("/api/v1/benchmark/run", json={"scenario_code": "BM_SLICE_CHANNEL_CITY"})
        assert bm.status_code == 200
        bm_body = bm.json()
        benchmark_id = bm_body["benchmark_id"]
        assert bm_body["speedup_factor"] >= 3.0
        assert client.get("/api/v1/benchmark/history").status_code == 200
    finally:
        _cleanup_benchmark_run(benchmark_id)
        _cleanup_etl_run(etl_run_id, watermarks_before)


def test_etl_run_commits_and_rejects_concurrent_trigger(client):
    from app.routers import etl as etl_router_mod

    watermarks_before = _snapshot_watermarks()
    run_id: int | None = None
    try:
        resp = client.post("/api/v1/etl/run", json={"mode": "INCREMENTAL", "trigger_source": "UI"})
        assert resp.status_code == 200
        body = resp.json()
        run_id = body["run_id"]
        assert body["run_mode"] == "INCREMENTAL"
        assert body["trigger_source"] == "UI"
        assert len(body["steps"]) == 9

        runs_resp = client.get("/api/v1/etl/runs", params={"limit": 5, "run_id": run_id})
        assert runs_resp.status_code == 200
        runs_body = runs_resp.json()
        assert any(r["run_id"] == run_id for r in runs_body["runs"])
        assert len(runs_body["latest_steps"]) == 9
        assert runs_body["selected_run_id"] == run_id

        assert client.get("/api/v1/etl/runs", params={"run_id": 999999999}).status_code == 404

        assert etl_router_mod._etl_run_lock.acquire(blocking=False)
        try:
            conflict = client.post("/api/v1/etl/run", json={"mode": "INCREMENTAL"})
            assert conflict.status_code == 409
        finally:
            etl_router_mod._etl_run_lock.release()
    finally:
        _cleanup_etl_run(run_id, watermarks_before)


def test_etl_scd_history_customer_product_diff_and_errors(client):
    from app.routers.etl import _compute_changed_fields

    cust_resp = client.get("/api/v1/etl/scd-history", params={"entity": "customer", "id": 1})
    assert cust_resp.status_code == 200
    cust_body = cust_resp.json()
    assert cust_body["entity"] == "customer"
    assert cust_body["natural_id"] == 1
    assert cust_body["version_count"] >= 1
    assert cust_body["current_version"] is not None
    assert len(cust_body["versions"]) == cust_body["version_count"]
    assert cust_body["versions"][0]["changed_from_prev"] == []

    prod_resp = client.get("/api/v1/etl/scd-history", params={"entity": "product", "id": 1})
    assert prod_resp.status_code == 200
    prod_body = prod_resp.json()
    assert prod_body["entity"] == "product"
    assert prod_body["version_count"] >= 1
    assert "list_price_vnd" in prod_body["versions"][0]["attributes"]

    assert _compute_changed_fields(
        {"city_name": "Hà Nội", "loyalty_tier": "SILVER", "phone": "0901"},
        {"city_name": "Đà Nẵng", "loyalty_tier": "PLATINUM", "phone": "0901"},
    ) == ["city_name", "loyalty_tier"]

    assert client.get("/api/v1/etl/scd-history", params={"entity": "customer", "id": 999999}).status_code == 404
    assert client.get("/api/v1/etl/scd-history", params={"entity": "product", "id": 999999}).status_code == 404
    assert client.get("/api/v1/etl/scd-history", params={"entity": "order", "id": 1}).status_code == 422
    assert client.get("/api/v1/etl/scd-history", params={"entity": "customer", "id": 0}).status_code == 422


def test_olap_endpoints_validation_employee_tree_and_mdx_catalog(client):
    # 1. Sales MV + Inventory + Drill-Across + Fiscal + Window + CUBE
    r_sales = client.post(
        "/api/v1/olap/query",
        json={
            "cube": "sales",
            "rows": ["category_name", "region_name"],
            "columns": ["calendar_year"],
            "measures": ["net_sales_vnd", "gross_profit_vnd"],
            "calendar_mode": "CALENDAR",
            "olap_mode": "STANDARD",
        },
    )
    assert r_sales.status_code == 200
    b_sales = r_sales.json()
    assert b_sales["source_layer"] == "mart"
    assert "FROM [TechRetailSales]" in b_sales["equivalent_mdx"]

    r_drill = client.post(
        "/api/v1/olap/query",
        json={
            "cube": "drill_across",
            "rows": ["calendar_year", "calendar_month", "category_name", "region_name"],
            "columns": [],
            "measures": ["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
            "limit": 20,
        },
    )
    assert r_drill.status_code == 200
    assert r_drill.json()["source_layer"] == "dw"

    r_win = client.post(
        "/api/v1/olap/query",
        json={
            "cube": "sales",
            "rows": ["category_name", "calendar_year", "calendar_month"],
            "columns": [],
            "measures": ["net_sales_vnd"],
            "calendar_mode": "FISCAL",
            "olap_mode": "WINDOW",
            "window_fn": "MOV_AVG_3M",
            "limit": 30,
        },
    )
    assert r_win.status_code == 200
    assert "ROWS BETWEEN 2 PRECEDING AND CURRENT ROW" in r_win.json()["executed_sql"]

    # 2. Validation errors -> 422
    assert (
        client.post(
            "/api/v1/olap/query",
            json={
                "cube": "sales",
                "rows": ["category_name"],
                "columns": [],
                "measures": ["net_sales_vnd"],
                "filters": {"region_name": []},
            },
        ).status_code
        == 422
    )

    # 3. Employee recursive tree
    tree_resp = client.get("/api/v1/olap/employee-tree", params={"calendar_year": 2025})
    assert tree_resp.status_code == 200
    nodes = tree_resp.json()["nodes"]
    assert len(nodes) >= 12
    assert nodes[0]["team_net_sales_vnd"] >= nodes[0]["personal_net_sales_vnd"]

    sub_resp = client.get("/api/v1/olap/employee-tree", params={"manager_key": nodes[0]["employee_key"]})
    assert sub_resp.status_code == 200 and len(sub_resp.json()["nodes"]) >= 1

    assert client.get("/api/v1/olap/employee-tree", params={"calendar_year": 3000000000}).status_code == 422

    # 4. 10-query Chapter 4 MDX catalog
    mdx_resp = client.get("/api/v1/olap/mdx-reference")
    assert mdx_resp.status_code == 200
    queries = mdx_resp.json()["queries"]
    assert len(queries) == 10
    assert queries[0]["id"] == "MDX-01"
    assert all(q["mdx"].strip() for q in queries)


def test_schema_metadata_live_counts_partitions_bus_matrix_and_measures(client):
    resp = client.get("/api/v1/schema/metadata")
    assert resp.status_code == 200
    body = resp.json()

    tables_by_fq = {f"{t['schema_name']}.{t['table_name']}": t for t in body["tables"]}
    assert len(tables_by_fq) == 18  # 15 dw tables + 3 mart materialized views
    assert "dw.fact_sales" in tables_by_fq
    assert "dw.fact_inventory_snapshot" in tables_by_fq
    for mv in (
        "mart.mv_sales_monthly_category_region",
        "mart.mv_sales_customer_segment_quarter",
        "mart.mv_inventory_monthly_summary",
    ):
        assert mv in tables_by_fq
        assert tables_by_fq[mv]["table_type"] == "MATERIALIZED_VIEW"
        assert len(tables_by_fq[mv]["columns"]) > 0
        assert tables_by_fq[mv]["row_count"] > 0

    fact_sales_meta = tables_by_fq["dw.fact_sales"]
    assert fact_sales_meta["table_type"] == "PARTITIONED_TABLE"
    assert fact_sales_meta["row_count"] >= 150000
    assert len(fact_sales_meta["partitions"]) == 5
    assert sum(p["row_count"] for p in fact_sales_meta["partitions"]) == fact_sales_meta["row_count"]
    assert tables_by_fq["dw.fact_inventory_snapshot"]["row_count"] >= 30000

    assert len(body["bus_matrix"]) == 2
    assert len(body["measures"]) == 10
    assert {m["additivity"] for m in body["measures"]} == {"ADDITIVE", "SEMI_ADDITIVE", "NON_ADDITIVE"}
    assert len(body["hierarchies"]) >= 6


def test_benchmark_run_persists_to_history_and_validates_inputs(client):
    benchmark_id: int | None = None
    try:
        run_resp = client.post("/api/v1/benchmark/run", json={"scenario_code": "BM_CAT_REG_MONTH"})
        assert run_resp.status_code == 200
        bm = run_resp.json()
        benchmark_id = bm["benchmark_id"]
        assert bm["mv_ms"] < 30.0
        assert bm["speedup_factor"] >= 3.0
        assert bm["pruning_proof"]["pruning_verified"] is True
        assert bm["scanned_partitions"] == ["fact_sales_2025"]

        hist_resp = client.get("/api/v1/benchmark/history", params={"limit": 5})
        assert hist_resp.status_code == 200
        hist = hist_resp.json()
        assert len(hist["scenarios"]) == 3
        assert any(r["benchmark_id"] == benchmark_id for r in hist["runs"])

        assert client.post("/api/v1/benchmark/run", json={"scenario_code": "BM_INVALID"}).status_code == 422
        assert client.get("/api/v1/benchmark/history", params={"limit": 0}).status_code == 422
        assert client.get("/api/v1/benchmark/history", params={"limit": 201}).status_code == 422
    finally:
        _cleanup_benchmark_run(benchmark_id)


def test_cleanup_etl_run_handles_empty_initial_watermarks():
    watermarks_before = _snapshot_watermarks()
    dummy_run_id: int | None = None
    try:
        with _dw_autocommit_conn() as conn:
            conn.execute("DELETE FROM meta.etl_watermarks")
            row = conn.execute(
                """
                INSERT INTO meta.etl_runs (run_mode, trigger_source, status)
                VALUES ('INCREMENTAL', 'CLI', 'SUCCESS')
                RETURNING run_id
                """
            ).fetchone()
            assert row is not None
            dummy_run_id = int(row[0])
            conn.execute(
                """
                INSERT INTO meta.etl_watermarks (source_name, last_extracted_at, last_run_id)
                VALUES ('oltp_orders', NOW(), %s)
                """,
                (dummy_run_id,),
            )

        _cleanup_etl_run(dummy_run_id, [])

        with _dw_autocommit_conn() as conn:
            assert (
                conn.execute(
                    "SELECT COUNT(*) FROM meta.etl_runs WHERE run_id = %s",
                    (dummy_run_id,),
                ).fetchone()[0]
                == 0
            )
            assert conn.execute("SELECT COUNT(*) FROM meta.etl_watermarks").fetchone()[0] == 0
        dummy_run_id = None
    finally:
        with _dw_autocommit_conn() as conn:
            conn.execute("DELETE FROM meta.etl_watermarks")
            for src, ts, prev_run_id in watermarks_before:
                conn.execute(
                    """
                    INSERT INTO meta.etl_watermarks (source_name, last_extracted_at, last_run_id)
                    VALUES (%s, %s, %s)
                    """,
                    (src, ts, prev_run_id),
                )
            if dummy_run_id is not None:
                conn.execute("DELETE FROM meta.etl_runs WHERE run_id = %s", (dummy_run_id,))
