"""Bulk Data Warehouse seeder using PostgreSQL COPY FROM STDIN."""

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_DOWN
import hashlib
import json
import math
from pathlib import Path
import random
import time

import psycopg

from app.config import get_settings
from app.db import close_pools, get_dw_pool, get_oltp_pool
from scripts.seed_oltp import seed_oltp_database

BASELINE_EFFECTIVE_FROM = datetime(2023, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
EFFECTIVE_TO_MAX = datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

CHANNELS: tuple[tuple[str, str, str], ...] = (
    ("WEB", "Web Storefront", "ONLINE"),
    ("MOBILE", "Mobile App", "ONLINE"),
    ("B2B_PORTAL", "B2B Enterprise Portal", "DIRECT_ENTERPRISE"),
    ("POS", "Retail Store POS", "OFFLINE"),
)

DAY_NAMES: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

MONTH_NAMES: tuple[str, ...] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def compute_product_row_hash(
    list_price_vnd: Decimal,
    unit_cost_vnd: Decimal,
    subcategory_key: int,
    supplier_key: int,
) -> str:
    """Compute canonical SHA-256 SCD2 hash for dw.dim_product."""
    payload = "|".join(
        (
            f"{Decimal(list_price_vnd):.2f}",
            f"{Decimal(unit_cost_vnd):.2f}",
            str(subcategory_key),
            str(supplier_key),
        )
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_customer_row_hash(
    customer_type: str,
    age_group: str | None,
    profession: str | None,
    industry: str | None,
    company_size: str | None,
    customer_segment: str,
    loyalty_tier: str,
    city_key: int,
) -> str:
    """Compute canonical SHA-256 SCD2 hash for dw.dim_customer."""
    payload = "|".join(
        (
            customer_type,
            age_group or "",
            profession or "",
            industry or "",
            company_size or "",
            customer_segment,
            loyalty_tier,
            str(city_key),
        )
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def populate_dim_time(
    start_date: date = date(2023, 1, 1),
    end_date: date = date(2026, 12, 31),
) -> int:
    """Idempotently populate dw.dim_time with Calendar + Fiscal (Apr 1) hierarchies."""
    if end_date < start_date:
        raise ValueError("end_date must be >= start_date")

    rows: list[tuple[object, ...]] = []
    total_days = (end_date - start_date).days + 1
    for offset in range(total_days):
        d = start_date + timedelta(days=offset)
        time_key = int(d.strftime("%Y%m%d"))
        day_of_week = d.isoweekday()
        day_name = DAY_NAMES[d.weekday()]
        day_of_month = d.day
        day_of_year = d.timetuple().tm_yday
        week_of_year = d.isocalendar().week
        calendar_month = d.month
        month_name = MONTH_NAMES[d.month - 1]
        calendar_quarter = (d.month - 1) // 3 + 1
        calendar_semester = 1 if d.month <= 6 else 2
        calendar_year = d.year
        is_weekend = day_of_week >= 6

        fiscal_month = ((d.month - 4) % 12) + 1
        fiscal_quarter = (fiscal_month - 1) // 3 + 1
        fiscal_year = d.year if d.month >= 4 else d.year - 1

        rows.append(
            (
                time_key,
                d,
                day_of_week,
                day_name,
                day_of_month,
                day_of_year,
                week_of_year,
                calendar_month,
                month_name,
                calendar_quarter,
                calendar_semester,
                calendar_year,
                is_weekend,
                fiscal_month,
                fiscal_quarter,
                fiscal_year,
            )
        )

    with get_dw_pool().connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO dw.dim_time (
                        time_key, full_date, day_of_week, day_name, day_of_month, day_of_year,
                        week_of_year, calendar_month, month_name, calendar_quarter, calendar_semester,
                        calendar_year, is_weekend, fiscal_month, fiscal_quarter, fiscal_year
                    ) VALUES (
                        0, NULL, 0, 'Unknown', 0, 0,
                        0, 0, 'Unknown', 0, 0,
                        0, FALSE, 0, 0, 0
                    ) ON CONFLICT (time_key) DO NOTHING
                    """
                )
                cur.executemany(
                    """
                    INSERT INTO dw.dim_time (
                        time_key, full_date, day_of_week, day_name, day_of_month, day_of_year,
                        week_of_year, calendar_month, month_name, calendar_quarter, calendar_semester,
                        calendar_year, is_weekend, fiscal_month, fiscal_quarter, fiscal_year
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (time_key) DO NOTHING
                    """,
                    rows,
                )
                row = cur.execute(
                    "SELECT COUNT(*) FROM dw.dim_time WHERE time_key > 0"
                ).fetchone()
    return int(row[0]) if row is not None else 0


def populate_dim_channel() -> int:
    """Idempotently populate dw.dim_channel."""
    with get_dw_pool().connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO dw.dim_channel (channel_code, channel_name, channel_group)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (channel_code) DO UPDATE SET
                        channel_name = EXCLUDED.channel_name,
                        channel_group = EXCLUDED.channel_group
                    """,
                    CHANNELS,
                )
                row = cur.execute("SELECT COUNT(*) FROM dw.dim_channel").fetchone()
    return int(row[0]) if row is not None else 0


def _split_territory_weights(city_keys: list[int]) -> list[tuple[int, bool, Decimal]]:
    """Assign rounded weights summing to exactly 1.0000 across an employee's cities."""
    count = len(city_keys)
    base_weight = (Decimal("1.0000") / Decimal(count)).quantize(
        Decimal("0.0001"), rounding=ROUND_DOWN
    )
    last_weight = Decimal("1.0000") - base_weight * (count - 1)
    result: list[tuple[int, bool, Decimal]] = []
    for idx, city_key in enumerate(city_keys):
        weight = last_weight if idx == count - 1 else base_weight
        result.append((city_key, idx == 0, weight))
    return result


def populate_dw_dimensions(external_dir: Path | None = None) -> dict[str, int]:
    """Ensure OLTP seed and idempotently load all DW dimension and bridge tables."""
    seed_oltp_database()
    populate_dim_time()
    populate_dim_channel()

    ext_dir = external_dir or get_settings().external_data_dir
    geo_path = ext_dir / "geo_regions.csv"
    with geo_path.open("r", encoding="utf-8", newline="") as f:
        geo_rows = [
            (
                row["city_name"],
                row["province_name"],
                row["region_name"],
                row["region_code"],
                row["country_name"],
                int(row["population"]),
            )
            for row in csv.DictReader(f)
        ]

    with get_oltp_pool().connection() as oltp_conn:
        categories = oltp_conn.execute(
            "SELECT id, name, description FROM public.categories ORDER BY id"
        ).fetchall()
        subcategories = oltp_conn.execute(
            "SELECT id, category_id, name FROM public.subcategories ORDER BY id"
        ).fetchall()
        suppliers = oltp_conn.execute(
            "SELECT id, name, origin_country, origin_region FROM public.suppliers ORDER BY id"
        ).fetchall()
        products = oltp_conn.execute(
            """
            SELECT id, sku, name, brand, subcategory_id, supplier_id,
                   list_price_vnd, unit_cost_vnd, is_discontinued
            FROM public.products
            ORDER BY id
            """
        ).fetchall()
        customers = oltp_conn.execute(
            """
            SELECT id, customer_code, full_name, email, phone, customer_type,
                   age_group, profession, industry, company_size,
                   customer_segment, loyalty_tier,
                   city_name, province_name, country_name
            FROM public.customers
            ORDER BY id
            """
        ).fetchall()
        employees = oltp_conn.execute(
            """
            SELECT id, employee_code, full_name, role_title, manager_id,
                   hire_date, assigned_cities
            FROM public.employees
            ORDER BY id
            """
        ).fetchall()
        warehouses = oltp_conn.execute(
            """
            SELECT id, warehouse_code, name, city_name, province_name,
                   country_name, capacity_units
            FROM public.warehouses
            ORDER BY id
            """
        ).fetchall()
        promotions = oltp_conn.execute(
            """
            SELECT id, promo_code, promo_name, promo_type, discount_pct
            FROM public.promotions
            ORDER BY id
            """
        ).fetchall()

    with get_dw_pool().connection() as dw_conn:
        with dw_conn.transaction():
            with dw_conn.cursor() as cur:
                # 1. Geography (preserve Unknown key = 0)
                cur.execute(
                    """
                    INSERT INTO dw.dim_geography (
                        city_key, city_name, province_name, region_name,
                        region_code, country_name, population
                    ) VALUES (0, 'Unknown', 'Unknown', 'Unknown', 'UNK', 'Unknown', 0)
                    ON CONFLICT (city_key) DO NOTHING
                    """
                )
                cur.execute(
                    """
                    SELECT setval(
                        pg_get_serial_sequence('dw.dim_geography', 'city_key'),
                        GREATEST((SELECT COALESCE(MAX(city_key), 0) FROM dw.dim_geography) + 1, 1),
                        FALSE
                    )
                    """
                )
                cur.executemany(
                    """
                    INSERT INTO dw.dim_geography (
                        city_name, province_name, region_name, region_code, country_name, population
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (city_name, province_name, country_name) DO UPDATE SET
                        region_name = EXCLUDED.region_name,
                        region_code = EXCLUDED.region_code,
                        population = EXCLUDED.population
                    """,
                    geo_rows,
                )

                geo_by_triple: dict[tuple[str, str, str], int] = {}
                geo_by_city: dict[str, int] = {}
                for city_key, city_name, province_name, country_name in cur.execute(
                    """
                    SELECT city_key, city_name, province_name, country_name
                    FROM dw.dim_geography
                    WHERE city_key > 0
                    """
                ).fetchall():
                    geo_by_triple[(city_name, province_name, country_name)] = int(city_key)
                    geo_by_city[city_name] = int(city_key)

                # 2. Category, Subcategory, Supplier
                cur.executemany(
                    """
                    INSERT INTO dw.dim_category (category_id, category_name, description)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (category_id) DO UPDATE SET
                        category_name = EXCLUDED.category_name,
                        description = EXCLUDED.description
                    """,
                    categories,
                )
                cat_map = {
                    int(cid): int(ckey)
                    for cid, ckey in cur.execute(
                        "SELECT category_id, category_key FROM dw.dim_category"
                    ).fetchall()
                }

                cur.executemany(
                    """
                    INSERT INTO dw.dim_subcategory (subcategory_id, subcategory_name, category_key)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (subcategory_id) DO UPDATE SET
                        subcategory_name = EXCLUDED.subcategory_name,
                        category_key = EXCLUDED.category_key
                    """,
                    [(sid, sname, cat_map[int(cid)]) for sid, cid, sname in subcategories],
                )
                subcat_map = {
                    int(sid): int(skey)
                    for sid, skey in cur.execute(
                        "SELECT subcategory_id, subcategory_key FROM dw.dim_subcategory"
                    ).fetchall()
                }

                cur.executemany(
                    """
                    INSERT INTO dw.dim_supplier (
                        supplier_id, supplier_name, origin_country, origin_region
                    ) VALUES (%s, %s, %s, %s)
                    ON CONFLICT (supplier_id) DO UPDATE SET
                        supplier_name = EXCLUDED.supplier_name,
                        origin_country = EXCLUDED.origin_country,
                        origin_region = EXCLUDED.origin_region
                    """,
                    suppliers,
                )
                supp_map = {
                    int(sid): int(skey)
                    for sid, skey in cur.execute(
                        "SELECT supplier_id, supplier_key FROM dw.dim_supplier"
                    ).fetchall()
                }

                # 3. SCD2 Baseline: dim_product
                existing_prod_ids = {
                    int(r[0])
                    for r in cur.execute(
                        "SELECT product_id FROM dw.dim_product WHERE is_current = TRUE"
                    ).fetchall()
                }
                new_products: list[tuple[object, ...]] = []
                for (
                    prod_id,
                    sku,
                    prod_name,
                    brand,
                    subcat_id,
                    supp_id,
                    list_price,
                    unit_cost,
                    is_disc,
                ) in products:
                    if int(prod_id) in existing_prod_ids:
                        continue
                    subcat_key = subcat_map[int(subcat_id)]
                    supp_key = supp_map[int(supp_id)]
                    row_hash = compute_product_row_hash(
                        list_price, unit_cost, subcat_key, supp_key
                    )
                    new_products.append(
                        (
                            int(prod_id),
                            sku,
                            prod_name,
                            brand,
                            subcat_key,
                            supp_key,
                            list_price,
                            unit_cost,
                            is_disc,
                            BASELINE_EFFECTIVE_FROM,
                            EFFECTIVE_TO_MAX,
                            True,
                            1,
                            row_hash,
                        )
                    )
                if new_products:
                    cur.executemany(
                        """
                        INSERT INTO dw.dim_product (
                            product_id, sku, product_name, brand,
                            subcategory_key, supplier_key,
                            list_price_vnd, unit_cost_vnd, is_discontinued,
                            effective_from, effective_to, is_current, version_num, row_hash
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        new_products,
                    )

                # 4. SCD2 Baseline: dim_customer
                existing_cust_ids = {
                    int(r[0])
                    for r in cur.execute(
                        "SELECT customer_id FROM dw.dim_customer WHERE is_current = TRUE"
                    ).fetchall()
                }
                new_customers: list[tuple[object, ...]] = []
                for (
                    cust_id,
                    cust_code,
                    full_name,
                    email,
                    phone,
                    ctype,
                    age_group,
                    profession,
                    industry,
                    company_size,
                    segment,
                    tier,
                    city_name,
                    province_name,
                    country_name,
                ) in customers:
                    if int(cust_id) in existing_cust_ids:
                        continue
                    city_key = geo_by_triple.get((city_name, province_name, country_name), 0)
                    row_hash = compute_customer_row_hash(
                        ctype,
                        age_group,
                        profession,
                        industry,
                        company_size,
                        segment,
                        tier,
                        city_key,
                    )
                    new_customers.append(
                        (
                            int(cust_id),
                            cust_code,
                            full_name,
                            email,
                            phone,
                            ctype,
                            age_group,
                            profession,
                            industry,
                            company_size,
                            segment,
                            tier,
                            city_key,
                            BASELINE_EFFECTIVE_FROM,
                            EFFECTIVE_TO_MAX,
                            True,
                            1,
                            row_hash,
                        )
                    )
                if new_customers:
                    cur.executemany(
                        """
                        INSERT INTO dw.dim_customer (
                            customer_id, customer_code, full_name, email, phone,
                            customer_type, age_group, profession, industry, company_size,
                            customer_segment, loyalty_tier, city_key,
                            effective_from, effective_to, is_current, version_num, row_hash
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        new_customers,
                    )

                # 5. Employee (2-pass self-referential SCD1)
                cur.executemany(
                    """
                    INSERT INTO dw.dim_employee (
                        employee_id, employee_code, full_name, role_title, hire_date, manager_key
                    ) VALUES (%s, %s, %s, %s, %s, NULL)
                    ON CONFLICT (employee_id) DO UPDATE SET
                        employee_code = EXCLUDED.employee_code,
                        full_name = EXCLUDED.full_name,
                        role_title = EXCLUDED.role_title,
                        hire_date = EXCLUDED.hire_date
                    """,
                    [(eid, ecode, fname, rtitle, hdate) for eid, ecode, fname, rtitle, _, hdate, _ in employees],
                )
                emp_map = {
                    int(eid): int(ekey)
                    for eid, ekey in cur.execute(
                        "SELECT employee_id, employee_key FROM dw.dim_employee"
                    ).fetchall()
                }
                cur.executemany(
                    "UPDATE dw.dim_employee SET manager_key = %s WHERE employee_id = %s",
                    [
                        (emp_map[int(mgr_id)] if mgr_id is not None else None, int(eid))
                        for eid, _, _, _, mgr_id, _, _ in employees
                    ],
                )

                # 6. Bridge Employee <-> Territory
                territory_rows: list[tuple[int, int, bool, Decimal]] = []
                for eid, _, _, _, _, _, assigned_cities in employees:
                    ekey = emp_map[int(eid)]
                    unique_city_keys: list[int] = []
                    for city_name in assigned_cities:
                        ckey = geo_by_city.get(city_name)
                        if ckey is not None and ckey not in unique_city_keys:
                            unique_city_keys.append(ckey)
                    if not unique_city_keys:
                        raise ValueError(f"Employee {eid} has no mapped territory cities")
                    cur.execute(
                        "DELETE FROM dw.bridge_employee_territory WHERE employee_key = %s AND NOT (city_key = ANY(%s))",
                        (ekey, unique_city_keys),
                    )
                    for ckey, is_primary, weight in _split_territory_weights(unique_city_keys):
                        territory_rows.append((ekey, ckey, is_primary, weight))

                cur.executemany(
                    """
                    INSERT INTO dw.bridge_employee_territory (
                        employee_key, city_key, is_primary, weight_factor
                    ) VALUES (%s, %s, %s, %s)
                    ON CONFLICT (employee_key, city_key) DO UPDATE SET
                        is_primary = EXCLUDED.is_primary,
                        weight_factor = EXCLUDED.weight_factor
                    """,
                    territory_rows,
                )

                # 7. Warehouse & Promotion (preserve promotion_key = 0)
                cur.executemany(
                    """
                    INSERT INTO dw.dim_warehouse (
                        warehouse_id, warehouse_code, warehouse_name, city_key, capacity_units
                    ) VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (warehouse_id) DO UPDATE SET
                        warehouse_code = EXCLUDED.warehouse_code,
                        warehouse_name = EXCLUDED.warehouse_name,
                        city_key = EXCLUDED.city_key,
                        capacity_units = EXCLUDED.capacity_units
                    """,
                    [
                        (
                            int(wid),
                            wcode,
                            wname,
                            geo_by_triple.get((city_name, province_name, country_name), 0),
                            int(cap),
                        )
                        for wid, wcode, wname, city_name, province_name, country_name, cap in warehouses
                    ],
                )

                cur.execute(
                    """
                    INSERT INTO dw.dim_promotion (
                        promotion_key, promotion_id, promo_code, promo_name, promo_type, discount_pct
                    ) VALUES (0, 0, 'NO_PROMO', 'No Promotion Applied', 'NONE', 0.0000)
                    ON CONFLICT (promotion_key) DO NOTHING
                    """
                )
                cur.execute(
                    """
                    SELECT setval(
                        pg_get_serial_sequence('dw.dim_promotion', 'promotion_key'),
                        GREATEST((SELECT COALESCE(MAX(promotion_key), 0) FROM dw.dim_promotion) + 1, 1),
                        FALSE
                    )
                    """
                )
                cur.executemany(
                    """
                    INSERT INTO dw.dim_promotion (
                        promotion_id, promo_code, promo_name, promo_type, discount_pct
                    ) VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (promotion_id) DO UPDATE SET
                        promo_code = EXCLUDED.promo_code,
                        promo_name = EXCLUDED.promo_name,
                        promo_type = EXCLUDED.promo_type,
                        discount_pct = EXCLUDED.discount_pct
                    """,
                    promotions,
                )

                counts = {
                    "dim_time": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_time WHERE time_key > 0").fetchone()[0]
                    ),
                    "dim_channel": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_channel").fetchone()[0]
                    ),
                    "dim_geography": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_geography WHERE city_key > 0").fetchone()[0]
                    ),
                    "dim_category": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_category").fetchone()[0]
                    ),
                    "dim_subcategory": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_subcategory").fetchone()[0]
                    ),
                    "dim_supplier": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_supplier").fetchone()[0]
                    ),
                    "dim_product": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_product").fetchone()[0]
                    ),
                    "dim_customer": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_customer").fetchone()[0]
                    ),
                    "dim_employee": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_employee").fetchone()[0]
                    ),
                    "bridge_employee_territory": int(
                        cur.execute("SELECT COUNT(*) FROM dw.bridge_employee_territory").fetchone()[0]
                    ),
                    "dim_warehouse": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_warehouse").fetchone()[0]
                    ),
                    "dim_promotion": int(
                        cur.execute("SELECT COUNT(*) FROM dw.dim_promotion WHERE promotion_key > 0").fetchone()[0]
                    ),
                }

    return counts


