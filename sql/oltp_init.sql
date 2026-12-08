-- ============================================================================
-- DATABASE: techretail_oltp (Schema: public)
-- ============================================================================

CREATE TABLE public.categories (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) NOT NULL UNIQUE,
    description     TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.subcategories (
    id              SERIAL PRIMARY KEY,
    category_id     INT NOT NULL REFERENCES public.categories(id),
    name            VARCHAR(100) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (category_id, name)
);

CREATE TABLE public.suppliers (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(150) NOT NULL UNIQUE,
    origin_country  VARCHAR(80) NOT NULL,
    origin_region   VARCHAR(80) NOT NULL,
    contact_email   VARCHAR(150) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.products (
    id              SERIAL PRIMARY KEY,
    sku             VARCHAR(40) NOT NULL UNIQUE,
    name            VARCHAR(200) NOT NULL,
    brand           VARCHAR(100) NOT NULL,
    subcategory_id  INT NOT NULL REFERENCES public.subcategories(id),
    supplier_id     INT NOT NULL REFERENCES public.suppliers(id),
    list_price_vnd  NUMERIC(14, 2) NOT NULL CHECK (list_price_vnd > 0),
    unit_cost_vnd   NUMERIC(14, 2) NOT NULL CHECK (unit_cost_vnd >= 0),
    is_discontinued BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.customers (
    id               SERIAL PRIMARY KEY,
    customer_code    VARCHAR(32) NOT NULL UNIQUE,
    full_name        VARCHAR(150) NOT NULL,
    email            VARCHAR(150) NOT NULL UNIQUE,
    phone            VARCHAR(30) NOT NULL,
    customer_type    VARCHAR(10) NOT NULL CHECK (customer_type IN ('B2C', 'B2B')),
    -- B2C attributes
    age_group        VARCHAR(30),
    profession       VARCHAR(80),
    -- B2B attributes
    industry         VARCHAR(80),
    company_size     VARCHAR(40),
    -- Shared analytical attributes
    customer_segment VARCHAR(50) NOT NULL,
    loyalty_tier     VARCHAR(30) NOT NULL CHECK (loyalty_tier IN ('STANDARD', 'SILVER', 'GOLD', 'PLATINUM')),
    city_name        VARCHAR(100) NOT NULL,
    province_name    VARCHAR(100) NOT NULL,
    country_name     VARCHAR(80) NOT NULL DEFAULT 'Vietnam',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_oltp_customer_b2c CHECK (
        customer_type <> 'B2C' OR (
            age_group IS NOT NULL AND profession IS NOT NULL
            AND industry IS NULL AND company_size IS NULL
        )
    ),
    CONSTRAINT chk_oltp_customer_b2b CHECK (
        customer_type <> 'B2B' OR (
            industry IS NOT NULL AND company_size IS NOT NULL
            AND age_group IS NULL AND profession IS NULL
        )
    )
);

CREATE TABLE public.employees (
    id              SERIAL PRIMARY KEY,
    employee_code   VARCHAR(32) NOT NULL UNIQUE,
    full_name       VARCHAR(150) NOT NULL,
    role_title      VARCHAR(100) NOT NULL,
    manager_id      INT REFERENCES public.employees(id),
    hire_date       DATE NOT NULL,
    assigned_cities TEXT[] NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.warehouses (
    id              SERIAL PRIMARY KEY,
    warehouse_code  VARCHAR(32) NOT NULL UNIQUE,
    name            VARCHAR(150) NOT NULL,
    city_name       VARCHAR(100) NOT NULL,
    province_name   VARCHAR(100) NOT NULL,
    country_name    VARCHAR(80) NOT NULL DEFAULT 'Vietnam',
    capacity_units  INT NOT NULL CHECK (capacity_units > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.promotions (
    id              SERIAL PRIMARY KEY,
    promo_code      VARCHAR(40) NOT NULL UNIQUE,
    promo_name      VARCHAR(150) NOT NULL,
    promo_type      VARCHAR(50) NOT NULL CHECK (promo_type IN ('SEASONAL', 'VOUCHER', 'B2B_CONTRACT', 'FLASH_SALE')),
    discount_pct    NUMERIC(5, 4) NOT NULL CHECK (discount_pct >= 0 AND discount_pct <= 0.80),
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (end_date >= start_date)
);

CREATE TABLE public.orders (
    id                  BIGSERIAL PRIMARY KEY,
    order_no            VARCHAR(32) NOT NULL UNIQUE,
    customer_id         INT NOT NULL REFERENCES public.customers(id),
    employee_id         INT NOT NULL REFERENCES public.employees(id),
    channel_code        VARCHAR(20) NOT NULL CHECK (channel_code IN ('WEB', 'MOBILE', 'B2B_PORTAL', 'POS')),
    order_date          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ship_date           TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL CHECK (status IN ('PENDING', 'PAID', 'SHIPPED', 'COMPLETED', 'CANCELLED')),
    currency_code       CHAR(3) NOT NULL CHECK (currency_code IN ('VND', 'USD', 'EUR')),
    shipping_city       VARCHAR(100) NOT NULL,
    shipping_province   VARCHAR(100) NOT NULL,
    shipping_country    VARCHAR(80) NOT NULL DEFAULT 'Vietnam',
    freight_amount_orig NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (freight_amount_orig >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.order_items (
    id              BIGSERIAL PRIMARY KEY,
    order_id        BIGINT NOT NULL REFERENCES public.orders(id) ON DELETE CASCADE,
    line_no         SMALLINT NOT NULL CHECK (line_no > 0),
    product_id      INT NOT NULL REFERENCES public.products(id),
    quantity        INT NOT NULL CHECK (quantity > 0),
    unit_price_orig NUMERIC(14, 2) NOT NULL CHECK (unit_price_orig >= 0),
    discount_rate   NUMERIC(5, 4) NOT NULL DEFAULT 0 CHECK (discount_rate >= 0 AND discount_rate <= 1),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (order_id, line_no)
);

CREATE TABLE public.order_promotions (
    order_id          BIGINT NOT NULL,
    line_no           SMALLINT NOT NULL,
    promotion_id      INT NOT NULL REFERENCES public.promotions(id),
    allocation_weight NUMERIC(5, 4) NOT NULL CHECK (allocation_weight > 0 AND allocation_weight <= 1),
    PRIMARY KEY (order_id, line_no, promotion_id),
    FOREIGN KEY (order_id, line_no) REFERENCES public.order_items(order_id, line_no) ON DELETE CASCADE
);

CREATE TABLE public.inventory_balances (
    warehouse_id      INT NOT NULL REFERENCES public.warehouses(id),
    product_id        INT NOT NULL REFERENCES public.products(id),
    quantity_on_hand  INT NOT NULL CHECK (quantity_on_hand >= 0),
    quantity_reserved INT NOT NULL DEFAULT 0 CHECK (quantity_reserved >= 0),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (warehouse_id, product_id)
);

-- Indexes phục vụ OLTP API & ETL Incremental Watermark
CREATE INDEX idx_oltp_orders_updated_at ON public.orders(updated_at);
CREATE INDEX idx_oltp_order_items_updated_at ON public.order_items(updated_at);
CREATE INDEX idx_oltp_customers_updated_at ON public.customers(updated_at);
CREATE INDEX idx_oltp_products_updated_at ON public.products(updated_at);
