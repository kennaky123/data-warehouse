"""Fact, M:N promotion bridge, and Materialized View loaders (Steps 06-09)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
import time
from typing import Any

import psycopg
from psycopg import sql

from app.etl.audit import log_step_end, log_step_start, record_error

MV_TARGETS: tuple[str, ...] = (
    "mart.mv_sales_monthly_category_region",
    "mart.mv_sales_customer_segment_quarter",
    "mart.mv_inventory_monthly_summary",
)

_QUANT_2 = Decimal("0.01")
_QUANT_4 = Decimal("0.0001")
_ONE_WEIGHT = Decimal("1.0000")
_MIN_WEIGHT = Decimal("0.0001")


def _normalize_utc(ts: datetime) -> datetime:
    """Normalize a datetime to timezone-aware UTC."""
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _lookup_scd2_version(
    versions: list[tuple[Any, ...]],
    order_ts: datetime,
) -> tuple[Any, ...] | None:
    """Resolve the point-in-time SCD2 version matching effective_from <= order_ts < effective_to."""
    if not versions:
        return None
    target_ts = _normalize_utc(order_ts)
    for entry in versions:
        eff_from = _normalize_utc(entry[-3])
        eff_to = _normalize_utc(entry[-2])
        if eff_from <= target_ts < eff_to:
            return entry

    earliest_from = _normalize_utc(versions[0][-3])
    if target_ts < earliest_from:
        return versions[0]

    for entry in versions:
        if bool(entry[-1]):
            return entry
    return versions[-1]


def normalize_promotion_weights(
    raw_weights: list[tuple[int, Decimal]],
) -> list[tuple[int, Decimal]]:
    """Normalize promotion allocation weights so they sum to exactly 1.0000."""
    if not raw_weights:
        return [(0, _ONE_WEIGHT)]

    aggregated: dict[int, Decimal] = {}
    has_non_positive = False
    for promo_key, raw_w in raw_weights:
        w = Decimal(raw_w)
        if w <= Decimal("0"):
            has_non_positive = True
        aggregated[promo_key] = aggregated.get(promo_key, Decimal("0")) + w

    keys = list(aggregated.keys())
    if len(keys) == 1:
        return [(keys[0], _ONE_WEIGHT)]

    if has_non_positive:
        weights_in = [Decimal("1") for _ in keys]
    else:
        weights_in = [aggregated[k] for k in keys]

    total = sum(weights_in)
    if total <= Decimal("0"):
        weights_in = [Decimal("1") for _ in keys]
        total = Decimal(len(keys))

    allocated: list[Decimal] = []
    running = Decimal("0.0000")
    for raw_w in weights_in[:-1]:
        scaled = (raw_w / total).quantize(_QUANT_4, rounding=ROUND_DOWN)
        clamped = max(_MIN_WEIGHT, scaled)
        allocated.append(clamped)
        running += clamped

    last_w = _ONE_WEIGHT - running
    if last_w <= Decimal("0.0000"):
        excess = _MIN_WEIGHT - last_w
        for idx in sorted(range(len(allocated)), key=lambda i: allocated[i], reverse=True):
            reducible = allocated[idx] - _MIN_WEIGHT
            if reducible <= Decimal("0.0000"):
                continue
            delta = min(excess, reducible)
            allocated[idx] -= delta
            excess -= delta
            if excess == Decimal("0.0000"):
                break
        last_w = _ONE_WEIGHT - sum(allocated)

    allocated.append(last_w)
    return list(zip(keys, allocated, strict=True))


def _allocate_freight(
    freight_vnd: Decimal,
    line_grosses: list[Decimal],
) -> list[Decimal]:
    """Allocate order-level VND freight proportionally by line gross amount with exact sum."""
    n = len(line_grosses)
    if n == 0:
        return []
    if freight_vnd <= Decimal("0.00"):
        return [Decimal("0.00")] * n

    total_gross = sum(line_grosses)
    if total_gross <= Decimal("0.00"):
        result = [Decimal("0.00")] * n
        result[-1] = freight_vnd
        return result

    allocations: list[Decimal] = []
    allocated_so_far = Decimal("0.00")
    for gross in line_grosses[:-1]:
        remaining = freight_vnd - allocated_so_far
        share = (freight_vnd * gross / total_gross).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
        alloc = min(max(Decimal("0.00"), share), remaining)
        allocations.append(alloc)
        allocated_so_far += alloc
    allocations.append(freight_vnd - allocated_so_far)
    return allocations


def load_fact_sales(dw_conn: psycopg.Connection, run_id: int) -> tuple[int, int]:
    """Step 06_load_fact_sales: lookup SCD2/FX keys, compute VND measures, and load fact_sales."""
    step_id = log_step_start(dw_conn, run_id, "06_load_fact_sales", "DW_TRANSFORM_LOAD", "LOOKUP")

    valid_time_keys = {
        int(r[0])
        for r in dw_conn.execute("SELECT time_key FROM dw.dim_time WHERE time_key > 0").fetchall()
    }
    chan_map = {
        str(code).strip().upper(): int(ckey)
        for ckey, code in dw_conn.execute("SELECT channel_key, channel_code FROM dw.dim_channel").fetchall()
    }
    emp_map = {
        int(eid): int(ekey)
        for ekey, eid in dw_conn.execute("SELECT employee_key, employee_id FROM dw.dim_employee").fetchall()
    }
    geo_map = {
        (
            str(city).strip().casefold(),
            str(prov).strip().casefold(),
            str(country).strip().casefold(),
        ): int(ckey)
        for ckey, city, prov, country in dw_conn.execute(
            "SELECT city_key, city_name, province_name, country_name FROM dw.dim_geography WHERE city_key > 0"
        ).fetchall()
    }

    cust_versions: dict[int, list[tuple[int, datetime, datetime, bool]]] = {}
    for cid, ckey, eff_from, eff_to, is_curr in dw_conn.execute(
        """
        SELECT customer_id, customer_key, effective_from, effective_to, is_current
        FROM dw.dim_customer
        ORDER BY customer_id, effective_from ASC, version_num ASC
        """
    ).fetchall():
        cust_versions.setdefault(int(cid), []).append(
            (int(ckey), eff_from, eff_to, bool(is_curr))
        )

    prod_versions: dict[int, list[tuple[int, Decimal, datetime, datetime, bool]]] = {}
    for pid, pkey, unit_cost, eff_from, eff_to, is_curr in dw_conn.execute(
        """
        SELECT product_id, product_key, unit_cost_vnd, effective_from, effective_to, is_current
        FROM dw.dim_product
        ORDER BY product_id, effective_from ASC, version_num ASC
        """
    ).fetchall():
        prod_versions.setdefault(int(pid), []).append(
            (int(pkey), Decimal(unit_cost), eff_from, eff_to, bool(is_curr))
        )

    fx_map = {
        (r_date, str(curr).strip().upper()): Decimal(rate)
        for r_date, curr, rate in dw_conn.execute(
            """
            SELECT rate_date, currency_code, rate_to_vnd
            FROM stg.stg_exchange_rates
            WHERE batch_run_id = %s
            """,
            (run_id,),
        ).fetchall()
    }

    staged_orders = dw_conn.execute(
        """
        SELECT order_id, order_no, customer_id, employee_id, channel_code,
               order_date, ship_date, status, currency_code,
               shipping_city, shipping_province, shipping_country,
               freight_amount_orig
        FROM stg.stg_orders
        WHERE batch_run_id = %s
        ORDER BY order_id
        """,
        (run_id,),
    ).fetchall()

    items_by_order: dict[int, list[tuple[int, int, int, Decimal, Decimal]]] = {}
    staged_items = dw_conn.execute(
        """
        SELECT order_id, line_no, product_id, quantity, unit_price_orig, discount_rate
        FROM stg.stg_order_items
        WHERE batch_run_id = %s
        ORDER BY order_id, line_no
        """,
        (run_id,),
    ).fetchall()
    for oid, line_no, pid, qty, unit_price_orig, disc_rate in staged_items:
        items_by_order.setdefault(int(oid), []).append(
            (
                int(line_no),
                int(pid),
                int(qty),
                Decimal(unit_price_orig),
                Decimal(disc_rate),
            )
        )

    loaded = 0
    rejected = 0
    cancelled_skipped = 0
    rows_to_insert: list[tuple[Any, ...]] = []

    for (
        order_id_raw,
        order_no_raw,
        cust_id_raw,
        emp_id_raw,
        chan_raw,
        order_dt_raw,
        ship_dt_raw,
        status_raw,
        curr_raw,
        ship_city_raw,
        ship_prov_raw,
        ship_country_raw,
        freight_orig_raw,
    ) in staged_orders:
        order_id = int(order_id_raw)
        order_no = str(order_no_raw).strip()
        status = str(status_raw or "").strip().upper()
        if status == "CANCELLED":
            cancelled_skipped += 1
            continue

        order_ts_utc = _normalize_utc(order_dt_raw)
        order_day = order_ts_utc.date()
        order_date_key = int(order_ts_utc.strftime("%Y%m%d"))
        curr = str(curr_raw or "").strip().upper()
        chan_code = str(chan_raw or "").strip().upper()
        ship_city = str(ship_city_raw or "").strip()
        ship_prov = str(ship_prov_raw or "").strip()
        ship_country = str(ship_country_raw or "").strip()

        raw_order_payload = {
            "order_id": order_id,
            "order_no": order_no,
            "customer_id": cust_id_raw,
            "employee_id": emp_id_raw,
            "channel_code": chan_raw,
            "order_date": order_dt_raw,
            "ship_date": ship_dt_raw,
            "status": status_raw,
            "currency_code": curr,
            "shipping_city": ship_city_raw,
            "shipping_province": ship_prov_raw,
            "shipping_country": ship_country_raw,
        }

        if order_date_key not in valid_time_keys:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_orders",
                natural_key=order_no,
                error_code="TIME_NOT_FOUND",
                error_message=f"Order date key {order_date_key} missing from dw.dim_time",
                raw_payload=raw_order_payload,
            )
            rejected += 1
            continue

        if ship_dt_raw is None:
            ship_date_key = 0
        else:
            ship_date_key = int(_normalize_utc(ship_dt_raw).strftime("%Y%m%d"))
            if ship_date_key not in valid_time_keys:
                record_error(
                    dw_conn,
                    run_id,
                    source_name="stg_orders",
                    natural_key=order_no,
                    error_code="TIME_NOT_FOUND",
                    error_message=f"Ship date key {ship_date_key} missing from dw.dim_time",
                    raw_payload=raw_order_payload,
                )
                rejected += 1
                continue

        if curr == "VND":
            rate_to_vnd = fx_map.get((order_day, "VND"), _ONE_WEIGHT)
        else:
            fx_rate = fx_map.get((order_day, curr))
            if fx_rate is None:
                record_error(
                    dw_conn,
                    run_id,
                    source_name="stg_orders",
                    natural_key=order_no,
                    error_code="FX_RATE_NOT_FOUND",
                    error_message=f"Missing FX rate for ({order_day.isoformat()}, {curr})",
                    raw_payload=raw_order_payload,
                )
                rejected += 1
                continue
            rate_to_vnd = fx_rate

        cust_entry = _lookup_scd2_version(cust_versions.get(int(cust_id_raw), []), order_ts_utc)
        if cust_entry is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_orders",
                natural_key=order_no,
                error_code="CUSTOMER_NOT_FOUND",
                error_message=f"Customer id={cust_id_raw} not found in dw.dim_customer",
                raw_payload=raw_order_payload,
            )
            rejected += 1
            continue
        customer_key = cust_entry[0]

        employee_key = emp_map.get(int(emp_id_raw))
        if employee_key is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_orders",
                natural_key=order_no,
                error_code="EMPLOYEE_NOT_FOUND",
                error_message=f"Employee id={emp_id_raw} not found in dw.dim_employee",
                raw_payload=raw_order_payload,
            )
            rejected += 1
            continue

        channel_key = chan_map.get(chan_code)
        if channel_key is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_orders",
                natural_key=order_no,
                error_code="CHANNEL_NOT_FOUND",
                error_message=f"Channel code {chan_code!r} not found in dw.dim_channel",
                raw_payload=raw_order_payload,
            )
            rejected += 1
            continue

        shipping_city_key = geo_map.get(
            (ship_city.casefold(), ship_prov.casefold(), ship_country.casefold())
        )
        if shipping_city_key is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_orders",
                natural_key=order_no,
                error_code="SHIPPING_GEO_NOT_FOUND",
                error_message=(
                    f"Shipping geography not found for ({ship_city!r}, {ship_prov!r}, {ship_country!r})"
                ),
                raw_payload=raw_order_payload,
            )
            rejected += 1
            continue

        valid_lines: list[tuple[Any, ...]] = []
        line_grosses: list[Decimal] = []

        for line_no, pid, qty, unit_price_orig, disc_rate in items_by_order.get(order_id, []):
            item_nat_key = f"{order_no}#{line_no}"
            item_payload = {
                "order_id": order_id,
                "order_no": order_no,
                "line_no": line_no,
                "product_id": pid,
                "quantity": qty,
                "unit_price_orig": unit_price_orig,
                "discount_rate": disc_rate,
            }
            if qty <= 0 or unit_price_orig < Decimal("0") or not (Decimal("0") <= disc_rate <= Decimal("1")):
                record_error(
                    dw_conn,
                    run_id,
                    source_name="stg_order_items",
                    natural_key=item_nat_key,
                    error_code="INVALID_ORDER_ITEM",
                    error_message="Order item failed quantity, unit price, or discount range validation",
                    raw_payload=item_payload,
                )
                rejected += 1
                continue

            prod_entry = _lookup_scd2_version(prod_versions.get(pid, []), order_ts_utc)
            if prod_entry is None:
                record_error(
                    dw_conn,
                    run_id,
                    source_name="stg_order_items",
                    natural_key=item_nat_key,
                    error_code="PRODUCT_NOT_FOUND",
                    error_message=f"Product id={pid} not found in dw.dim_product",
                    raw_payload=item_payload,
                )
                rejected += 1
                continue

            product_key, unit_cost_vnd = prod_entry[0], prod_entry[1]
            unit_price_vnd = (unit_price_orig * rate_to_vnd).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
            gross_amount_vnd = (unit_price_vnd * qty).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
            discount_amount_vnd = (gross_amount_vnd * disc_rate).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
            net_sales_vnd = gross_amount_vnd - discount_amount_vnd
            cogs_vnd = (unit_cost_vnd * qty).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
            gross_profit_vnd = net_sales_vnd - cogs_vnd

            line_grosses.append(gross_amount_vnd)
            valid_lines.append(
                (
                    order_date_key,
                    ship_date_key,
                    customer_key,
                    product_key,
                    employee_key,
                    shipping_city_key,
                    channel_key,
                    order_no,
                    line_no,
                    curr,
                    qty,
                    unit_price_vnd,
                    rate_to_vnd,
                    disc_rate,
                    gross_amount_vnd,
                    discount_amount_vnd,
                    net_sales_vnd,
                    cogs_vnd,
                    gross_profit_vnd,
                )
            )

        if not valid_lines:
            continue

        freight_vnd = (Decimal(freight_orig_raw) * rate_to_vnd).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
        freight_allocs = _allocate_freight(freight_vnd, line_grosses)
        for line_tuple, freight_alloc in zip(valid_lines, freight_allocs, strict=True):
            rows_to_insert.append((*line_tuple, freight_alloc, run_id))

    if rows_to_insert:
        with dw_conn.cursor() as cur:
            for rec in rows_to_insert:
                inserted = cur.execute(
                    """
                    INSERT INTO dw.fact_sales (
                        order_date_key, ship_date_key, customer_key, product_key,
                        employee_key, shipping_city_key, channel_key,
                        order_no, order_line_no, currency_code,
                        quantity, unit_price_vnd, exchange_rate_to_vnd, discount_rate,
                        gross_amount_vnd, discount_amount_vnd, net_sales_vnd,
                        cogs_vnd, gross_profit_vnd, freight_allocated_vnd, etl_batch_id
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (order_no, order_line_no, order_date_key) DO NOTHING
                    RETURNING sales_fact_key
                    """,
                    rec,
                ).fetchone()
                if inserted is not None:
                    loaded += 1

    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=len(staged_items),
        output_rows=loaded,
        rejected_rows=rejected,
        detail_json={
            "orders_staged": len(staged_orders),
            "cancelled_skipped": cancelled_skipped,
            "loaded": loaded,
            "rejected": rejected,
        },
    )
    return loaded, rejected


def load_bridge_promotions(dw_conn: psycopg.Connection, run_id: int) -> int:
    """Step 07_load_bridge_promotions: normalize multi-promo weights and fill zero-promo fallback."""
    step_id = log_step_start(
        dw_conn, run_id, "07_load_bridge_promotions", "DW_TRANSFORM_LOAD", "LOOKUP"
    )

    promo_map = {
        int(pid): int(pkey)
        for pid, pkey in dw_conn.execute(
            "SELECT promotion_id, promotion_key FROM dw.dim_promotion WHERE promotion_key > 0"
        ).fetchall()
    }

    fact_lines = dw_conn.execute(
        """
        SELECT f.sales_fact_key, f.order_date_key, o.order_id, f.order_line_no, o.order_no
        FROM dw.fact_sales f
        JOIN stg.stg_orders o ON o.order_no = f.order_no
        WHERE o.batch_run_id = %s AND UPPER(TRIM(o.status)) <> 'CANCELLED'
        ORDER BY o.order_id, f.order_line_no
        """,
        (run_id,),
    ).fetchall()

    raw_promos_by_line: dict[tuple[int, int], list[tuple[int, Decimal]]] = {}
    for oid, line_no, promo_id, alloc_weight in dw_conn.execute(
        """
        SELECT order_id, line_no, promotion_id, allocation_weight
        FROM stg.stg_order_promotions
        WHERE batch_run_id = %s
        ORDER BY order_id, line_no, promotion_id
        """,
        (run_id,),
    ).fetchall():
        raw_promos_by_line.setdefault((int(oid), int(line_no)), []).append(
            (int(promo_id), Decimal(alloc_weight))
        )

    rejected = 0
    bridge_upserts: list[tuple[int, int, int, Decimal]] = []

    for sales_fact_key, order_date_key, order_id, line_no, order_no in fact_lines:
        sf_key = int(sales_fact_key)
        od_key = int(order_date_key)
        oid = int(order_id)
        ln = int(line_no)

        valid_promos: list[tuple[int, Decimal]] = []
        for promo_id, alloc_weight in raw_promos_by_line.get((oid, ln), []):
            pkey = promo_map.get(promo_id)
            if pkey is None:
                record_error(
                    dw_conn,
                    run_id,
                    source_name="stg_order_promotions",
                    natural_key=f"{order_no}#{ln}|{promo_id}",
                    error_code="PROMOTION_NOT_FOUND",
                    error_message=f"Promotion id={promo_id} not found in dw.dim_promotion",
                    raw_payload={
                        "order_id": oid,
                        "order_no": order_no,
                        "line_no": ln,
                        "promotion_id": promo_id,
                        "allocation_weight": alloc_weight,
                    },
                )
                rejected += 1
                continue
            valid_promos.append((pkey, alloc_weight))

        target_rows = (
            normalize_promotion_weights(valid_promos)
            if valid_promos
            else [(0, _ONE_WEIGHT)]
        )
        target_pkeys = [pk for pk, _ in target_rows]
        dw_conn.execute(
            """
            DELETE FROM dw.bridge_order_promotion
            WHERE sales_fact_key = %s
              AND order_date_key = %s
              AND NOT (promotion_key = ANY(%s))
            """,
            (sf_key, od_key, target_pkeys),
        )
        for pkey, weight in target_rows:
            bridge_upserts.append((sf_key, od_key, pkey, weight))

    if bridge_upserts:
        with dw_conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO dw.bridge_order_promotion (
                    sales_fact_key, order_date_key, promotion_key, weight_factor
                ) VALUES (%s, %s, %s, %s)
                ON CONFLICT (sales_fact_key, order_date_key, promotion_key) DO UPDATE SET
                    weight_factor = EXCLUDED.weight_factor
                """,
                bridge_upserts,
            )

    bridge_rows_written = len(bridge_upserts)
    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=len(fact_lines),
        output_rows=bridge_rows_written,
        rejected_rows=rejected,
        detail_json={
            "fact_lines": len(fact_lines),
            "bridge_rows_written": bridge_rows_written,
            "rejected": rejected,
        },
    )
    return bridge_rows_written