YEAR_WEIGHTS: tuple[tuple[int, int, date, date], ...] = (
    (2023, 33000, date(2023, 1, 1), date(2023, 12, 31)),
    (2024, 37000, date(2024, 1, 1), date(2024, 12, 31)),
    (2025, 40000, date(2025, 1, 1), date(2025, 12, 31)),
    (2026, 40000, date(2026, 1, 1), date(2026, 12, 7)),
)

INVENTORY_END_DATE = date(2026, 11, 30)
INVENTORY_START_DATE = date(2023, 1, 1)

ANALYZE_TARGETS: tuple[str, ...] = (
    "dw.dim_time",
    "dw.dim_channel",
    "dw.dim_geography",
    "dw.dim_category",
    "dw.dim_subcategory",
    "dw.dim_supplier",
    "dw.dim_product",
    "dw.dim_customer",
    "dw.dim_employee",
    "dw.bridge_employee_territory",
    "dw.dim_warehouse",
    "dw.dim_promotion",
    "dw.fact_sales",
    "dw.fact_sales_2023",
    "dw.fact_sales_2024",
    "dw.fact_sales_2025",
    "dw.fact_sales_2026",
    "dw.fact_sales_default",
    "dw.bridge_order_promotion",
    "dw.fact_inventory_snapshot",
    "mart.mv_sales_monthly_category_region",
    "mart.mv_sales_customer_segment_quarter",
    "mart.mv_inventory_monthly_summary",
)

