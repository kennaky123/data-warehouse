"""Multi-source BPMN staging extractors (Step 01_extract_sources)."""

from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from typing import Any

import psycopg

from app.etl.audit import (
    VALID_RUN_MODES,
    get_watermark,
    log_step_end,
    log_step_start,
    record_error,
)

STG_TABLES: tuple[str, ...] = (
    "stg_geo_regions",
    "stg_exchange_rates",
    "stg_warehouse_stock",
    "stg_customers",
    "stg_products",
    "stg_employees",
    "stg_orders",
    "stg_order_items",
    "stg_order_promotions",
)

_MAX_FX_RATE = Decimal("100000000")


def _parse_optional_int(raw: Any) -> int | None:
    """Parse an integer string or return None if blank/non-numeric."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _parse_nonneg_int(value: Any) -> int | None:
    """Parse a non-negative integer while rejecting booleans and floats."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed = int(text)
        except ValueError:
            return None
        return parsed if parsed >= 0 else None
    return None


def _stage_geo_regions(
    dw_conn: psycopg.Connection,
    run_id: int,
    geo_path: Path,
) -> int:
    """Extract geo_regions.csv raw rows into stg.stg_geo_regions for validation in Step 02."""
    if not geo_path.is_file():
        raise FileNotFoundError(f"Missing external geo file: {geo_path}")

    rows: list[tuple[Any, ...]] = []
    with geo_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                (
                    run_id,
                    (row.get("city_name") or "")[:100],
                    (row.get("province_name") or "")[:100],
                    (row.get("region_name") or "")[:100],
                    (row.get("country_name") or "")[:80],
                    (row.get("region_code") or "")[:20],
                    _parse_optional_int(row.get("population")),
                )
            )

    if rows:
        with dw_conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO stg.stg_geo_regions (
                    batch_run_id, city_name, province_name, region_name,
                    country_name, region_code, population
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                rows,
            )
    return len(rows)


def _stage_exchange_rates(
    dw_conn: psycopg.Connection,
    run_id: int,
    fx_path: Path,
) -> tuple[int, int]:
    """Extract and validate exchange_rates.csv into stg.stg_exchange_rates via COPY."""
    if not fx_path.is_file():
        raise FileNotFoundError(f"Missing external FX file: {fx_path}")

    valid_rows: list[tuple[int, date, str, Decimal]] = []
    rejected = 0

    with fx_path.open("r", encoding="utf-8-sig", newline="") as f:
        for idx, row in enumerate(csv.DictReader(f), start=1):
            raw_date = (row.get("rate_date") or "").strip()
            raw_curr = (row.get("currency_code") or "").strip().upper()
            raw_rate = (row.get("rate_to_vnd") or "").strip()
            nat_key = f"{raw_date}|{raw_curr}" if (raw_date or raw_curr) else f"row-{idx}"

            try:
                parsed_date = date.fromisoformat(raw_date)
                if len(raw_curr) != 3 or not raw_curr.isalpha():
                    raise ValueError(f"Invalid currency_code {raw_curr!r}")
                parsed_rate = Decimal(raw_rate)
                if (
                    not parsed_rate.is_finite()
                    or parsed_rate <= Decimal("0")
                    or parsed_rate >= _MAX_FX_RATE
                ):
                    raise ValueError(f"Out-of-range rate_to_vnd {raw_rate!r}")
                parsed_rate = parsed_rate.quantize(Decimal("0.0001"))
            except (ValueError, InvalidOperation) as exc:
                record_error(
                    dw_conn,
                    run_id,
                    source_name="exchange_rates.csv",
                    natural_key=nat_key,
                    error_code="INVALID_FX_ROW",
                    error_message=f"Invalid exchange rate row {idx}: {exc}",
                    raw_payload=dict(row),
                )
                rejected += 1
                continue

            valid_rows.append((run_id, parsed_date, raw_curr, parsed_rate))

    if valid_rows:
        with dw_conn.cursor() as cur:
            with cur.copy(
                """
                COPY stg.stg_exchange_rates (
                    batch_run_id, rate_date, currency_code, rate_to_vnd
                ) FROM STDIN
                """
            ) as copy:
                for rec in valid_rows:
                    copy.write_row(rec)

    return len(valid_rows), rejected


