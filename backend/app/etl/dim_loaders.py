"""Dimension, SCD Type 1/2, static dimension, and territory bridge loaders (Steps 02-05)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_DOWN
import hashlib
from typing import Any

import psycopg

from app.etl.audit import log_step_end, log_step_start, record_error

BASELINE_EFFECTIVE_FROM = datetime(2023, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
EFFECTIVE_TO_MAX = datetime(9999, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

CHANNELS: tuple[tuple[str, str, str], ...] = (
    ("WEB", "Web Storefront", "ONLINE"),
    ("MOBILE", "Mobile App", "ONLINE"),
    ("B2B_PORTAL", "B2B Enterprise Portal", "DIRECT_ENTERPRISE"),
    ("POS", "Retail Store POS", "OFFLINE"),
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


def split_territory_weights(city_keys: list[int]) -> list[tuple[int, bool, Decimal]]:
    """Assign rounded weights summing to exactly 1.0000 across an employee's cities."""
    count = len(city_keys)
    if count <= 0:
        raise ValueError("city_keys must not be empty")
    base_weight = (Decimal("1.0000") / Decimal(count)).quantize(
        Decimal("0.0001"), rounding=ROUND_DOWN
    )
    last_weight = Decimal("1.0000") - base_weight * (count - 1)
    result: list[tuple[int, bool, Decimal]] = []
    for idx, city_key in enumerate(city_keys):
        weight = last_weight if idx == count - 1 else base_weight
        result.append((city_key, idx == 0, weight))
    return result


def _normalize_utc(ts: datetime) -> datetime:
    """Normalize datetime to timezone-aware UTC."""
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _resolve_scd2_change_ts(
    source_updated_at: datetime | None,
    current_effective_from: datetime,
) -> datetime:
    """Guarantee strictly increasing non-overlapping SCD2 effective timestamps."""
    curr_from = _normalize_utc(current_effective_from)
    candidate = _normalize_utc(source_updated_at) if source_updated_at is not None else datetime.now(timezone.utc)
    if candidate <= curr_from:
        return max(datetime.now(timezone.utc), curr_from + timedelta(microseconds=1))
    return candidate


def _ensure_unknown_geography(dw_conn: psycopg.Connection) -> None:
    """Preserve city_key = 0 Unknown Member and keep sequence >= 1."""
    dw_conn.execute(
        """
        INSERT INTO dw.dim_geography (
            city_key, city_name, province_name, region_name,
            region_code, country_name, population
        ) VALUES (0, 'Unknown', 'Unknown', 'Unknown', 'UNK', 'Unknown', 0)
        ON CONFLICT (city_key) DO NOTHING
        """
    )
    dw_conn.execute(
        """
        SELECT setval(
            pg_get_serial_sequence('dw.dim_geography', 'city_key'),
            GREATEST((SELECT COALESCE(MAX(city_key), 0) FROM dw.dim_geography) + 1, 1),
            FALSE
        )
        """
    )


def _load_geo_triple_map(dw_conn: psycopg.Connection) -> dict[tuple[str, str, str], int]:
    """Return normalized (city, province, country) -> city_key lookup map excluding key=0."""
    rows = dw_conn.execute(
        """
        SELECT city_key, city_name, province_name, country_name
        FROM dw.dim_geography
        WHERE city_key > 0
        """
    ).fetchall()
    return {
        (str(city).strip().casefold(), str(prov).strip().casefold(), str(country).strip().casefold()): int(ckey)
        for ckey, city, prov, country in rows
    }


