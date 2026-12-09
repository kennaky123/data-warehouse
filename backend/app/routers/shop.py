"""Mini Storefront REST router (/api/v1/shop/*)."""

from __future__ import annotations

from bisect import bisect_right
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from pathlib import Path
import threading
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
import psycopg

from app.config import get_settings
from app.db import get_dw_conn, get_oltp_conn
from app.schemas import (
    CreateOrderRequest,
    CreateOrderResponse,
    ShopCatalogResponse,
    ShopCustomerItem,
    ShopEmployeeItem,
    ShopProductItem,
    ShopPromotionItem,
)

router = APIRouter(prefix="/api/v1/shop", tags=["shop"])

_QUANT_2 = Decimal("0.01")
_QUANT_4 = Decimal("0.0001")
_MAX_DISCOUNT = Decimal("0.8000")
_DEFAULT_FX_FALLBACK = {
    "VND": Decimal("1.0000"),
    "USD": Decimal("25000.0000"),
    "EUR": Decimal("27000.0000"),
}
_FREIGHT_BY_CURRENCY = {
    "VND": Decimal("35000.00"),
    "USD": Decimal("12.00"),
    "EUR": Decimal("10.00"),
}

_fx_cache_lock = threading.Lock()
_fx_cache_key: tuple[str, int] | None = None
_fx_cache_value: tuple[date, dict[tuple[date, str], Decimal], dict[str, list[date]]] | None = None


def _load_fx_rates(
    external_dir: Path,
) -> tuple[date, dict[tuple[date, str], Decimal], dict[str, list[date]]]:
    """Load exchange_rates.csv with thread-safe mtime caching."""
    global _fx_cache_key, _fx_cache_value
    csv_path = external_dir / "exchange_rates.csv"
    if not csv_path.is_file():
        today = datetime.now(timezone.utc).date()
        return today, {}, {}

    mtime_ns = csv_path.stat().st_mtime_ns
    cache_key = (str(csv_path.resolve()), mtime_ns)
    with _fx_cache_lock:
        if _fx_cache_key == cache_key and _fx_cache_value is not None:
            return _fx_cache_value

        rates: dict[tuple[date, str], Decimal] = {}
        dates_by_ccy: dict[str, list[date]] = {}
        latest_date: date | None = None

        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                raw_date = (row.get("rate_date") or "").strip()
                ccy = (row.get("currency_code") or "").strip().upper()
                raw_rate = (row.get("rate_to_vnd") or "").strip()
                if not raw_date or not ccy or not raw_rate:
                    continue
                parsed_date = date.fromisoformat(raw_date)
                parsed_rate = Decimal(raw_rate)
                rates[(parsed_date, ccy)] = parsed_rate
                dates_by_ccy.setdefault(ccy, []).append(parsed_date)
                if latest_date is None or parsed_date > latest_date:
                    latest_date = parsed_date

        for ccy, date_list in dates_by_ccy.items():
            dates_by_ccy[ccy] = sorted(set(date_list))

        effective_latest = latest_date or datetime.now(timezone.utc).date()
        loaded = (effective_latest, rates, dates_by_ccy)
        _fx_cache_key = cache_key
        _fx_cache_value = loaded
        return loaded


def _resolve_order_date_and_fx(
    requested_order_date: datetime | None,
    currency_code: str,
    external_dir: Path,
) -> tuple[datetime, Decimal]:
    """Clamp default order_date to latest available FX date and resolve rate_to_vnd."""
    latest_fx_date, rates, dates_by_ccy = _load_fx_rates(external_dir)

    if requested_order_date is None:
        now_utc = datetime.now(timezone.utc)
        eff_date = min(now_utc.date(), latest_fx_date)
        order_dt = datetime.combine(eff_date, now_utc.timetz())
    else:
        order_dt = (
            requested_order_date.replace(tzinfo=timezone.utc)
            if requested_order_date.tzinfo is None
            else requested_order_date.astimezone(timezone.utc)
        )

    ccy = currency_code.upper()
    if ccy == "VND":
        return order_dt, Decimal("1.0000")

    target_date = order_dt.date()
    exact = rates.get((target_date, ccy))
    if exact is not None:
        return order_dt, exact

    available_dates = dates_by_ccy.get(ccy, [])
    if available_dates:
        idx = bisect_right(available_dates, target_date) - 1
        fallback_date = available_dates[idx] if idx >= 0 else available_dates[0]
        return order_dt, rates[(fallback_date, ccy)]

    return order_dt, _DEFAULT_FX_FALLBACK[ccy]