def _stage_warehouse_stock(
    dw_conn: psycopg.Connection,
    run_id: int,
    stock_path: Path,
) -> tuple[int, int]:
    """Extract and validate warehouse_stock_feed.json into stg.stg_warehouse_stock via COPY."""
    if not stock_path.is_file():
        raise FileNotFoundError(f"Missing external warehouse stock file: {stock_path}")

    raw_data = json.loads(stock_path.read_text(encoding="utf-8-sig"))
    if not isinstance(raw_data, list):
        record_error(
            dw_conn,
            run_id,
            source_name="warehouse_stock_feed.json",
            natural_key="ROOT",
            error_code="INVALID_STOCK_ROW",
            error_message="Expected JSON array at top level",
            raw_payload={"type": type(raw_data).__name__},
        )
        return 0, 1

    valid_rows: list[tuple[int, date, str, str, int, int, int, int]] = []
    rejected = 0

    for idx, item in enumerate(raw_data, start=1):
        if not isinstance(item, dict):
            record_error(
                dw_conn,
                run_id,
                source_name="warehouse_stock_feed.json",
                natural_key=f"item-{idx}",
                error_code="INVALID_STOCK_ROW",
                error_message="Stock entry is not a JSON object",
                raw_payload={"item": item},
            )
            rejected += 1
            continue

        raw_date = str(item.get("snapshot_date") or "").strip()
        wh_code = str(item.get("warehouse_code") or "").strip()
        sku = str(item.get("sku") or "").strip()
        nat_key = f"{raw_date}|{wh_code}|{sku}" if (raw_date or wh_code or sku) else f"item-{idx}"

        try:
            snap_date = date.fromisoformat(raw_date)
            if not wh_code or not sku:
                raise ValueError("warehouse_code and sku are required")
            qty_on_hand = _parse_nonneg_int(item.get("quantity_on_hand"))
            qty_reserved = _parse_nonneg_int(item.get("quantity_reserved"))
            units_received = _parse_nonneg_int(item.get("units_received"))
            units_sold_day = _parse_nonneg_int(item.get("units_sold_day"))
            if None in (qty_on_hand, qty_reserved, units_received, units_sold_day):
                raise ValueError("Quantity metrics must be non-negative integers")
        except ValueError as exc:
            record_error(
                dw_conn,
                run_id,
                source_name="warehouse_stock_feed.json",
                natural_key=nat_key,
                error_code="INVALID_STOCK_ROW",
                error_message=f"Invalid stock entry {idx}: {exc}",
                raw_payload=item,
            )
            rejected += 1
            continue

        valid_rows.append(
            (
                run_id,
                snap_date,
                wh_code[:32],
                sku[:40],
                int(qty_on_hand),
                int(qty_reserved),
                int(units_received),
                int(units_sold_day),
            )
        )

    if valid_rows:
        with dw_conn.cursor() as cur:
            with cur.copy(
                """
                COPY stg.stg_warehouse_stock (
                    batch_run_id, snapshot_date, warehouse_code, sku,
                    quantity_on_hand, quantity_reserved, units_received, units_sold_day
                ) FROM STDIN
                """
            ) as copy:
                for rec in valid_rows:
                    copy.write_row(rec)

    return len(valid_rows), rejected