MV_TARGETS: tuple[str, ...] = (
    "mart.mv_sales_monthly_category_region",
    "mart.mv_sales_customer_segment_quarter",
    "mart.mv_inventory_monthly_summary",
)


def _allocate_year_targets(fact_sales_target: int) -> list[tuple[int, int, date, date]]:
    """Allocate per-year sales line targets summing to fact_sales_target."""
    if fact_sales_target == 150000:
        return list(YEAR_WEIGHTS)

    total_weight = sum(w for _, w, _, _ in YEAR_WEIGHTS)
    allocations: list[tuple[int, int, date, date]] = []
    allocated_sum = 0
    for idx, (year, weight, start_d, end_d) in enumerate(YEAR_WEIGHTS):
        if idx < len(YEAR_WEIGHTS) - 1:
            count = max(1, (fact_sales_target * weight) // total_weight)
            allocated_sum += count
        else:
            count = fact_sales_target - allocated_sum
        allocations.append((year, count, start_d, end_d))
    return allocations


def _build_inventory_dates(needed_dates: int) -> list[date]:
    """Build sorted unique dates <= 2026-11-30 prioritizing month-end dates."""
    month_ends: list[date] = []
    year, month = 2023, 1
    while (year, month) <= (2026, 11):
        if month == 12:
            next_month_first = date(year + 1, 1, 1)
        else:
            next_month_first = date(year, month + 1, 1)
        month_ends.append(next_month_first - timedelta(days=1))
        month += 1
        if month == 13:
            month = 1
            year += 1

    if needed_dates <= len(month_ends):
        return sorted(month_ends[:needed_dates])

    month_end_set = set(month_ends)
    total_days = (INVENTORY_END_DATE - INVENTORY_START_DATE).days + 1
    remaining_dates = [
        INVENTORY_START_DATE + timedelta(days=offset)
        for offset in range(total_days)
        if (INVENTORY_START_DATE + timedelta(days=offset)) not in month_end_set
    ]
    extra_needed = needed_dates - len(month_ends)
    if extra_needed > len(remaining_dates):
        raise ValueError(
            f"Requested {needed_dates} inventory dates exceeds maximum {len(month_ends) + len(remaining_dates)}"
        )

    chosen = list(month_ends)
    step = len(remaining_dates) / extra_needed
    for idx in range(extra_needed):
        chosen.append(remaining_dates[int(idx * step)])
    return sorted(chosen)


def _refresh_marts_and_analyze() -> None:
    """Refresh all materialized views concurrently and ANALYZE DW/mart tables."""
    with psycopg.connect(get_settings().dw_dsn, autocommit=True) as auto_conn:
        for mv in MV_TARGETS:
            auto_conn.execute(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {mv}")
        for target in ANALYZE_TARGETS:
            auto_conn.execute(f"ANALYZE {target}")


def seed_dw_bulk(
    fact_sales_target: int = 150000,
    fact_inventory_target: int = 30000,
    *,
    force: bool = False,
    external_dir: Path | None = None,
) -> dict[str, int]:
    """Idempotently bulk-seed DW dimensions, facts via COPY, refresh MVs, and ANALYZE."""
    if fact_sales_target < 4:
        raise ValueError("fact_sales_target must be >= 4")
    if fact_inventory_target < 1:
        raise ValueError("fact_inventory_target must be >= 1")

    populate_dw_dimensions(external_dir=external_dir)

    with get_dw_pool().connection() as dw_conn:
        with dw_conn.transaction():
            with dw_conn.cursor() as cur:
                bulk_sales = int(
                    cur.execute(
                        "SELECT COUNT(*) FROM dw.fact_sales WHERE order_no LIKE 'BULK-%'"
                    ).fetchone()[0]
                )
                bulk_inv = int(
                    cur.execute(
                        "SELECT COUNT(*) FROM dw.fact_inventory_snapshot WHERE etl_batch_id = 0"
                    ).fetchone()[0]
                )

                if force or bulk_sales < fact_sales_target or bulk_inv < fact_inventory_target:
                    cur.execute("DELETE FROM dw.fact_sales WHERE order_no LIKE 'BULK-%'")
                    cur.execute(
                        "DELETE FROM dw.fact_inventory_snapshot WHERE etl_batch_id = 0"
                    )

                    ext_dir = external_dir or get_settings().external_data_dir
                    fx_path = ext_dir / "exchange_rates.csv"
                    fx_lookup: dict[tuple[str, str], Decimal] = {}
                    with fx_path.open("r", encoding="utf-8", newline="") as f:
                        for row in csv.DictReader(f):
                            fx_lookup[(row["rate_date"], row["currency_code"])] = Decimal(
                                row["rate_to_vnd"]
                            )

                    customers = [
                        (int(ck), str(ctype), int(city_k))
                        for ck, ctype, city_k in cur.execute(
                            """
                            SELECT customer_key, customer_type, city_key
                            FROM dw.dim_customer
                            WHERE is_current = TRUE
                            ORDER BY customer_key
                            """
                        ).fetchall()
                    ]
                    b2b_customers = [c for c in customers if c[1] == "B2B"] or customers

                    products = [
                        (int(pk), Decimal(price), Decimal(cost))
                        for pk, price, cost in cur.execute(
                            """
                            SELECT product_key, list_price_vnd, unit_cost_vnd
                            FROM dw.dim_product
                            WHERE is_current = TRUE
                            ORDER BY product_key
                            """
                        ).fetchall()
                    ]
                    employees = [
                        int(r[0])
                        for r in cur.execute(
                            "SELECT employee_key FROM dw.dim_employee ORDER BY employee_key"
                        ).fetchall()
                    ]
                    cities = [
                        int(r[0])
                        for r in cur.execute(
                            "SELECT city_key FROM dw.dim_geography WHERE city_key > 0 ORDER BY city_key"
                        ).fetchall()
                    ]
                    channels = [
                        (int(ck), str(ccode))
                        for ck, ccode in cur.execute(
                            "SELECT channel_key, channel_code FROM dw.dim_channel ORDER BY channel_key"
                        ).fetchall()
                    ]
                    promotions = [
                        (int(pk), Decimal(dpct))
                        for pk, dpct in cur.execute(
                            """
                            SELECT promotion_key, discount_pct
                            FROM dw.dim_promotion
                            WHERE promotion_key > 0
                            ORDER BY promotion_key
                            """
                        ).fetchall()
                    ]
                    warehouses = [
                        int(r[0])
                        for r in cur.execute(
                            "SELECT warehouse_key FROM dw.dim_warehouse ORDER BY warehouse_key"
                        ).fetchall()
                    ]

                    start_fact_key = int(
                        cur.execute(
                            "SELECT COALESCE(MAX(sales_fact_key), 0) + 1 FROM dw.fact_sales"
                        ).fetchone()[0]
                    )

                    sales_rng = random.Random(20261204)
                    year_allocs = _allocate_year_targets(fact_sales_target)
                    fact_key = start_fact_key
                    order_seq = 1
                    bridge_rows: list[tuple[int, int, int, Decimal]] = []

                    with cur.copy(
                        """
                        COPY dw.fact_sales (
                            sales_fact_key, order_date_key, ship_date_key,
                            customer_key, product_key, employee_key,
                            shipping_city_key, channel_key,
                            order_no, order_line_no, currency_code,
                            quantity, unit_price_vnd, exchange_rate_to_vnd,
                            discount_rate, gross_amount_vnd, discount_amount_vnd,
                            net_sales_vnd, cogs_vnd, gross_profit_vnd,
                            freight_allocated_vnd, etl_batch_id
                        ) FROM STDIN
                        """
                    ) as copy_sales:
                        for _, year_target, start_d, end_d in year_allocs:
                            span_days = (end_d - start_d).days
                            remaining_lines = year_target
                            while remaining_lines > 0:
                                line_count = min(remaining_lines, sales_rng.randint(1, 3))
                                order_date = start_d + timedelta(
                                    days=sales_rng.randint(0, span_days)
                                )
                                order_date_iso = order_date.isoformat()
                                order_date_key = int(order_date.strftime("%Y%m%d"))
                                if order_date >= date(2026, 12, 6) or sales_rng.random() < 0.03:
                                    ship_date_key = 0
                                else:
                                    ship_date = order_date + timedelta(
                                        days=sales_rng.randint(1, 5)
                                    )
                                    ship_date_key = int(ship_date.strftime("%Y%m%d"))

                                channel_key, channel_code = sales_rng.choice(channels)
                                if channel_code == "B2B_PORTAL":
                                    customer_key, _, cust_city_key = sales_rng.choice(
                                        b2b_customers
                                    )
                                else:
                                    customer_key, _, cust_city_key = sales_rng.choice(
                                        customers
                                    )

                                employee_key = sales_rng.choice(employees)
                                if cust_city_key > 0 and sales_rng.random() < 0.70:
                                    shipping_city_key = cust_city_key
                                else:
                                    shipping_city_key = sales_rng.choice(cities)

                                curr_roll = sales_rng.random()
                                if curr_roll < 0.72:
                                    currency_code = "VND"
                                elif curr_roll < 0.90:
                                    currency_code = "USD"
                                else:
                                    currency_code = "EUR"
                                exchange_rate = fx_lookup[(order_date_iso, currency_code)]

                                order_no = f"BULK-{order_seq:06d}"
                                order_seq += 1

                                for line_no in range(1, line_count + 1):
                                    product_key, list_price_vnd, unit_cost_vnd = (
                                        sales_rng.choice(products)
                                    )
                                    quantity = sales_rng.randint(1, 4)

                                    promo_roll = sales_rng.random()
                                    if promo_roll < 0.45 or not promotions:
                                        chosen_promos: list[tuple[int, Decimal, Decimal]] = []
                                        bridge_rows.append(
                                            (
                                                fact_key,
                                                order_date_key,
                                                0,
                                                Decimal("1.0000"),
                                            )
                                        )
                                    elif promo_roll < 0.80:
                                        pkey, pdisc = sales_rng.choice(promotions)
                                        chosen_promos = [
                                            (pkey, Decimal("1.0000"), pdisc)
                                        ]
                                    elif promo_roll < 0.95 and len(promotions) >= 2:
                                        sampled = sales_rng.sample(promotions, 2)
                                        chosen_promos = [
                                            (sampled[0][0], Decimal("0.5000"), sampled[0][1]),
                                            (sampled[1][0], Decimal("0.5000"), sampled[1][1]),
                                        ]
                                    else:
                                        sample_n = min(3, len(promotions))
                                        sampled = sales_rng.sample(promotions, sample_n)
                                        if sample_n == 3:
                                            weights = (
                                                Decimal("0.3333"),
                                                Decimal("0.3333"),
                                                Decimal("0.3334"),
                                            )
                                        elif sample_n == 2:
                                            weights = (
                                                Decimal("0.5000"),
                                                Decimal("0.5000"),
                                            )
                                        else:
                                            weights = (Decimal("1.0000"),)
                                        chosen_promos = [
                                            (sampled[i][0], weights[i], sampled[i][1])
                                            for i in range(sample_n)
                                        ]

                                    if chosen_promos:
                                        discount_rate = sum(
                                            pdisc * weight
                                            for _, weight, pdisc in chosen_promos
                                        ).quantize(Decimal("0.0001"))
                                        for pkey, weight, _ in chosen_promos:
                                            bridge_rows.append(
                                                (fact_key, order_date_key, pkey, weight)
                                            )
                                    else:
                                        discount_rate = Decimal("0.0000")

                                    unit_price_vnd = list_price_vnd.quantize(Decimal("0.01"))
                                    gross_amount_vnd = (
                                        unit_price_vnd * quantity
                                    ).quantize(Decimal("0.01"))
                                    discount_amount_vnd = (
                                        gross_amount_vnd * discount_rate
                                    ).quantize(Decimal("0.01"))
                                    net_sales_vnd = (
                                        gross_amount_vnd - discount_amount_vnd
                                    )
                                    cogs_vnd = (unit_cost_vnd * quantity).quantize(
                                        Decimal("0.01")
                                    )
                                    gross_profit_vnd = net_sales_vnd - cogs_vnd
                                    if channel_code == "POS":
                                        freight_allocated_vnd = Decimal("0.00")
                                    else:
                                        freight_allocated_vnd = Decimal(
                                            sales_rng.randint(15, 45) * 1000
                                        ).quantize(Decimal("0.01"))

                                    copy_sales.write_row(
                                        (
                                            fact_key,
                                            order_date_key,
                                            ship_date_key,
                                            customer_key,
                                            product_key,
                                            employee_key,
                                            shipping_city_key,
                                            channel_key,
                                            order_no,
                                            line_no,
                                            currency_code,
                                            quantity,
                                            unit_price_vnd,
                                            exchange_rate,
                                            discount_rate,
                                            gross_amount_vnd,
                                            discount_amount_vnd,
                                            net_sales_vnd,
                                            cogs_vnd,
                                            gross_profit_vnd,
                                            freight_allocated_vnd,
                                            0,
                                        )
                                    )
                                    fact_key += 1

                                remaining_lines -= line_count

                    with cur.copy(
                        """
                        COPY dw.bridge_order_promotion (
                            sales_fact_key, order_date_key, promotion_key, weight_factor
                        ) FROM STDIN
                        """
                    ) as copy_bridge:
                        for b_row in bridge_rows:
                            copy_bridge.write_row(b_row)

                    combos_per_day = len(warehouses) * len(products)
                    needed_dates = math.ceil(fact_inventory_target / combos_per_day)
                    inv_dates = _build_inventory_dates(needed_dates)
                    inv_rng = random.Random(20261205)
                    inv_written = 0

                    with cur.copy(
                        """
                        COPY dw.fact_inventory_snapshot (
                            snapshot_date_key, product_key, warehouse_key,
                            quantity_on_hand, quantity_reserved, inventory_value_vnd,
                            units_received, units_sold_day, etl_batch_id
                        ) FROM STDIN
                        """
                    ) as copy_inv:
                        for snap_d in inv_dates:
                            snap_key = int(snap_d.strftime("%Y%m%d"))
                            for wh_key in warehouses:
                                for prod_key, _, unit_cost_vnd in products:
                                    if inv_written >= fact_inventory_target:
                                        break
                                    qty_on_hand = inv_rng.randint(15, 280)
                                    qty_reserved = inv_rng.randint(
                                        0, min(25, qty_on_hand)
                                    )
                                    inv_value = (
                                        Decimal(qty_on_hand) * unit_cost_vnd
                                    ).quantize(Decimal("0.01"))
                                    units_received = inv_rng.randint(0, 40)
                                    units_sold_day = inv_rng.randint(0, 35)
                                    copy_inv.write_row(
                                        (
                                            snap_key,
                                            prod_key,
                                            wh_key,
                                            qty_on_hand,
                                            qty_reserved,
                                            inv_value,
                                            units_received,
                                            units_sold_day,
                                            0,
                                        )
                                    )
                                    inv_written += 1
                                if inv_written >= fact_inventory_target:
                                    break
                            if inv_written >= fact_inventory_target:
                                break

                cur.execute(
                    """
                    SELECT setval(
                        pg_get_serial_sequence('dw.fact_sales', 'sales_fact_key'),
                        GREATEST((SELECT COALESCE(MAX(sales_fact_key), 1) FROM dw.fact_sales), 1),
                        true
                    )
                    """
                )

    _refresh_marts_and_analyze()

    with get_dw_pool().connection() as dw_conn:
        return {
            "dim_time": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM dw.dim_time WHERE time_key > 0"
                ).fetchone()[0]
            ),
            "dim_channel": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_channel").fetchone()[0]
            ),
            "dim_geography": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM dw.dim_geography WHERE city_key > 0"
                ).fetchone()[0]
            ),
            "dim_category": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_category").fetchone()[0]
            ),
            "dim_subcategory": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_subcategory").fetchone()[0]
            ),
            "dim_supplier": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_supplier").fetchone()[0]
            ),
            "dim_product": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_product").fetchone()[0]
            ),
            "dim_customer": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_customer").fetchone()[0]
            ),
            "dim_employee": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_employee").fetchone()[0]
            ),
            "bridge_employee_territory": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM dw.bridge_employee_territory"
                ).fetchone()[0]
            ),
            "dim_warehouse": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.dim_warehouse").fetchone()[0]
            ),
            "dim_promotion": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM dw.dim_promotion WHERE promotion_key > 0"
                ).fetchone()[0]
            ),
            "fact_sales": int(
                dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
            ),
            "bridge_order_promotion": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM dw.bridge_order_promotion"
                ).fetchone()[0]
            ),
            "fact_inventory_snapshot": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM dw.fact_inventory_snapshot"
                ).fetchone()[0]
            ),
            "mv_sales_monthly_category_region": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM mart.mv_sales_monthly_category_region"
                ).fetchone()[0]
            ),
            "mv_sales_customer_segment_quarter": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM mart.mv_sales_customer_segment_quarter"
                ).fetchone()[0]
            ),
            "mv_inventory_monthly_summary": int(
                dw_conn.execute(
                    "SELECT COUNT(*) FROM mart.mv_inventory_monthly_summary"
                ).fetchone()[0]
            ),
        }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bulk-seed TechRetail Data Warehouse via PostgreSQL COPY."
    )
    parser.add_argument("--sales-target", type=int, default=150000)
    parser.add_argument("--inventory-target", type=int, default=30000)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    started = time.perf_counter()
    try:
        counts = seed_dw_bulk(
            fact_sales_target=args.sales_target,
            fact_inventory_target=args.inventory_target,
            force=args.force,
        )
        elapsed = round(time.perf_counter() - started, 3)
        print(json.dumps({"elapsed_seconds": elapsed, "counts": counts}, indent=2))
    finally:
        close_pools()


if __name__ == "__main__":
    main()
