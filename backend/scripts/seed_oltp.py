"""Idempotent OLTP operational seeder for all 12 tables in techretail_oltp.public."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import random

from app.db import close_pools, get_oltp_pool
from scripts.reference_data import (
    CATEGORIES,
    EMPLOYEES,
    GEO_BY_CITY,
    GEO_REGIONS,
    PRODUCTS,
    PROMOTIONS,
    SUBCATEGORIES,
    SUPPLIERS,
    WAREHOUSES,
)


@dataclass(frozen=True)
class CustomerSpec:
    id: int
    customer_code: str
    full_name: str
    email: str
    phone: str
    customer_type: str
    age_group: str | None
    profession: str | None
    industry: str | None
    company_size: str | None
    customer_segment: str
    loyalty_tier: str
    city_name: str
    province_name: str
    country_name: str


@dataclass(frozen=True)
class InventoryBalanceSpec:
    warehouse_id: int
    product_id: int
    quantity_on_hand: int
    quantity_reserved: int


@dataclass(frozen=True)
class OrderSpec:
    id: int
    order_no: str
    customer_id: int
    employee_id: int
    channel_code: str
    order_date: datetime
    ship_date: datetime | None
    status: str
    currency_code: str
    shipping_city: str
    shipping_province: str
    shipping_country: str
    freight_amount_orig: Decimal


@dataclass(frozen=True)
class OrderItemSpec:
    id: int
    order_id: int
    line_no: int
    product_id: int
    quantity: int
    unit_price_orig: Decimal
    discount_rate: Decimal


@dataclass(frozen=True)
class OrderPromotionSpec:
    order_id: int
    line_no: int
    promotion_id: int
    allocation_weight: Decimal


SERIAL_TABLES: tuple[str, ...] = (
    "categories",
    "subcategories",
    "suppliers",
    "products",
    "customers",
    "employees",
    "warehouses",
    "promotions",
    "orders",
    "order_items",
)

ALL_OLTP_TABLES: tuple[str, ...] = (
    "categories",
    "subcategories",
    "suppliers",
    "products",
    "customers",
    "employees",
    "warehouses",
    "promotions",
    "inventory_balances",
    "orders",
    "order_items",
    "order_promotions",
)


def build_customers() -> tuple[CustomerSpec, ...]:
    """Build 40 deterministic customers: 20 B2C (id 1..20) and 20 B2B (id 21..40)."""
    b2c_names = (
        "Nguyễn Minh Anh",
        "Trần Gia Bảo",
        "Lê Thảo Nhi",
        "Phạm Đức Duy",
        "Hoàng Khánh Linh",
        "Vũ Nhật Minh",
        "Đặng Bảo Châu",
        "Bùi Quang Khải",
        "Đỗ Hải Yến",
        "Ngô Tuấn Kiệt",
        "Võ Ngọc Hân",
        "Dương Anh Khoa",
        "Trịnh Thanh Trúc",
        "Lý Hoàng Long",
        "Huỳnh Mai Phương",
        "Phan Trung Hiếu",
        "Tạ Hồng Nhung",
        "Mai Tiến Dũng",
        "Châu Minh Thư",
        "Đinh Quốc Huy",
    )
    age_groups = ("18-24", "25-34", "35-44", "45-54", "55+")
    professions = (
        "Software Engineer",
        "Designer",
        "Student",
        "Manager",
        "Doctor",
        "Lecturer",
    )
    b2c_segments = ("Mass Retail", "Tech Enthusiast", "VIP Consumer")
    b2c_tiers = ("STANDARD", "SILVER", "GOLD", "PLATINUM")

    b2b_companies = (
        "Công ty TNHH Công nghệ Sao Việt",
        "Tập đoàn Phần mềm Đông Á",
        "Công ty CP Sản xuất Tân Tiến",
        "Bệnh viện Đa khoa An Sinh",
        "Hệ thống Giáo dục Trí Việt",
        "Công ty Logistics Cửu Long",
        "Ngân hàng Số Thịnh Vượng",
        "Công ty CP Tự động hóa Bách Khoa",
        "Chuỗi Bán lẻ Phương Nam",
        "Tập đoàn Viễn thông Hải Vân",
        "Công ty TNHH Dược phẩm Bảo Minh",
        "Công ty CP Cơ khí Sông Hồng",
        "Viện Nghiên cứu AI Mekong",
        "Công ty Fintech Đất Việt",
        "Tập đoàn Năng lượng Xanh",
        "Công ty CP Thương mại Bình Minh",
        "Trung tâm Đào tạo Quốc tế Á Âu",
        "Công ty TNHH Thiết bị Y tế Nam Á",
        "Công ty CP Đầu tư Hạ tầng Việt",
        "Công ty Giải pháp Số Toàn Cầu",
    )
    industries = (
        "Technology",
        "Finance",
        "Manufacturing",
        "Healthcare",
        "Education",
        "Retail",
    )
    company_sizes = (
        "Startup (<50)",
        "SMB (50-250)",
        "Mid-Market (250-1000)",
        "Enterprise (1000+)",
    )
    b2b_segments = ("SMB Corporate", "Enterprise Account")
    b2b_tiers = ("SILVER", "GOLD", "PLATINUM")

    customers: list[CustomerSpec] = [
        CustomerSpec(
            id=1,
            customer_code="CUST-B2C-001",
            full_name=b2c_names[0],
            email="minh.anh@techretail.demo",
            phone="0901000001",
            customer_type="B2C",
            age_group="25-34",
            profession="Software Engineer",
            industry=None,
            company_size=None,
            customer_segment="Tech Enthusiast",
            loyalty_tier="SILVER",
            city_name="Hà Nội",
            province_name="Hà Nội",
            country_name="Vietnam",
        )
    ]

    for idx in range(2, 21):
        geo = GEO_REGIONS[(idx - 1) % len(GEO_REGIONS)]
        customers.append(
            CustomerSpec(
                id=idx,
                customer_code=f"CUST-B2C-{idx:03d}",
                full_name=b2c_names[idx - 1],
                email=f"b2c.{idx:03d}@techretail.demo",
                phone=f"0901{idx:06d}",
                customer_type="B2C",
                age_group=age_groups[(idx - 1) % len(age_groups)],
                profession=professions[(idx - 1) % len(professions)],
                industry=None,
                company_size=None,
                customer_segment=b2c_segments[(idx - 1) % len(b2c_segments)],
                loyalty_tier=b2c_tiers[(idx - 1) % len(b2c_tiers)],
                city_name=geo.city_name,
                province_name=geo.province_name,
                country_name=geo.country_name,
            )
        )

    for offset in range(1, 21):
        cust_id = 20 + offset
        geo = GEO_REGIONS[(offset * 2 - 1) % len(GEO_REGIONS)]
        customers.append(
            CustomerSpec(
                id=cust_id,
                customer_code=f"CUST-B2B-{offset:03d}",
                full_name=b2b_companies[offset - 1],
                email=f"b2b.{offset:03d}@corp.techretail.demo",
                phone=f"0902{offset:06d}",
                customer_type="B2B",
                age_group=None,
                profession=None,
                industry=industries[(offset - 1) % len(industries)],
                company_size=company_sizes[(offset - 1) % len(company_sizes)],
                customer_segment=b2b_segments[(offset - 1) % len(b2b_segments)],
                loyalty_tier=b2b_tiers[(offset - 1) % len(b2b_tiers)],
                city_name=geo.city_name,
                province_name=geo.province_name,
                country_name=geo.country_name,
            )
        )

    return tuple(customers)


def build_inventory_balances() -> tuple[InventoryBalanceSpec, ...]:
    """Build deterministic initial stock across all 4 warehouses x 30 SKUs."""
    rng = random.Random(20261210)
    balances: list[InventoryBalanceSpec] = []
    for warehouse in WAREHOUSES:
        for product in PRODUCTS:
            qty_on_hand = rng.randint(60, 250)
            qty_reserved = rng.randint(0, 15)
            balances.append(
                InventoryBalanceSpec(
                    warehouse_id=warehouse.id,
                    product_id=product.id,
                    quantity_on_hand=qty_on_hand,
                    quantity_reserved=qty_reserved,
                )
            )
    return tuple(balances)


def _convert_price(list_price_vnd: Decimal, currency_code: str) -> Decimal:
    if currency_code == "VND":
        return list_price_vnd.quantize(Decimal("0.01"))
    if currency_code == "USD":
        return (list_price_vnd / Decimal("25000")).quantize(Decimal("0.01"))
    if currency_code == "EUR":
        return (list_price_vnd / Decimal("27000")).quantize(Decimal("0.01"))
    raise ValueError(f"Unsupported currency_code: {currency_code}")


def build_orders_items_and_promotions(
    customers: tuple[CustomerSpec, ...],
) -> tuple[
    tuple[OrderSpec, ...],
    tuple[OrderItemSpec, ...],
    tuple[OrderPromotionSpec, ...],
]:
    """Build 30 starter orders covering currencies, channels, statuses, and 0..3 M:N promos."""
    customers_by_id = {c.id: c for c in customers}
    currencies = ("VND",) * 20 + ("USD",) * 6 + ("EUR",) * 4
    channels = ("WEB", "MOBILE", "B2B_PORTAL", "POS")
    statuses = (
        ("COMPLETED",) * 18
        + ("SHIPPED",) * 7
        + ("PAID",) * 2
        + ("PENDING",) * 1
        + ("CANCELLED",) * 2
    )
    promo_ids = tuple(p.id for p in PROMOTIONS)
    promo_discount_by_id = {p.id: p.discount_pct for p in PROMOTIONS}

    orders: list[OrderSpec] = []
    order_items: list[OrderItemSpec] = []
    order_promotions: list[OrderPromotionSpec] = []
    item_id_seq = 1
    global_item_idx = 0

    start_day = date(2025, 1, 15)

    for idx in range(30):
        order_id = idx + 1
        order_day = start_day + timedelta(days=round(idx * 689 / 29))
        order_dt = datetime(order_day.year, order_day.month, order_day.day, 10, 0, 0, tzinfo=timezone.utc)

        if order_id == 1:
            channel_code = "WEB"
            customer_id = 1
        else:
            channel_code = channels[idx % len(channels)]
            if channel_code == "B2B_PORTAL":
                customer_id = 21 + (idx % 20)
            else:
                customer_id = 1 + (idx % 20)

        customer = customers_by_id[customer_id]
        geo = GEO_BY_CITY[customer.city_name]
        employee_id = (idx % len(EMPLOYEES)) + 1
        currency_code = currencies[idx]
        status = statuses[idx]
        ship_dt = (
            order_dt + timedelta(days=2)
            if status in ("COMPLETED", "SHIPPED")
            else None
        )

        if channel_code == "POS":
            freight = Decimal("0.00")
        elif currency_code == "VND":
            freight = Decimal("35000.00")
        elif currency_code == "USD":
            freight = Decimal("12.00")
        else:
            freight = Decimal("10.00")

        orders.append(
            OrderSpec(
                id=order_id,
                order_no=f"ORD-{order_day.year}-{order_id:04d}",
                customer_id=customer_id,
                employee_id=employee_id,
                channel_code=channel_code,
                order_date=order_dt,
                ship_date=ship_dt,
                status=status,
                currency_code=currency_code,
                shipping_city=geo.city_name,
                shipping_province=geo.province_name,
                shipping_country=geo.country_name,
                freight_amount_orig=freight,
            )
        )

        line_count = 2 if order_id == 1 else (1 + (idx % 3))
        for line_no in range(1, line_count + 1):
            if order_id == 1 and line_no == 1:
                product = PRODUCTS[0]
            else:
                product = PRODUCTS[(idx * 3 + line_no - 1) % len(PRODUCTS)]

            quantity = 1 if (order_id == 1 and line_no == 1) else (1 + ((idx + line_no) % 3))
            unit_price_orig = _convert_price(product.list_price_vnd, currency_code)

            promo_pattern = global_item_idx % 5
            if promo_pattern == 0:
                chosen_promos: list[tuple[int, Decimal]] = []
            elif promo_pattern in (1, 2):
                p1 = promo_ids[global_item_idx % len(promo_ids)]
                chosen_promos = [(p1, Decimal("1.0000"))]
            elif promo_pattern == 3:
                p1 = promo_ids[global_item_idx % len(promo_ids)]
                p2 = promo_ids[(global_item_idx + 1) % len(promo_ids)]
                chosen_promos = [(p1, Decimal("0.5000")), (p2, Decimal("0.5000"))]
            else:
                p1 = promo_ids[global_item_idx % len(promo_ids)]
                p2 = promo_ids[(global_item_idx + 1) % len(promo_ids)]
                p3 = promo_ids[(global_item_idx + 2) % len(promo_ids)]
                chosen_promos = [
                    (p1, Decimal("0.3333")),
                    (p2, Decimal("0.3333")),
                    (p3, Decimal("0.3334")),
                ]

            if chosen_promos:
                weighted_discount = sum(
                    promo_discount_by_id[pid] * weight
                    for pid, weight in chosen_promos
                ).quantize(Decimal("0.0001"))
            else:
                weighted_discount = Decimal("0.0000")

            order_items.append(
                OrderItemSpec(
                    id=item_id_seq,
                    order_id=order_id,
                    line_no=line_no,
                    product_id=product.id,
                    quantity=quantity,
                    unit_price_orig=unit_price_orig,
                    discount_rate=weighted_discount,
                )
            )

            for promo_id, weight in chosen_promos:
                order_promotions.append(
                    OrderPromotionSpec(
                        order_id=order_id,
                        line_no=line_no,
                        promotion_id=promo_id,
                        allocation_weight=weight,
                    )
                )

            item_id_seq += 1
            global_item_idx += 1

    return tuple(orders), tuple(order_items), tuple(order_promotions)


def seed_oltp_database() -> dict[str, int]:
    """Idempotently seed all 12 OLTP tables and return live row counts."""
    customers = build_customers()
    inventory_balances = build_inventory_balances()
    orders, order_items, order_promotions = build_orders_items_and_promotions(customers)

    with get_oltp_pool().connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO public.categories (id, name, description)
                    VALUES (%s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [(c.id, c.name, c.description) for c in CATEGORIES],
                )
                cur.executemany(
                    """
                    INSERT INTO public.subcategories (id, category_id, name)
                    VALUES (%s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [(s.id, s.category_id, s.name) for s in SUBCATEGORIES],
                )
                cur.executemany(
                    """
                    INSERT INTO public.suppliers (
                        id, name, origin_country, origin_region, contact_email
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (s.id, s.name, s.origin_country, s.origin_region, s.contact_email)
                        for s in SUPPLIERS
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.products (
                        id, sku, name, brand, subcategory_id, supplier_id,
                        list_price_vnd, unit_cost_vnd, is_discontinued
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (
                            p.id,
                            p.sku,
                            p.name,
                            p.brand,
                            p.subcategory_id,
                            p.supplier_id,
                            p.list_price_vnd,
                            p.unit_cost_vnd,
                            p.is_discontinued,
                        )
                        for p in PRODUCTS
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.customers (
                        id, customer_code, full_name, email, phone, customer_type,
                        age_group, profession, industry, company_size,
                        customer_segment, loyalty_tier,
                        city_name, province_name, country_name
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (
                            c.id,
                            c.customer_code,
                            c.full_name,
                            c.email,
                            c.phone,
                            c.customer_type,
                            c.age_group,
                            c.profession,
                            c.industry,
                            c.company_size,
                            c.customer_segment,
                            c.loyalty_tier,
                            c.city_name,
                            c.province_name,
                            c.country_name,
                        )
                        for c in customers
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.employees (
                        id, employee_code, full_name, role_title,
                        manager_id, hire_date, assigned_cities
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (
                            e.id,
                            e.employee_code,
                            e.full_name,
                            e.role_title,
                            e.manager_id,
                            e.hire_date,
                            list(e.assigned_cities),
                        )
                        for e in EMPLOYEES
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.warehouses (
                        id, warehouse_code, name, city_name, province_name,
                        country_name, capacity_units
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (
                            w.id,
                            w.warehouse_code,
                            w.name,
                            w.city_name,
                            w.province_name,
                            w.country_name,
                            w.capacity_units,
                        )
                        for w in WAREHOUSES
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.promotions (
                        id, promo_code, promo_name, promo_type,
                        discount_pct, start_date, end_date, is_active
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (
                            p.id,
                            p.promo_code,
                            p.promo_name,
                            p.promo_type,
                            p.discount_pct,
                            p.start_date,
                            p.end_date,
                            p.is_active,
                        )
                        for p in PROMOTIONS
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.inventory_balances (
                        warehouse_id, product_id, quantity_on_hand, quantity_reserved
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (warehouse_id, product_id) DO NOTHING
                    """,
                    [
                        (
                            b.warehouse_id,
                            b.product_id,
                            b.quantity_on_hand,
                            b.quantity_reserved,
                        )
                        for b in inventory_balances
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.orders (
                        id, order_no, customer_id, employee_id, channel_code,
                        order_date, ship_date, status, currency_code,
                        shipping_city, shipping_province, shipping_country,
                        freight_amount_orig
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (
                            o.id,
                            o.order_no,
                            o.customer_id,
                            o.employee_id,
                            o.channel_code,
                            o.order_date,
                            o.ship_date,
                            o.status,
                            o.currency_code,
                            o.shipping_city,
                            o.shipping_province,
                            o.shipping_country,
                            o.freight_amount_orig,
                        )
                        for o in orders
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.order_items (
                        id, order_id, line_no, product_id, quantity,
                        unit_price_orig, discount_rate
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [
                        (
                            oi.id,
                            oi.order_id,
                            oi.line_no,
                            oi.product_id,
                            oi.quantity,
                            oi.unit_price_orig,
                            oi.discount_rate,
                        )
                        for oi in order_items
                    ],
                )
                cur.executemany(
                    """
                    INSERT INTO public.order_promotions (
                        order_id, line_no, promotion_id, allocation_weight
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (order_id, line_no, promotion_id) DO NOTHING
                    """,
                    [
                        (op.order_id, op.line_no, op.promotion_id, op.allocation_weight)
                        for op in order_promotions
                    ],
                )

                for tbl in SERIAL_TABLES:
                    cur.execute(
                        f"SELECT setval(pg_get_serial_sequence('public.{tbl}', 'id'), "
                        f"GREATEST((SELECT COALESCE(MAX(id), 1) FROM public.{tbl}), 1), true)"
                    )

                counts: dict[str, int] = {}
                for tbl in ALL_OLTP_TABLES:
                    row = cur.execute(f"SELECT COUNT(*) FROM public.{tbl}").fetchone()
                    counts[tbl] = int(row[0]) if row is not None else 0

    return counts


def main() -> None:
    try:
        counts = seed_oltp_database()
        print(json.dumps(counts, indent=2))
    finally:
        close_pools()


if __name__ == "__main__":
    main()