def _compute_allocation_weights(promo_ids: list[int]) -> list[tuple[int, Decimal]]:
    """Deduplicate promo_ids preserving order and distribute weights summing to 1.0000."""
    unique_ids = list(dict.fromkeys(promo_ids))
    k = len(unique_ids)
    if k == 0:
        return []
    base = (Decimal("1.0000") / Decimal(k)).quantize(_QUANT_4, rounding=ROUND_DOWN)
    last_weight = Decimal("1.0000") - base * (k - 1)
    return [
        (pid, last_weight if idx == k - 1 else base)
        for idx, pid in enumerate(unique_ids)
    ]


def _clean_optional_text(value: str | None, field_name: str) -> str | None:
    """Strip optional string input and reject blank values with HTTP 422."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail=f"{field_name} cannot be blank")
    return cleaned


@router.get("/catalog", response_model=ShopCatalogResponse)
def get_shop_catalog(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    include_discontinued: bool = Query(default=False),
    oltp_conn: psycopg.Connection = Depends(get_oltp_conn),
) -> ShopCatalogResponse:
    """Return storefront products (with filters), customers, employees, and active promotions."""
    cat_rows = oltp_conn.execute(
        "SELECT name FROM public.categories ORDER BY id ASC"
    ).fetchall()
    categories = [r[0] for r in cat_rows]

    conditions: list[str] = []
    params: list[object] = []

    if not include_discontinued:
        conditions.append("p.is_discontinued = FALSE")
    if category is not None and category.strip():
        conditions.append("LOWER(c.name) = LOWER(%s)")
        params.append(category.strip())
    if search is not None and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append("(p.name ILIKE %s OR p.sku ILIKE %s OR p.brand ILIKE %s)")
        params.extend([pattern, pattern, pattern])

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    prod_rows = oltp_conn.execute(
        f"""
        SELECT p.id, p.sku, p.name, p.brand,
               c.name AS category_name,
               s.name AS subcategory_name,
               sup.name AS supplier_name,
               p.list_price_vnd, p.unit_cost_vnd, p.is_discontinued,
               COALESCE(inv.stock_on_hand, 0)::INT AS stock_on_hand
        FROM public.products p
        JOIN public.subcategories s ON p.subcategory_id = s.id
        JOIN public.categories c ON s.category_id = c.id
        JOIN public.suppliers sup ON p.supplier_id = sup.id
        LEFT JOIN (
            SELECT product_id, COALESCE(SUM(quantity_on_hand), 0) AS stock_on_hand
            FROM public.inventory_balances
            GROUP BY product_id
        ) inv ON inv.product_id = p.id
        {where_sql}
        ORDER BY p.id ASC
        """,
        params,
    ).fetchall()

    products = [
        ShopProductItem(
            id=r[0],
            sku=r[1],
            name=r[2],
            brand=r[3],
            category_name=r[4],
            subcategory_name=r[5],
            supplier_name=r[6],
            list_price_vnd=float(r[7]),
            unit_cost_vnd=float(r[8]),
            is_discontinued=bool(r[9]),
            stock_on_hand=int(r[10]),
        )
        for r in prod_rows
    ]

    cust_rows = oltp_conn.execute(
        """
        SELECT id, customer_code, full_name, email, phone, customer_type,
               age_group, profession, industry, company_size,
               customer_segment, loyalty_tier, city_name, province_name, country_name
        FROM public.customers
        ORDER BY id ASC
        """
    ).fetchall()
    customers = [
        ShopCustomerItem(
            id=r[0],
            customer_code=r[1],
            full_name=r[2],
            email=r[3],
            phone=r[4],
            customer_type=r[5],
            age_group=r[6],
            profession=r[7],
            industry=r[8],
            company_size=r[9],
            customer_segment=r[10],
            loyalty_tier=r[11],
            city_name=r[12],
            province_name=r[13],
            country_name=r[14],
        )
        for r in cust_rows
    ]

    emp_rows = oltp_conn.execute(
        """
        SELECT id, employee_code, full_name, role_title, manager_id, assigned_cities
        FROM public.employees
        ORDER BY id ASC
        """
    ).fetchall()
    employees = [
        ShopEmployeeItem(
            id=r[0],
            employee_code=r[1],
            full_name=r[2],
            role_title=r[3],
            manager_id=r[4],
            assigned_cities=list(r[5] or []),
        )
        for r in emp_rows
    ]

    promo_rows = oltp_conn.execute(
        """
        SELECT id, promo_code, promo_name, promo_type, discount_pct,
               start_date, end_date, is_active
        FROM public.promotions
        WHERE is_active = TRUE
        ORDER BY id ASC
        """
    ).fetchall()
    promotions = [
        ShopPromotionItem(
            id=r[0],
            promo_code=r[1],
            promo_name=r[2],
            promo_type=r[3],
            discount_pct=float(r[4]),
            start_date=r[5],
            end_date=r[6],
            is_active=bool(r[7]),
        )
        for r in promo_rows
    ]

    return ShopCatalogResponse(
        categories=categories,
        products=products,
        customers=customers,
        employees=employees,
        promotions=promotions,
    )


@router.post("/orders", response_model=CreateOrderResponse, status_code=201)
def create_shop_order(
    req: CreateOrderRequest,
    oltp_conn: psycopg.Connection = Depends(get_oltp_conn),
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> CreateOrderResponse:
    """Create an OLTP order atomically with inventory locking, FX conversion, and promo split."""
    shipping_city_in = _clean_optional_text(req.shipping_city, "shipping_city")
    shipping_province_in = _clean_optional_text(req.shipping_province, "shipping_province")
    shipping_country_in = _clean_optional_text(req.shipping_country, "shipping_country")

    if shipping_city_in is None and (
        shipping_province_in is not None or shipping_country_in is not None
    ):
        raise HTTPException(
            status_code=422,
            detail="shipping_province and shipping_country overrides require shipping_city",
        )

    resolved_shipping: tuple[str, str, str] | None = None
    if shipping_city_in is not None:
        if shipping_province_in is None:
            geo_params: list[str] = [shipping_city_in]
            country_filter = ""
            if shipping_country_in is not None:
                country_filter = "AND LOWER(country_name) = LOWER(%s)"
                geo_params.append(shipping_country_in)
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
                        f"Unknown shipping_city {shipping_city_in!r}; "
                        "provide shipping_province explicitly"
                    ),
                )
            resolved_shipping = (str(geo_row[0]), str(geo_row[1]), str(geo_row[2]))
        else:
            resolved_shipping = (
                shipping_city_in,
                shipping_province_in,
                shipping_country_in or "",
            )

    settings = get_settings()
    promo_weights = _compute_allocation_weights(req.promotion_ids)
    unique_promo_ids = [pid for pid, _ in promo_weights]

    with oltp_conn.transaction():
        cust_row = oltp_conn.execute(
            """
            SELECT city_name, province_name, country_name
            FROM public.customers
            WHERE id = %s
            """,
            (req.customer_id,),
        ).fetchone()
        if cust_row is None:
            raise HTTPException(status_code=404, detail=f"Customer {req.customer_id} not found")

        emp_row = oltp_conn.execute(
            "SELECT id FROM public.employees WHERE id = %s",
            (req.employee_id,),
        ).fetchone()
        if emp_row is None:
            raise HTTPException(status_code=404, detail=f"Employee {req.employee_id} not found")

        requested_prod_ids = sorted({item.product_id for item in req.items})
        prod_rows = oltp_conn.execute(
            """
            SELECT id, sku, list_price_vnd, is_discontinued
            FROM public.products
            WHERE id = ANY(%s)
            """,
            (requested_prod_ids,),
        ).fetchall()
        prod_map: dict[int, tuple[str, Decimal, bool]] = {
            int(r[0]): (str(r[1]), Decimal(r[2]), bool(r[3])) for r in prod_rows
        }
        for pid in requested_prod_ids:
            if pid not in prod_map:
                raise HTTPException(status_code=404, detail=f"Product {pid} not found")
            sku, _, is_discontinued = prod_map[pid]
            if is_discontinued:
                raise HTTPException(
                    status_code=422,
                    detail=f"Product {pid} ({sku}) is discontinued",
                )

        discount_rate = Decimal("0.0000")
        if unique_promo_ids:
            promo_rows = oltp_conn.execute(
                """
                SELECT id, discount_pct, is_active
                FROM public.promotions
                WHERE id = ANY(%s)
                """,
                (unique_promo_ids,),
            ).fetchall()
            promo_map: dict[int, tuple[Decimal, bool]] = {
                int(r[0]): (Decimal(r[1]), bool(r[2])) for r in promo_rows
            }
            for pid in unique_promo_ids:
                if pid not in promo_map:
                    raise HTTPException(status_code=404, detail=f"Promotion {pid} not found")
                _, is_active = promo_map[pid]
                if not is_active:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Promotion {pid} is inactive",
                    )
            total_pct = sum(promo_map[pid][0] for pid in unique_promo_ids)
            discount_rate = min(_MAX_DISCOUNT, total_pct).quantize(
                _QUANT_4, rounding=ROUND_HALF_UP
            )

        required_qty: dict[int, int] = {}
        for item in req.items:
            required_qty[item.product_id] = required_qty.get(item.product_id, 0) + item.quantity

        for pid in sorted(required_qty.keys()):
            need = required_qty[pid]
            inv_rows = oltp_conn.execute(
                """
                SELECT warehouse_id, quantity_on_hand
                FROM public.inventory_balances
                WHERE product_id = %s
                ORDER BY quantity_on_hand DESC, warehouse_id ASC
                FOR UPDATE
                """,
                (pid,),
            ).fetchall()
            available = sum(int(r[1]) for r in inv_rows)
            if available < need:
                sku = prod_map[pid][0]
                raise HTTPException(
                    status_code=409,
                    detail=f"Insufficient stock for product {pid} ({sku}): requested {need}, available {available}",
                )

            remaining = need
            for warehouse_id, on_hand in inv_rows:
                if remaining <= 0:
                    break
                deduct = min(int(on_hand), remaining)
                if deduct > 0:
                    oltp_conn.execute(
                        """
                        UPDATE public.inventory_balances
                        SET quantity_on_hand = quantity_on_hand - %s,
                            updated_at = NOW()
                        WHERE warehouse_id = %s AND product_id = %s
                        """,
                        (deduct, int(warehouse_id), pid),
                    )
                    remaining -= deduct

        order_dt, rate_to_vnd = _resolve_order_date_and_fx(
            req.order_date,
            req.currency_code,
            settings.external_data_dir,
        )
        ship_date = (
            order_dt + timedelta(days=1)
            if req.status in ("SHIPPED", "COMPLETED")
            else None
        )
        freight_amount_orig = (
            Decimal("0.00")
            if req.channel_code == "POS"
            else _FREIGHT_BY_CURRENCY[req.currency_code]
        )
        order_no = f"ORD-{order_dt.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

        if resolved_shipping is not None:
            shipping_city, shipping_province, resolved_country = resolved_shipping
            shipping_country = resolved_country or str(cust_row[2])
        else:
            shipping_city = str(cust_row[0])
            shipping_province = str(cust_row[1])
            shipping_country = str(cust_row[2])

        inserted_order = oltp_conn.execute(
            """
            INSERT INTO public.orders (
                order_no, customer_id, employee_id, channel_code,
                order_date, ship_date, status, currency_code,
                shipping_city, shipping_province, shipping_country,
                freight_amount_orig, created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, NOW(), NOW()
            )
            RETURNING id
            """,
            (
                order_no,
                req.customer_id,
                req.employee_id,
                req.channel_code,
                order_dt,
                ship_date,
                req.status,
                req.currency_code,
                shipping_city,
                shipping_province,
                shipping_country,
                freight_amount_orig,
            ),
        ).fetchone()
        assert inserted_order is not None
        order_id = int(inserted_order[0])

        subtotal_orig = Decimal("0.00")
        discount_orig = Decimal("0.00")

        for line_no, item in enumerate(req.items, start=1):
            list_price_vnd = prod_map[item.product_id][1]
            unit_price_orig = (
                list_price_vnd
                if req.currency_code == "VND"
                else (list_price_vnd / rate_to_vnd).quantize(_QUANT_2, rounding=ROUND_HALF_UP)
            )
            line_gross = (unit_price_orig * Decimal(item.quantity)).quantize(
                _QUANT_2, rounding=ROUND_HALF_UP
            )
            line_discount = (line_gross * discount_rate).quantize(
                _QUANT_2, rounding=ROUND_HALF_UP
            )
            subtotal_orig += line_gross
            discount_orig += line_discount

            oltp_conn.execute(
                """
                INSERT INTO public.order_items (
                    order_id, line_no, product_id, quantity,
                    unit_price_orig, discount_rate, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
                """,
                (
                    order_id,
                    line_no,
                    item.product_id,
                    item.quantity,
                    unit_price_orig,
                    discount_rate,
                ),
            )

            if promo_weights:
                with oltp_conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO public.order_promotions (
                            order_id, line_no, promotion_id, allocation_weight
                        ) VALUES (%s, %s, %s, %s)
                        """,
                        [
                            (order_id, line_no, promo_id, weight)
                            for promo_id, weight in promo_weights
                        ],
                    )

        total_orig = (subtotal_orig - discount_orig + freight_amount_orig).quantize(
            _QUANT_2, rounding=ROUND_HALF_UP
        )

    return CreateOrderResponse(
        order_id=order_id,
        order_no=order_no,
        status=req.status,
        currency_code=req.currency_code,
        exchange_rate_to_vnd=float(rate_to_vnd),
        order_date=order_dt,
        subtotal_orig=float(subtotal_orig),
        discount_orig=float(discount_orig),
        freight_amount_orig=float(freight_amount_orig),
        total_orig=float(total_orig),
        line_count=len(req.items),
        promotion_count=len(promo_weights),
    )