def _clean_optional_str(value: Any) -> str | None:
    """Strip optional string values and collapse blanks to None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def load_geography(dw_conn: psycopg.Connection, run_id: int) -> tuple[int, int]:
    """Step 02_load_geography: validate, deduplicate, and upsert dw.dim_geography."""
    step_id = log_step_start(dw_conn, run_id, "02_load_geography", "STAGING", "DATA")
    _ensure_unknown_geography(dw_conn)

    rows = dw_conn.execute(
        """
        SELECT city_name, province_name, region_name, country_name, region_code, population
        FROM stg.stg_geo_regions
        WHERE batch_run_id = %s
        """,
        (run_id,),
    ).fetchall()

    deduped: dict[tuple[str, str, str], tuple[str, str, str, str, str, int]] = {}
    rejected = 0

    for city_raw, prov_raw, reg_raw, country_raw, code_raw, pop in rows:
        city = (city_raw or "").strip()
        prov = (prov_raw or "").strip()
        reg = (reg_raw or "").strip()
        country = (country_raw or "").strip()
        code = (code_raw or "").strip()

        raw_payload = {
            "city_name": city_raw,
            "province_name": prov_raw,
            "region_name": reg_raw,
            "country_name": country_raw,
            "region_code": code_raw,
            "population": pop,
        }
        nat_key = f"{city or '<blank>'}|{prov or '<blank>'}|{country or '<blank>'}"

        if not city or not prov or not reg or not country or not code:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_geo_regions",
                natural_key=nat_key,
                error_code="INVALID_GEO_ROW",
                error_message="Required geography text column is empty",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        if pop is None or pop < 0:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_geo_regions",
                natural_key=nat_key,
                error_code="INVALID_GEO_ROW",
                error_message=f"Invalid population value: {pop!r}",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        if (city.casefold(), prov.casefold(), country.casefold()) == ("unknown", "unknown", "unknown"):
            record_error(
                dw_conn,
                run_id,
                source_name="stg_geo_regions",
                natural_key=nat_key,
                error_code="INVALID_GEO_ROW",
                error_message="Reserved Unknown Member triple cannot be overwritten",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        deduped[(city, prov, country)] = (city, prov, reg, code, country, int(pop))

    valid_rows = list(deduped.values())
    if valid_rows:
        with dw_conn.cursor() as cur:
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
                valid_rows,
            )

    loaded = len(valid_rows)
    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=len(rows),
        output_rows=loaded,
        rejected_rows=rejected,
        detail_json={"loaded": loaded, "rejected": rejected},
    )
    return loaded, rejected


def load_product_hierarchy(dw_conn: psycopg.Connection, run_id: int) -> tuple[int, int, int]:
    """Step 03_load_product_hierarchy: load category/subcategory/supplier + SCD1/2 dim_product."""
    step_id = log_step_start(dw_conn, run_id, "03_load_product_hierarchy", "DW_TRANSFORM_LOAD", "SCD")

    staged = dw_conn.execute(
        """
        SELECT product_id, sku, product_name, brand,
               subcategory_id, subcategory_name, category_id, category_name, category_desc,
               supplier_id, supplier_name, origin_country, origin_region,
               list_price_vnd, unit_cost_vnd, is_discontinued, source_updated_at
        FROM stg.stg_products
        WHERE batch_run_id = %s
        ORDER BY product_id
        """,
        (run_id,),
    ).fetchall()

    categories: dict[int, tuple[int, str, str]] = {}
    subcategories: dict[int, tuple[int, str, int]] = {}
    suppliers: dict[int, tuple[int, str, str, str]] = {}
    for r in staged:
        cat_id = int(r[6])
        categories[cat_id] = (cat_id, str(r[7]).strip(), str(r[8] or ""))
        subcat_id = int(r[4])
        subcategories[subcat_id] = (subcat_id, str(r[5]).strip(), cat_id)
        sup_id = int(r[9])
        suppliers[sup_id] = (sup_id, str(r[10]).strip(), str(r[11]).strip(), str(r[12]).strip())

    with dw_conn.cursor() as cur:
        if categories:
            cur.executemany(
                """
                INSERT INTO dw.dim_category (category_id, category_name, description)
                VALUES (%s, %s, %s)
                ON CONFLICT (category_id) DO UPDATE SET
                    category_name = EXCLUDED.category_name,
                    description = EXCLUDED.description
                """,
                list(categories.values()),
            )
        cat_map = {
            int(cid): int(ckey)
            for cid, ckey in cur.execute("SELECT category_id, category_key FROM dw.dim_category").fetchall()
        }

        if subcategories:
            cur.executemany(
                """
                INSERT INTO dw.dim_subcategory (subcategory_id, subcategory_name, category_key)
                VALUES (%s, %s, %s)
                ON CONFLICT (subcategory_id) DO UPDATE SET
                    subcategory_name = EXCLUDED.subcategory_name,
                    category_key = EXCLUDED.category_key
                """,
                [(sid, sname, cat_map[cid]) for sid, sname, cid in subcategories.values()],
            )
        subcat_map = {
            int(sid): int(skey)
            for sid, skey in cur.execute(
                "SELECT subcategory_id, subcategory_key FROM dw.dim_subcategory"
            ).fetchall()
        }

        if suppliers:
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
                list(suppliers.values()),
            )
        supp_map = {
            int(sid): int(skey)
            for sid, skey in cur.execute("SELECT supplier_id, supplier_key FROM dw.dim_supplier").fetchall()
        }

        current_products: dict[int, tuple[int, str, str, str, bool, datetime, int, str]] = {}
        for row in cur.execute(
            """
            SELECT product_id, product_key, sku, product_name, brand, is_discontinued,
                   effective_from, version_num, row_hash
            FROM dw.dim_product
            WHERE is_current = TRUE
            """
        ).fetchall():
            current_products[int(row[0])] = (
                int(row[1]),
                str(row[2]),
                str(row[3]),
                str(row[4]),
                bool(row[5]),
                _normalize_utc(row[6]),
                int(row[7]),
                str(row[8]),
            )

    loaded = 0
    scd2_versioned = 0
    rejected = 0

    for (
        prod_id,
        sku_raw,
        name_raw,
        brand_raw,
        subcat_id,
        _,
        _,
        _,
        _,
        sup_id,
        _,
        _,
        _,
        list_price_raw,
        unit_cost_raw,
        is_disc_raw,
        source_updated_at,
    ) in staged:
        pid = int(prod_id)
        sku = (sku_raw or "").strip()
        prod_name = (name_raw or "").strip()
        brand = (brand_raw or "").strip()
        is_disc = bool(is_disc_raw)
        list_price = Decimal(list_price_raw).quantize(Decimal("0.01"))
        unit_cost = Decimal(unit_cost_raw).quantize(Decimal("0.01"))

        if not sku or not prod_name or not brand or list_price <= Decimal("0") or unit_cost < Decimal("0"):
            record_error(
                dw_conn,
                run_id,
                source_name="stg_products",
                natural_key=sku or str(pid),
                error_code="INVALID_PRODUCT_ROW",
                error_message="Product failed required field or price/cost validation",
                raw_payload={
                    "product_id": pid,
                    "sku": sku_raw,
                    "product_name": name_raw,
                    "list_price_vnd": list_price_raw,
                    "unit_cost_vnd": unit_cost_raw,
                },
            )
            rejected += 1
            continue

        subcat_key = subcat_map[int(subcat_id)]
        supp_key = supp_map[int(sup_id)]
        new_hash = compute_product_row_hash(list_price, unit_cost, subcat_key, supp_key)
        existing = current_products.get(pid)

        if existing is None:
            eff_from = _normalize_utc(source_updated_at) if source_updated_at else datetime.now(timezone.utc)
            inserted = dw_conn.execute(
                """
                INSERT INTO dw.dim_product (
                    product_id, sku, product_name, brand,
                    subcategory_key, supplier_key, list_price_vnd, unit_cost_vnd,
                    is_discontinued, effective_from, effective_to, is_current,
                    version_num, row_hash
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, 1, %s)
                RETURNING product_key
                """,
                (
                    pid,
                    sku,
                    prod_name,
                    brand,
                    subcat_key,
                    supp_key,
                    list_price,
                    unit_cost,
                    is_disc,
                    eff_from,
                    EFFECTIVE_TO_MAX,
                    new_hash,
                ),
            ).fetchone()
            assert inserted is not None
            current_products[pid] = (
                int(inserted[0]),
                sku,
                prod_name,
                brand,
                is_disc,
                eff_from,
                1,
                new_hash,
            )
            loaded += 1
            continue

        curr_key, curr_sku, curr_name, curr_brand, curr_disc, curr_from, curr_ver, curr_hash = existing
        if new_hash == curr_hash:
            if (sku, prod_name, brand, is_disc) != (curr_sku, curr_name, curr_brand, curr_disc):
                dw_conn.execute(
                    """
                    UPDATE dw.dim_product
                    SET sku = %s,
                        product_name = %s,
                        brand = %s,
                        is_discontinued = %s
                    WHERE product_key = %s
                    """,
                    (sku, prod_name, brand, is_disc, curr_key),
                )
                current_products[pid] = (
                    curr_key,
                    sku,
                    prod_name,
                    brand,
                    is_disc,
                    curr_from,
                    curr_ver,
                    curr_hash,
                )
                loaded += 1
            continue

        # SCD Type 2: close v1 BEFORE inserting v2 (respects uq_dim_product_current)
        change_ts = _resolve_scd2_change_ts(source_updated_at, curr_from)
        new_ver = curr_ver + 1
        dw_conn.execute(
            """
            UPDATE dw.dim_product
            SET effective_to = %s,
                is_current = FALSE
            WHERE product_key = %s
            """,
            (change_ts, curr_key),
        )
        inserted = dw_conn.execute(
            """
            INSERT INTO dw.dim_product (
                product_id, sku, product_name, brand,
                subcategory_key, supplier_key, list_price_vnd, unit_cost_vnd,
                is_discontinued, effective_from, effective_to, is_current,
                version_num, row_hash
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, %s, %s)
            RETURNING product_key
            """,
            (
                pid,
                sku,
                prod_name,
                brand,
                subcat_key,
                supp_key,
                list_price,
                unit_cost,
                is_disc,
                change_ts,
                EFFECTIVE_TO_MAX,
                new_ver,
                new_hash,
            ),
        ).fetchone()
        assert inserted is not None
        current_products[pid] = (
            int(inserted[0]),
            sku,
            prod_name,
            brand,
            is_disc,
            change_ts,
            new_ver,
            new_hash,
        )
        loaded += 1
        scd2_versioned += 1

    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=len(staged),
        output_rows=loaded,
        rejected_rows=rejected,
        detail_json={"loaded": loaded, "scd2_versioned": scd2_versioned, "rejected": rejected},
    )
    return loaded, scd2_versioned, rejected


def load_customers(dw_conn: psycopg.Connection, run_id: int) -> tuple[int, int, int]:
    """Step 04_load_customers: geography lookup, B2C/B2B quarantine, and SCD1/2 load."""
    step_id = log_step_start(dw_conn, run_id, "04_load_customers", "DW_TRANSFORM_LOAD", "SCD")

    geo_map = _load_geo_triple_map(dw_conn)
    staged = dw_conn.execute(
        """
        SELECT customer_id, customer_code, full_name, email, phone,
               customer_type, age_group, profession, industry, company_size,
               customer_segment, loyalty_tier, city_name, province_name,
               country_name, source_updated_at
        FROM stg.stg_customers
        WHERE batch_run_id = %s
        ORDER BY customer_id
        """,
        (run_id,),
    ).fetchall()

    current_customers: dict[int, tuple[int, str, str, str, str, datetime, int, str]] = {}
    for row in dw_conn.execute(
        """
        SELECT customer_id, customer_key, customer_code, full_name, email, phone,
               effective_from, version_num, row_hash
        FROM dw.dim_customer
        WHERE is_current = TRUE
        """
    ).fetchall():
        current_customers[int(row[0])] = (
            int(row[1]),
            str(row[2]),
            str(row[3]),
            str(row[4]),
            str(row[5]),
            _normalize_utc(row[6]),
            int(row[7]),
            str(row[8]),
        )

    loaded = 0
    scd2_versioned = 0
    rejected = 0

    for (
        cust_id,
        cust_code_raw,
        full_name_raw,
        email_raw,
        phone_raw,
        ctype_raw,
        age_raw,
        prof_raw,
        ind_raw,
        csize_raw,
        seg_raw,
        tier_raw,
        city_raw,
        prov_raw,
        country_raw,
        source_updated_at,
    ) in staged:
        cid = int(cust_id)
        cust_code = (cust_code_raw or "").strip()
        full_name = (full_name_raw or "").strip()
        email = (email_raw or "").strip()
        phone = (phone_raw or "").strip()
        ctype = (ctype_raw or "").strip().upper()
        age_group = _clean_optional_str(age_raw)
        profession = _clean_optional_str(prof_raw)
        industry = _clean_optional_str(ind_raw)
        company_size = _clean_optional_str(csize_raw)
        segment = (seg_raw or "").strip()
        tier = (tier_raw or "").strip().upper()
        city_name = (city_raw or "").strip()
        province_name = (prov_raw or "").strip()
        country_name = (country_raw or "").strip()

        raw_payload = {
            "customer_id": cid,
            "customer_code": cust_code_raw,
            "customer_type": ctype_raw,
            "age_group": age_raw,
            "profession": prof_raw,
            "industry": ind_raw,
            "company_size": csize_raw,
            "city_name": city_raw,
            "province_name": prov_raw,
            "country_name": country_raw,
        }

        city_key = geo_map.get(
            (city_name.casefold(), province_name.casefold(), country_name.casefold())
        )
        if city_key is None:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_customers",
                natural_key=cust_code or str(cid),
                error_code="GEO_NOT_FOUND",
                error_message=(
                    f"Geography not found for ({city_name!r}, {province_name!r}, {country_name!r})"
                ),
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        b2c_valid = (
            ctype == "B2C"
            and age_group is not None
            and profession is not None
            and industry is None
            and company_size is None
        )
        b2b_valid = (
            ctype == "B2B"
            and industry is not None
            and company_size is not None
            and age_group is None
            and profession is None
        )
        if not (b2c_valid or b2b_valid) or not cust_code or not full_name or not email or not segment:
            record_error(
                dw_conn,
                run_id,
                source_name="stg_customers",
                natural_key=cust_code or str(cid),
                error_code="INVALID_CUSTOMER_TYPE",
                error_message="Customer violates B2C/B2B generalized hierarchy exclusivity or required fields",
                raw_payload=raw_payload,
            )
            rejected += 1
            continue

        new_hash = compute_customer_row_hash(
            ctype, age_group, profession, industry, company_size, segment, tier, city_key
        )
        existing = current_customers.get(cid)

        if existing is None:
            eff_from = _normalize_utc(source_updated_at) if source_updated_at else datetime.now(timezone.utc)
            inserted = dw_conn.execute(
                """
                INSERT INTO dw.dim_customer (
                    customer_id, customer_code, full_name, email, phone,
                    customer_type, age_group, profession, industry, company_size,
                    customer_segment, loyalty_tier, city_key,
                    effective_from, effective_to, is_current, version_num, row_hash
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, 1, %s)
                RETURNING customer_key
                """,
                (
                    cid,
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
                    eff_from,
                    EFFECTIVE_TO_MAX,
                    new_hash,
                ),
            ).fetchone()
            assert inserted is not None
            current_customers[cid] = (
                int(inserted[0]),
                cust_code,
                full_name,
                email,
                phone,
                eff_from,
                1,
                new_hash,
            )
            loaded += 1
            continue

        curr_key, curr_code, curr_name, curr_email, curr_phone, curr_from, curr_ver, curr_hash = existing
        if new_hash == curr_hash:
            if (cust_code, full_name, email, phone) != (curr_code, curr_name, curr_email, curr_phone):
                dw_conn.execute(
                    """
                    UPDATE dw.dim_customer
                    SET customer_code = %s,
                        full_name = %s,
                        email = %s,
                        phone = %s
                    WHERE customer_key = %s
                    """,
                    (cust_code, full_name, email, phone, curr_key),
                )
                current_customers[cid] = (
                    curr_key,
                    cust_code,
                    full_name,
                    email,
                    phone,
                    curr_from,
                    curr_ver,
                    curr_hash,
                )
                loaded += 1
            continue

        # SCD Type 2: close v1 BEFORE inserting v2 (respects uq_dim_customer_current)
        change_ts = _resolve_scd2_change_ts(source_updated_at, curr_from)
        new_ver = curr_ver + 1
        dw_conn.execute(
            """
            UPDATE dw.dim_customer
            SET effective_to = %s,
                is_current = FALSE
            WHERE customer_key = %s
            """,
            (change_ts, curr_key),
        )
        inserted = dw_conn.execute(
            """
            INSERT INTO dw.dim_customer (
                customer_id, customer_code, full_name, email, phone,
                customer_type, age_group, profession, industry, company_size,
                customer_segment, loyalty_tier, city_key,
                effective_from, effective_to, is_current, version_num, row_hash
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, %s, %s)
            RETURNING customer_key
            """,
            (
                cid,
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
                change_ts,
                EFFECTIVE_TO_MAX,
                new_ver,
                new_hash,
            ),
        ).fetchone()
        assert inserted is not None
        current_customers[cid] = (
            int(inserted[0]),
            cust_code,
            full_name,
            email,
            phone,
            change_ts,
            new_ver,
            new_hash,
        )
        loaded += 1
        scd2_versioned += 1

    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=len(staged),
        output_rows=loaded,
        rejected_rows=rejected,
        detail_json={"loaded": loaded, "scd2_versioned": scd2_versioned, "rejected": rejected},
    )
    return loaded, scd2_versioned, rejected


def load_employees_and_bridge(dw_conn: psycopg.Connection, run_id: int) -> int:
    """Step 05_load_employees_bridge: 2-pass recursive employees + normalized territory bridge."""
    step_id = log_step_start(dw_conn, run_id, "05_load_employees_bridge", "DW_TRANSFORM_LOAD", "DATA")

    staged = dw_conn.execute(
        """
        SELECT employee_id, employee_code, full_name, role_title, manager_id,
               hire_date, assigned_cities
        FROM stg.stg_employees
        WHERE batch_run_id = %s
        ORDER BY employee_id
        """,
        (run_id,),
    ).fetchall()

    # Pass 1: upsert all staged employees without manager_key
    if staged:
        with dw_conn.cursor() as cur:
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
                [(int(r[0]), str(r[1]).strip(), str(r[2]).strip(), str(r[3]).strip(), r[5]) for r in staged],
            )

    emp_map = {
        int(eid): int(ekey)
        for eid, ekey in dw_conn.execute("SELECT employee_id, employee_key FROM dw.dim_employee").fetchall()
    }

    geo_by_city = {
        str(cname).strip().casefold(): int(ckey)
        for ckey, cname in dw_conn.execute(
            "SELECT city_key, city_name FROM dw.dim_geography WHERE city_key > 0 ORDER BY city_key"
        ).fetchall()
    }

    rejected = 0
    manager_updates: list[tuple[int | None, int]] = []
    bridge_upserts: list[tuple[int, int, bool, Decimal]] = []

    # Pass 2: resolve manager_key and territory bridge weights
    for eid_raw, ecode_raw, _, _, mgr_id_raw, _, assigned_cities in staged:
        eid = int(eid_raw)
        ecode = str(ecode_raw).strip()
        ekey = emp_map[eid]

        if mgr_id_raw is None:
            manager_updates.append((None, eid))
        else:
            mgr_key = emp_map.get(int(mgr_id_raw))
            if mgr_key is None:
                record_error(
                    dw_conn,
                    run_id,
                    source_name="stg_employees",
                    natural_key=ecode,
                    error_code="MANAGER_NOT_FOUND",
                    error_message=f"Manager employee_id={mgr_id_raw} not found in dw.dim_employee",
                    raw_payload={"employee_id": eid, "manager_id": mgr_id_raw},
                )
                rejected += 1
            else:
                manager_updates.append((mgr_key, eid))

        unique_city_keys: list[int] = []
        for city_raw in assigned_cities or ():
            city_norm = str(city_raw).strip()
            ckey = geo_by_city.get(city_norm.casefold())
            if ckey is None:
                record_error(
                    dw_conn,
                    run_id,
                    source_name="stg_employees",
                    natural_key=ecode,
                    error_code="TERRITORY_GEO_NOT_FOUND",
                    error_message=f"Assigned territory city {city_norm!r} not found in dw.dim_geography",
                    raw_payload={"employee_id": eid, "city_name": city_raw},
                )
                rejected += 1
                continue
            if ckey not in unique_city_keys:
                unique_city_keys.append(ckey)

        if unique_city_keys:
            dw_conn.execute(
                """
                DELETE FROM dw.bridge_employee_territory
                WHERE employee_key = %s AND NOT (city_key = ANY(%s))
                """,
                (ekey, unique_city_keys),
            )
            for ckey, is_primary, weight in split_territory_weights(unique_city_keys):
                bridge_upserts.append((ekey, ckey, is_primary, weight))
        else:
            dw_conn.execute(
                "DELETE FROM dw.bridge_employee_territory WHERE employee_key = %s",
                (ekey,),
            )

    with dw_conn.cursor() as cur:
        if manager_updates:
            cur.executemany(
                "UPDATE dw.dim_employee SET manager_key = %s WHERE employee_id = %s",
                manager_updates,
            )
        if bridge_upserts:
            cur.executemany(
                """
                INSERT INTO dw.bridge_employee_territory (
                    employee_key, city_key, is_primary, weight_factor
                ) VALUES (%s, %s, %s, %s)
                ON CONFLICT (employee_key, city_key) DO UPDATE SET
                    is_primary = EXCLUDED.is_primary,
                    weight_factor = EXCLUDED.weight_factor
                """,
                bridge_upserts,
            )

    employees_loaded = len(staged)
    log_step_end(
        dw_conn,
        step_id,
        status="WARNING" if rejected > 0 else "SUCCESS",
        input_rows=employees_loaded,
        output_rows=employees_loaded,
        rejected_rows=rejected,
        detail_json={
            "employees_loaded": employees_loaded,
            "bridge_rows": len(bridge_upserts),
            "rejected": rejected,
        },
    )
    return employees_loaded


def load_static_dims(
    oltp_conn: psycopg.Connection,
    dw_conn: psycopg.Connection,
    run_id: int,
) -> int:
    """Upsert dim_channel, dim_warehouse, and dim_promotion without logging an extra BPMN step."""
    with dw_conn.cursor() as cur:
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

    geo_map = _load_geo_triple_map(dw_conn)
    warehouses = oltp_conn.execute(
        """
        SELECT id, warehouse_code, name, city_name, province_name, country_name, capacity_units
        FROM public.warehouses
        ORDER BY id
        """
    ).fetchall()
    wh_upserts: list[tuple[int, str, str, int, int]] = []
    for wid, wcode, wname, city_name, province_name, country_name, cap in warehouses:
        city_key = geo_map.get(
            (
                str(city_name).strip().casefold(),
                str(province_name).strip().casefold(),
                str(country_name).strip().casefold(),
            )
        )
        if city_key is None:
            record_error(
                dw_conn,
                run_id,
                source_name="public.warehouses",
                natural_key=str(wcode),
                error_code="GEO_NOT_FOUND",
                error_message=(
                    f"Warehouse geography not found for ({city_name!r}, {province_name!r}, {country_name!r})"
                ),
                raw_payload={
                    "warehouse_id": wid,
                    "warehouse_code": wcode,
                    "city_name": city_name,
                    "province_name": province_name,
                    "country_name": country_name,
                },
            )
            continue
        wh_upserts.append((int(wid), str(wcode).strip(), str(wname).strip(), city_key, int(cap)))

    if wh_upserts:
        with dw_conn.cursor() as cur:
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
                wh_upserts,
            )

    dw_conn.execute(
        """
        INSERT INTO dw.dim_promotion (
            promotion_key, promotion_id, promo_code, promo_name, promo_type, discount_pct
        ) VALUES (0, 0, 'NO_PROMO', 'No Promotion Applied', 'NONE', 0.0000)
        ON CONFLICT (promotion_key) DO NOTHING
        """
    )
    dw_conn.execute(
        """
        SELECT setval(
            pg_get_serial_sequence('dw.dim_promotion', 'promotion_key'),
            GREATEST((SELECT COALESCE(MAX(promotion_key), 0) FROM dw.dim_promotion) + 1, 1),
            FALSE
        )
        """
    )

    promotions = oltp_conn.execute(
        """
        SELECT id, promo_code, promo_name, promo_type, discount_pct
        FROM public.promotions
        ORDER BY id
        """
    ).fetchall()
    if promotions:
        with dw_conn.cursor() as cur:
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

    return len(CHANNELS) + len(wh_upserts) + len(promotions)