def extract_all_sources(
    oltp_conn: psycopg.Connection,
    dw_conn: psycopg.Connection,
    run_id: int,
    mode: str,
    external_dir: Path,
) -> dict[str, int]:
    """Step 01_extract_sources: extract OLTP (FULL/INCREMENTAL) and 3 external feeds into stg.*."""
    if mode not in VALID_RUN_MODES:
        raise ValueError(f"Invalid mode {mode!r}; expected one of {sorted(VALID_RUN_MODES)}")

    ext_path = Path(external_dir)
    step_id = log_step_start(dw_conn, run_id, "01_extract_sources", "SOURCE_EXTRACT", "DATA")

    # Partition staging tables cleanly by batch_run_id without TRUNCATE
    for table in STG_TABLES:
        dw_conn.execute(f"DELETE FROM stg.{table} WHERE batch_run_id = %s", (run_id,))

    rejected = 0
    geo_cnt = _stage_geo_regions(dw_conn, run_id, ext_path / "geo_regions.csv")
    fx_cnt, fx_rej = _stage_exchange_rates(dw_conn, run_id, ext_path / "exchange_rates.csv")
    stock_cnt, stock_rej = _stage_warehouse_stock(
        dw_conn, run_id, ext_path / "warehouse_stock_feed.json"
    )
    rejected += fx_rej + stock_rej

    is_inc = mode == "INCREMENTAL"
    wm_customers = get_watermark(dw_conn, "oltp_customers") if is_inc else None
    wm_products = get_watermark(dw_conn, "oltp_products") if is_inc else None
    wm_employees = get_watermark(dw_conn, "oltp_employees") if is_inc else None
    wm_orders = get_watermark(dw_conn, "oltp_orders") if is_inc else None

    # 1. Customers
    cust_sql = """
        SELECT id, customer_code, full_name, email, phone, customer_type,
               age_group, profession, industry, company_size,
               customer_segment, loyalty_tier, city_name, province_name,
               country_name, updated_at
        FROM public.customers
    """
    cust_params: tuple[Any, ...] = ()
    if is_inc:
        cust_sql += " WHERE updated_at > %s"
        cust_params = (wm_customers,)
    cust_sql += " ORDER BY id"
    cust_rows = oltp_conn.execute(cust_sql, cust_params).fetchall()
    if cust_rows:
        with dw_conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO stg.stg_customers (
                    batch_run_id, customer_id, customer_code, full_name, email, phone,
                    customer_type, age_group, profession, industry, company_size,
                    customer_segment, loyalty_tier, city_name, province_name,
                    country_name, source_updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [(run_id, *r) for r in cust_rows],
            )

    # 2. Products + snowflaked hierarchy (track GREATEST updated_at across parent tables)
    prod_sql = """
        SELECT p.id, p.sku, p.name, p.brand,
               sc.id, sc.name, c.id, c.name, c.description,
               sup.id, sup.name, sup.origin_country, sup.origin_region,
               p.list_price_vnd, p.unit_cost_vnd, p.is_discontinued,
               GREATEST(p.updated_at, sc.updated_at, c.updated_at, sup.updated_at) AS source_updated_at
        FROM public.products p
        JOIN public.subcategories sc ON sc.id = p.subcategory_id
        JOIN public.categories c ON c.id = sc.category_id
        JOIN public.suppliers sup ON sup.id = p.supplier_id
    """
    prod_params: tuple[Any, ...] = ()
    if is_inc:
        prod_sql += (
            " WHERE GREATEST(p.updated_at, sc.updated_at, c.updated_at, sup.updated_at) > %s"
        )
        prod_params = (wm_products,)
    prod_sql += " ORDER BY p.id"
    prod_rows = oltp_conn.execute(prod_sql, prod_params).fetchall()
    if prod_rows:
        with dw_conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO stg.stg_products (
                    batch_run_id, product_id, sku, product_name, brand,
                    subcategory_id, subcategory_name, category_id, category_name, category_desc,
                    supplier_id, supplier_name, origin_country, origin_region,
                    list_price_vnd, unit_cost_vnd, is_discontinued, source_updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [(run_id, *r) for r in prod_rows],
            )

    # 3. Employees
    emp_sql = """
        SELECT id, employee_code, full_name, role_title, manager_id,
               hire_date, assigned_cities, updated_at
        FROM public.employees
    """
    emp_params: tuple[Any, ...] = ()
    if is_inc:
        emp_sql += " WHERE updated_at > %s"
        emp_params = (wm_employees,)
    emp_sql += " ORDER BY id"
    emp_rows = oltp_conn.execute(emp_sql, emp_params).fetchall()
    if emp_rows:
        with dw_conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO stg.stg_employees (
                    batch_run_id, employee_id, employee_code, full_name, role_title,
                    manager_id, hire_date, assigned_cities, source_updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [(run_id, *r) for r in emp_rows],
            )

    # 4. Orders + complete co-extracted order_items & order_promotions
    if is_inc:
        order_rows = oltp_conn.execute(
            """
            SELECT o.id, o.order_no, o.customer_id, o.employee_id, o.channel_code,
                   o.order_date, o.ship_date, o.status, o.currency_code,
                   o.shipping_city, o.shipping_province, o.shipping_country,
                   o.freight_amount_orig,
                   GREATEST(
                       o.updated_at,
                       COALESCE(
                           (SELECT MAX(oi.updated_at) FROM public.order_items oi WHERE oi.order_id = o.id),
                           o.updated_at
                       )
                   ) AS source_updated_at
            FROM public.orders o
            WHERE o.updated_at > %s
               OR EXISTS (
                   SELECT 1 FROM public.order_items oi
                   WHERE oi.order_id = o.id AND oi.updated_at > %s
               )
            ORDER BY o.id
            """,
            (wm_orders, wm_orders),
        ).fetchall()
        order_ids = [int(r[0]) for r in order_rows]
        if order_ids:
            item_rows = oltp_conn.execute(
                """
                SELECT order_id, line_no, product_id, quantity, unit_price_orig,
                       discount_rate, updated_at
                FROM public.order_items
                WHERE order_id = ANY(%s)
                ORDER BY order_id, line_no
                """,
                (order_ids,),
            ).fetchall()
            promo_rows = oltp_conn.execute(
                """
                SELECT order_id, line_no, promotion_id, allocation_weight
                FROM public.order_promotions
                WHERE order_id = ANY(%s)
                ORDER BY order_id, line_no, promotion_id
                """,
                (order_ids,),
            ).fetchall()
        else:
            item_rows = []
            promo_rows = []
    else:
        order_rows = oltp_conn.execute(
            """
            SELECT id, order_no, customer_id, employee_id, channel_code,
                   order_date, ship_date, status, currency_code,
                   shipping_city, shipping_province, shipping_country,
                   freight_amount_orig, updated_at
            FROM public.orders
            ORDER BY id
            """
        ).fetchall()
        item_rows = oltp_conn.execute(
            """
            SELECT order_id, line_no, product_id, quantity, unit_price_orig,
                   discount_rate, updated_at
            FROM public.order_items
            ORDER BY order_id, line_no
            """
        ).fetchall()
        promo_rows = oltp_conn.execute(
            """
            SELECT order_id, line_no, promotion_id, allocation_weight
            FROM public.order_promotions
            ORDER BY order_id, line_no, promotion_id
            """
        ).fetchall()

    if order_rows:
        with dw_conn.cursor() as cur:
            with cur.copy(
                """
                COPY stg.stg_orders (
                    batch_run_id, order_id, order_no, customer_id, employee_id,
                    channel_code, order_date, ship_date, status, currency_code,
                    shipping_city, shipping_province, shipping_country,
                    freight_amount_orig, source_updated_at
                ) FROM STDIN
                """
            ) as copy:
                for r in order_rows:
                    copy.write_row((run_id, *r))

    if item_rows:
        with dw_conn.cursor() as cur:
            with cur.copy(
                """
                COPY stg.stg_order_items (
                    batch_run_id, order_id, line_no, product_id, quantity,
                    unit_price_orig, discount_rate, source_updated_at
                ) FROM STDIN
                """
            ) as copy:
                for r in item_rows:
                    copy.write_row((run_id, *r))

    if promo_rows:
        with dw_conn.cursor() as cur:
            with cur.copy(
                """
                COPY stg.stg_order_promotions (
                    batch_run_id, order_id, line_no, promotion_id, allocation_weight
                ) FROM STDIN
                """
            ) as copy:
                for r in promo_rows:
                    copy.write_row((run_id, *r))

    counts: dict[str, int] = {
        "stg_geo_regions": geo_cnt,
        "stg_exchange_rates": fx_cnt,
        "stg_warehouse_stock": stock_cnt,
        "stg_customers": len(cust_rows),
        "stg_products": len(prod_rows),
        "stg_employees": len(emp_rows),
        "stg_orders": len(order_rows),
        "stg_order_items": len(item_rows),
        "stg_order_promotions": len(promo_rows),
    }
    total_staged = sum(counts.values())
    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=total_staged + rejected,
        output_rows=total_staged,
        rejected_rows=rejected,
        detail_json=counts,
    )
    return counts
