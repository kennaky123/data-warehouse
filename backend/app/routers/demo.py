"""Demo Triggers & Data Quality Quarantine REST router (/api/v1/demo/*)."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, Query
import psycopg

from app.db import get_dw_conn, get_oltp_conn
from app.schemas import (
    DemoCustomerDwSnapshot,
    DemoCustomerMutationResponse,
    DemoCustomerSnapshot,
    DemoCustomerUpdateRequest,
    DemoProductDwSnapshot,
    DemoProductMutationResponse,
    DemoProductSnapshot,
    DemoProductUpdateRequest,
    DemoStatusResponse,
    InjectBadRecordRequest,
    InjectBadRecordResponse,
)

router = APIRouter(prefix="/api/v1/demo", tags=["demo"])

_QUANT_2 = Decimal("0.01")
_DEFAULT_PHONE_A = "0909888777"
_DEFAULT_PHONE_B = "0901000001"


def _row_to_customer_snapshot(row: tuple) -> DemoCustomerSnapshot:
    return DemoCustomerSnapshot(
        customer_id=int(row[0]),
        customer_code=str(row[1]),
        full_name=str(row[2]),
        email=str(row[3]),
        phone=str(row[4]),
        customer_type=str(row[5]),
        customer_segment=str(row[6]),
        loyalty_tier=str(row[7]),
        city_name=str(row[8]),
        province_name=str(row[9]),
        country_name=str(row[10]),
        updated_at=row[11],
    )


def _row_to_product_snapshot(row: tuple) -> DemoProductSnapshot:
    return DemoProductSnapshot(
        product_id=int(row[0]),
        sku=str(row[1]),
        name=str(row[2]),
        brand=str(row[3]),
        list_price_vnd=float(row[4]),
        unit_cost_vnd=float(row[5]),
        is_discontinued=bool(row[6]),
        updated_at=row[7],
    )


def _require_non_blank(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail=f"{field_name} cannot be blank")
    return cleaned


@router.get("/status", response_model=DemoStatusResponse)
def get_demo_status(
    customer_id: int = Query(default=1, ge=1),
    product_id: int = Query(default=1, ge=1),
    oltp_conn: psycopg.Connection = Depends(get_oltp_conn),
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> DemoStatusResponse:
    """Return side-by-side OLTP and DW current snapshots for demo triggers."""
    cust_row = oltp_conn.execute(
        """
        SELECT id, customer_code, full_name, email, phone, customer_type,
               customer_segment, loyalty_tier, city_name, province_name, country_name,
               updated_at
        FROM public.customers
        WHERE id = %s
        """,
        (customer_id,),
    ).fetchone()
    if cust_row is None:
        raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")

    prod_row = oltp_conn.execute(
        """
        SELECT id, sku, name, brand, list_price_vnd, unit_cost_vnd,
               is_discontinued, updated_at
        FROM public.products
        WHERE id = %s
        """,
        (product_id,),
    ).fetchone()
    if prod_row is None:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found")

    bad_city_row = oltp_conn.execute(
        "SELECT COUNT(*) FROM public.customers WHERE city_name = 'Atlantis City'"
    ).fetchone()
    bad_city_oltp_count = int(bad_city_row[0]) if bad_city_row is not None else 0

    dw_cust_row = dw_conn.execute(
        """
        SELECT c.customer_key, c.customer_id, c.full_name, c.email, c.phone,
               c.customer_segment, c.loyalty_tier,
               g.city_name, g.province_name, g.country_name,
               c.version_num, c.is_current, c.effective_from, c.effective_to
        FROM dw.dim_customer c
        JOIN dw.dim_geography g ON c.city_key = g.city_key
        WHERE c.customer_id = %s AND c.is_current = TRUE
        """,
        (customer_id,),
    ).fetchone()
    cust_ver_row = dw_conn.execute(
        "SELECT COUNT(*) FROM dw.dim_customer WHERE customer_id = %s",
        (customer_id,),
    ).fetchone()
    customer_dw_version_count = int(cust_ver_row[0]) if cust_ver_row is not None else 0

    dw_prod_row = dw_conn.execute(
        """
        SELECT product_key, product_id, sku, product_name,
               list_price_vnd, unit_cost_vnd, is_discontinued,
               version_num, is_current, effective_from, effective_to
        FROM dw.dim_product
        WHERE product_id = %s AND is_current = TRUE
        """,
        (product_id,),
    ).fetchone()
    prod_ver_row = dw_conn.execute(
        "SELECT COUNT(*) FROM dw.dim_product WHERE product_id = %s",
        (product_id,),
    ).fetchone()
    product_dw_version_count = int(prod_ver_row[0]) if prod_ver_row is not None else 0

    err_row = dw_conn.execute("SELECT COUNT(*) FROM meta.etl_error_log").fetchone()
    error_log_count = int(err_row[0]) if err_row is not None else 0

    customer_oltp = _row_to_customer_snapshot(cust_row)
    product_oltp = _row_to_product_snapshot(prod_row)

    customer_dw_current: DemoCustomerDwSnapshot | None = None
    customer_in_sync = False
    if dw_cust_row is not None:
        customer_dw_current = DemoCustomerDwSnapshot(
            customer_key=int(dw_cust_row[0]),
            customer_id=int(dw_cust_row[1]),
            full_name=str(dw_cust_row[2]),
            email=str(dw_cust_row[3]),
            phone=str(dw_cust_row[4]),
            customer_segment=str(dw_cust_row[5]),
            loyalty_tier=str(dw_cust_row[6]),
            city_name=str(dw_cust_row[7]),
            province_name=str(dw_cust_row[8]),
            country_name=str(dw_cust_row[9]),
            version_num=int(dw_cust_row[10]),
            is_current=bool(dw_cust_row[11]),
            effective_from=dw_cust_row[12],
            effective_to=dw_cust_row[13],
        )
        customer_in_sync = (
            customer_oltp.full_name == customer_dw_current.full_name
            and customer_oltp.email == customer_dw_current.email
            and customer_oltp.phone == customer_dw_current.phone
            and customer_oltp.customer_segment == customer_dw_current.customer_segment
            and customer_oltp.loyalty_tier == customer_dw_current.loyalty_tier
            and customer_oltp.city_name == customer_dw_current.city_name
            and customer_oltp.province_name == customer_dw_current.province_name
            and customer_oltp.country_name == customer_dw_current.country_name
        )

    product_dw_current: DemoProductDwSnapshot | None = None
    product_in_sync = False
    if dw_prod_row is not None:
        product_dw_current = DemoProductDwSnapshot(
            product_key=int(dw_prod_row[0]),
            product_id=int(dw_prod_row[1]),
            sku=str(dw_prod_row[2]),
            product_name=str(dw_prod_row[3]),
            list_price_vnd=float(dw_prod_row[4]),
            unit_cost_vnd=float(dw_prod_row[5]),
            is_discontinued=bool(dw_prod_row[6]),
            version_num=int(dw_prod_row[7]),
            is_current=bool(dw_prod_row[8]),
            effective_from=dw_prod_row[9],
            effective_to=dw_prod_row[10],
        )
        product_in_sync = (
            product_oltp.name == product_dw_current.product_name
            and Decimal(str(prod_row[4])) == Decimal(str(dw_prod_row[4]))
            and Decimal(str(prod_row[5])) == Decimal(str(dw_prod_row[5]))
            and product_oltp.is_discontinued == product_dw_current.is_discontinued
        )

    return DemoStatusResponse(
        customer_oltp=customer_oltp,
        customer_dw_current=customer_dw_current,
        customer_dw_version_count=customer_dw_version_count,
        customer_in_sync=customer_in_sync,
        product_oltp=product_oltp,
        product_dw_current=product_dw_current,
        product_dw_version_count=product_dw_version_count,
        product_in_sync=product_in_sync,
        bad_city_oltp_count=bad_city_oltp_count,
        error_log_count=error_log_count,
    )


@router.patch("/customers/{customer_id}", response_model=DemoCustomerMutationResponse)
def update_demo_customer(
    customer_id: int,
    req: DemoCustomerUpdateRequest,
    oltp_conn: psycopg.Connection = Depends(get_oltp_conn),
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> DemoCustomerMutationResponse:
    """Mutate an OLTP customer strictly in SCD1 or SCD2 mode for live ETL demonstration."""
    use_default_toggle = False
    static_updates: dict[str, str] = {}

    if req.mode == "SCD1":
        if any(
            val is not None
            for val in (
                req.city_name,
                req.province_name,
                req.country_name,
                req.loyalty_tier,
                req.customer_segment,
            )
        ):
            raise HTTPException(
                status_code=422,
                detail="SCD1 mode only accepts full_name, phone, or email",
            )

        if req.full_name is None and req.phone is None and req.email is None:
            use_default_toggle = True
        else:
            if req.full_name is not None:
                static_updates["full_name"] = _require_non_blank(req.full_name, "full_name")
            if req.phone is not None:
                static_updates["phone"] = _require_non_blank(req.phone, "phone")
            if req.email is not None:
                static_updates["email"] = _require_non_blank(req.email, "email")
    else:
        if any(val is not None for val in (req.full_name, req.phone, req.email)):
            raise HTTPException(
                status_code=422,
                detail="SCD2 mode only accepts city_name, province_name, country_name, loyalty_tier, or customer_segment",
            )

        if all(
            val is None
            for val in (
                req.city_name,
                req.province_name,
                req.country_name,
                req.loyalty_tier,
                req.customer_segment,
            )
        ):
            use_default_toggle = True
        else:
            if req.city_name is None and (
                req.province_name is not None or req.country_name is not None
            ):
                raise HTTPException(
                    status_code=422,
                    detail="SCD2 geography updates require city_name",
                )

            cleaned_country = (
                _require_non_blank(req.country_name, "country_name")
                if req.country_name is not None
                else None
            )
            cleaned_province = (
                _require_non_blank(req.province_name, "province_name")
                if req.province_name is not None
                else None
            )

            if req.city_name is not None:
                cleaned_city = _require_non_blank(req.city_name, "city_name")
                if cleaned_province is None:
                    geo_params: list[str] = [cleaned_city]
                    country_filter = ""
                    if cleaned_country is not None:
                        country_filter = "AND LOWER(country_name) = LOWER(%s)"
                        geo_params.append(cleaned_country)
                    geo_row = dw_conn.execute(
                        f"""
                        SELECT city_name, province_name, country_name
                        FROM dw.dim_geography
                        WHERE LOWER(city_name) = LOWER(%s) AND city_key > 0 {country_filter}
                        LIMIT 1
                        """,
                        geo_params,
                    ).fetchone()
                    if geo_row is None:
                        raise HTTPException(
                            status_code=422,
                            detail=(
                                f"Unknown city_name {cleaned_city!r}; "
                                "provide province_name explicitly or use /inject-bad-record"
                            ),
                        )
                    static_updates["city_name"] = str(geo_row[0])
                    static_updates["province_name"] = str(geo_row[1])
                    static_updates["country_name"] = cleaned_country or str(geo_row[2])
                else:
                    static_updates["city_name"] = cleaned_city
                    static_updates["province_name"] = cleaned_province
                    if cleaned_country is not None:
                        static_updates["country_name"] = cleaned_country

            if req.loyalty_tier is not None:
                static_updates["loyalty_tier"] = req.loyalty_tier
            if req.customer_segment is not None:
                static_updates["customer_segment"] = _require_non_blank(
                    req.customer_segment, "customer_segment"
                )

    try:
        with oltp_conn.transaction():
            existing = oltp_conn.execute(
                """
                SELECT phone, city_name
                FROM public.customers
                WHERE id = %s
                FOR UPDATE
                """,
                (customer_id,),
            ).fetchone()
            if existing is None:
                raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")

            updates = dict(static_updates)
            if use_default_toggle:
                if req.mode == "SCD1":
                    current_phone = str(existing[0])
                    updates["phone"] = (
                        _DEFAULT_PHONE_B
                        if current_phone == _DEFAULT_PHONE_A
                        else _DEFAULT_PHONE_A
                    )
                else:
                    current_city = str(existing[1])
                    if current_city == "Hà Nội":
                        updates = {
                            "city_name": "Đà Nẵng",
                            "province_name": "Đà Nẵng",
                            "country_name": "Vietnam",
                            "loyalty_tier": "PLATINUM",
                        }
                    else:
                        updates = {
                            "city_name": "Hà Nội",
                            "province_name": "Hà Nội",
                            "country_name": "Vietnam",
                            "loyalty_tier": "SILVER",
                        }

            set_clauses = [f"{col} = %s" for col in updates]
            set_clauses.append("updated_at = NOW()")
            params = [*updates.values(), customer_id]

            updated_row = oltp_conn.execute(
                f"""
                UPDATE public.customers
                SET {', '.join(set_clauses)}
                WHERE id = %s
                RETURNING id, customer_code, full_name, email, phone, customer_type,
                          customer_segment, loyalty_tier, city_name, province_name, country_name,
                          updated_at
                """,
                params,
            ).fetchone()
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409,
            detail="Customer update violates unique constraint (duplicate email)",
        ) from exc

    assert updated_row is not None
    return DemoCustomerMutationResponse(
        mode=req.mode,
        changed_fields=list(updates.keys()),
        customer=_row_to_customer_snapshot(updated_row),
    )


@router.patch("/products/{product_id}", response_model=DemoProductMutationResponse)
def update_demo_product(
    product_id: int,
    req: DemoProductUpdateRequest,
    oltp_conn: psycopg.Connection = Depends(get_oltp_conn),
) -> DemoProductMutationResponse:
    """Mutate an OLTP product's pricing/attributes for live SCD2 demonstration."""
    use_default_increment = all(
        val is None
        for val in (req.list_price_vnd, req.unit_cost_vnd, req.name, req.is_discontinued)
    )
    static_updates: dict[str, object] = {}
    if not use_default_increment:
        if req.list_price_vnd is not None:
            static_updates["list_price_vnd"] = Decimal(str(req.list_price_vnd)).quantize(
                _QUANT_2, rounding=ROUND_HALF_UP
            )
        if req.unit_cost_vnd is not None:
            static_updates["unit_cost_vnd"] = Decimal(str(req.unit_cost_vnd)).quantize(
                _QUANT_2, rounding=ROUND_HALF_UP
            )
        if req.name is not None:
            static_updates["name"] = _require_non_blank(req.name, "name")
        if req.is_discontinued is not None:
            static_updates["is_discontinued"] = req.is_discontinued

    with oltp_conn.transaction():
        existing = oltp_conn.execute(
            """
            SELECT list_price_vnd, unit_cost_vnd
            FROM public.products
            WHERE id = %s
            FOR UPDATE
            """,
            (product_id,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Product {product_id} not found")

        updates = dict(static_updates)
        if use_default_increment:
            updates["list_price_vnd"] = (Decimal(existing[0]) + Decimal("1000000.00")).quantize(
                _QUANT_2, rounding=ROUND_HALF_UP
            )
            updates["unit_cost_vnd"] = (Decimal(existing[1]) + Decimal("500000.00")).quantize(
                _QUANT_2, rounding=ROUND_HALF_UP
            )

        set_clauses = [f"{col} = %s" for col in updates]
        set_clauses.append("updated_at = NOW()")
        params = [*updates.values(), product_id]

        updated_row = oltp_conn.execute(
            f"""
            UPDATE public.products
            SET {', '.join(set_clauses)}
            WHERE id = %s
            RETURNING id, sku, name, brand, list_price_vnd, unit_cost_vnd,
                      is_discontinued, updated_at
            """,
            params,
        ).fetchone()

    assert updated_row is not None
    return DemoProductMutationResponse(
        changed_fields=list(updates.keys()),
        product=_row_to_product_snapshot(updated_row),
    )


@router.post("/inject-bad-record", response_model=InjectBadRecordResponse, status_code=200)
def inject_bad_record(
    payload: InjectBadRecordRequest | None = Body(default=None),
    oltp_conn: psycopg.Connection = Depends(get_oltp_conn),
) -> InjectBadRecordResponse:
    """Insert a valid OLTP customer with an unmapped city_name to test ETL error quarantine."""
    req = payload or InjectBadRecordRequest()
    bad_city_name = _require_non_blank(req.bad_city_name, "bad_city_name")
    bad_province_name = _require_non_blank(req.bad_province_name, "bad_province_name")

    suffix = uuid.uuid4().hex[:8].upper()
    customer_code = f"BAD-{suffix}"
    email = f"bad.{suffix.lower()}@techretail.local"
    phone = f"0999{int(suffix[:6], 16) % 1000000:06d}"

    with oltp_conn.transaction():
        row = oltp_conn.execute(
            """
            INSERT INTO public.customers (
                customer_code, full_name, email, phone, customer_type,
                age_group, profession, industry, company_size,
                customer_segment, loyalty_tier,
                city_name, province_name, country_name,
                created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, 'B2C',
                '25-34', 'QA Tester', NULL, NULL,
                'Mass Retail', 'STANDARD',
                %s, %s, 'Vietnam',
                NOW(), NOW()
            )
            RETURNING id
            """,
            (
                customer_code,
                f"Demo Bad City {suffix}",
                email,
                phone,
                bad_city_name,
                bad_province_name,
            ),
        ).fetchone()

    assert row is not None
    return InjectBadRecordResponse(
        injected_customer_id=int(row[0]),
        customer_code=customer_code,
        email=email,
        bad_city_name=bad_city_name,
        bad_province_name=bad_province_name,
    )