def load_fact_inventory(dw_conn: psycopg.Connection, run_id: int) -> int:
    """Step 08_load_fact_inventory: validate, deduplicate, value, and upsert inventory snapshots."""
    step_id = log_step_start(
        dw_conn, run_id, "08_load_fact_inventory", "DW_TRANSFORM_LOAD", "LOOKUP"
    )

    valid_time_keys = {
        int(r[0])
        for r in dw_conn.execute("SELECT time_key FROM dw.dim_time WHERE time_key > 0").fetchall()
    }
    wh_map = {
        str(code).strip().upper(): int(wkey)
        for wkey, code in dw_conn.execute(
            "SELECT warehouse_key, warehouse_code FROM dw.dim_warehouse"
        ).fetchall()
    }
    prod_map = {
        str(sku).strip().upper(): (int(pkey), int(pid), Decimal(unit_cost))
        for pkey, pid, sku, unit_cost in dw_conn.execute(
            "SELECT product_key, product_id, sku, unit_cost_vnd FROM dw.dim_product WHERE is_current = TRUE"
        ).fetchall()
    }

    staged = dw_conn.execute(
        """
        SELECT snapshot_date, warehouse_code, sku,
               quantity_on_hand, quantity_reserved, units_received, units_sold_day
        FROM stg.stg_warehouse_stock
        WHERE batch_run_id = %s
        """,
        (run_id,),
    ).fetchall()

    deduped: dict[tuple[int, int, int], tuple[int, int, int, int, int, Decimal, int, int, int]] = {}
    stale_purges: dict[tuple[int, int, int], int] = {}
    rejected = 0

    for snap_date, wh_raw, sku_raw, q_on_hand, q_res, u_rec, u_sold in staged:
        wh_code = str(wh_raw or "").strip().upper()
        sku = str(sku_raw or "").strip().upper()
        nat_key = f"{snap_date}|{wh_code or '<blank>'}|{sku or '<blank>'}"
        raw_payload = {
            "snapshot_date": snap_date,
            "warehouse_code": wh_raw,
            "sku": sku_raw,
            "quantity_on_hand": q_on_hand,
            "quantity_reserved": q_res,
            "units_received": u_rec,
            "units_sold_day": u_sold,
        }

        if snap_date is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_warehouse_stock",
                natural_key=nat_key,
                error_code="TIME_NOT_FOUND",
                error_message="Missing snapshot_date",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        snap_date_key = int(snap_date.strftime("%Y%m%d"))
        if snap_date_key not in valid_time_keys:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_warehouse_stock",
                natural_key=nat_key,
                error_code="TIME_NOT_FOUND",
                error_message=f"Snapshot date key {snap_date_key} not found in dw.dim_time",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        wh_key = wh_map.get(wh_code)
        if wh_key is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_warehouse_stock",
                natural_key=nat_key,
                error_code="WAREHOUSE_NOT_FOUND",
                error_message=f"Warehouse code {wh_code!r} not found in dw.dim_warehouse",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        prod_info = prod_map.get(sku)
        if prod_info is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_warehouse_stock",
                natural_key=nat_key,
                error_code="PRODUCT_NOT_FOUND",
                error_message=f"Current SKU {sku!r} not found in dw.dim_product",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        if any(int(v) < 0 for v in (q_on_hand, q_res, u_rec, u_sold)):
            record_error(
                dw_conn,
                run_id,
                source_name="stg_warehouse_stock",
                natural_key=nat_key,
                error_code="INVALID_STOCK_ROW",
                error_message="Inventory quantities must be non-negative",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        product_key, product_id, unit_cost_vnd = prod_info
        qty_hand = int(q_on_hand)
        inv_value = (Decimal(qty_hand) * unit_cost_vnd).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
        stale_purges[(snap_date_key, wh_key, product_id)] = product_key
        deduped[(snap_date_key, product_key, wh_key)] = (
            snap_date_key,
            product_key,
            wh_key,
            qty_hand,
            int(q_res),
            inv_value,
            int(u_rec),
            int(u_sold),
            run_id,
        )

    if stale_purges:
        with dw_conn.cursor() as cur:
            cur.executemany(
                """
                DELETE FROM dw.fact_inventory_snapshot inv
                USING dw.dim_product p
                WHERE inv.product_key = p.product_key
                  AND inv.snapshot_date_key = %s
                  AND inv.warehouse_key = %s
                  AND p.product_id = %s
                  AND inv.product_key <> %s
                """,
                [(sd_key, wh_k, p_id, new_pk) for (sd_key, wh_k, p_id), new_pk in stale_purges.items()],
            )

    upsert_rows = list(deduped.values())
    if upsert_rows:
        with dw_conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO dw.fact_inventory_snapshot (
                    snapshot_date_key, product_key, warehouse_key,
                    quantity_on_hand, quantity_reserved, inventory_value_vnd,
                    units_received, units_sold_day, etl_batch_id
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (snapshot_date_key, product_key, warehouse_key) DO UPDATE SET
                    quantity_on_hand = EXCLUDED.quantity_on_hand,
                    quantity_reserved = EXCLUDED.quantity_reserved,
                    inventory_value_vnd = EXCLUDED.inventory_value_vnd,
                    units_received = EXCLUDED.units_received,
                    units_sold_day = EXCLUDED.units_sold_day,
                    etl_batch_id = EXCLUDED.etl_batch_id
                """,
                upsert_rows,
            )

    loaded = len(upsert_rows)
    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=len(staged),
        output_rows=loaded,
        rejected_rows=rejected,
        detail_json={"loaded": loaded, "rejected": rejected},
    )
    return loaded


def refresh_marts(dw_conn: psycopg.Connection, run_id: int) -> None:
    """Step 09_refresh_marts: refresh all 3 mart materialized views CONCURRENTLY when populated."""
    step_id = log_step_start(dw_conn, run_id, "09_refresh_marts", "MART_REFRESH", "MV_REFRESH")

    populated_map = {
        str(name): bool(is_pop)
        for name, is_pop in dw_conn.execute(
            "SELECT matviewname, ispopulated FROM pg_matviews WHERE schemaname = 'mart'"
        ).fetchall()
    }

    mv_stats: dict[str, dict[str, int]] = {}
    for mv in MV_TARGETS:
        schema_name, view_name = mv.split(".", 1)
        is_pop = populated_map.get(view_name, False)
        t0 = time.perf_counter()
        if is_pop:
            stmt = sql.SQL("REFRESH MATERIALIZED VIEW CONCURRENTLY {}.{}").format(
                sql.Identifier(schema_name),
                sql.Identifier(view_name),
            )
        else:
            stmt = sql.SQL("REFRESH MATERIALIZED VIEW {}.{}").format(
                sql.Identifier(schema_name),
                sql.Identifier(view_name),
            )
        dw_conn.execute(stmt)
        duration_ms = int(round((time.perf_counter() - t0) * 1000))
        row_count = int(
            dw_conn.execute(
                sql.SQL("SELECT COUNT(*) FROM {}.{}").format(
                    sql.Identifier(schema_name),
                    sql.Identifier(view_name),
                )
            ).fetchone()[0]
        )
        mv_stats[mv] = {"duration_ms": duration_ms, "rows": row_count}

    log_step_end(
        dw_conn,
        step_id,
        status="SUCCESS",
        input_rows=len(MV_TARGETS),
        output_rows=len(MV_TARGETS),
        rejected_rows=0,
        detail_json={"views": mv_stats},
    )
