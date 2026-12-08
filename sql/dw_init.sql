-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: stg
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS stg;

CREATE TABLE stg.stg_geo_regions (
    batch_run_id    BIGINT NOT NULL,
    extracted_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    city_name       VARCHAR(100),
    province_name   VARCHAR(100),
    region_name     VARCHAR(100),
    country_name    VARCHAR(80),
    region_code     VARCHAR(20),
    population      INT
);

CREATE TABLE stg.stg_exchange_rates (
    batch_run_id    BIGINT NOT NULL,
    extracted_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    rate_date       DATE NOT NULL,
    currency_code   CHAR(3) NOT NULL,
    rate_to_vnd     NUMERIC(12, 4) NOT NULL
);

CREATE TABLE stg.stg_customers (
    batch_run_id     BIGINT NOT NULL,
    extracted_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    customer_id      INT NOT NULL,
    customer_code    VARCHAR(32) NOT NULL,
    full_name        VARCHAR(150) NOT NULL,
    email            VARCHAR(150) NOT NULL,
    phone            VARCHAR(30) NOT NULL,
    customer_type    VARCHAR(10) NOT NULL,
    age_group        VARCHAR(30),
    profession       VARCHAR(80),
    industry         VARCHAR(80),
    company_size     VARCHAR(40),
    customer_segment VARCHAR(50) NOT NULL,
    loyalty_tier     VARCHAR(30) NOT NULL,
    city_name        VARCHAR(100) NOT NULL,
    province_name    VARCHAR(100) NOT NULL,
    country_name     VARCHAR(80) NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_products (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    product_id        INT NOT NULL,
    sku               VARCHAR(40) NOT NULL,
    product_name      VARCHAR(200) NOT NULL,
    brand             VARCHAR(100) NOT NULL,
    subcategory_id    INT NOT NULL,
    subcategory_name  VARCHAR(100) NOT NULL,
    category_id       INT NOT NULL,
    category_name     VARCHAR(100) NOT NULL,
    category_desc     TEXT NOT NULL,
    supplier_id       INT NOT NULL,
    supplier_name     VARCHAR(150) NOT NULL,
    origin_country    VARCHAR(80) NOT NULL,
    origin_region     VARCHAR(80) NOT NULL,
    list_price_vnd    NUMERIC(14, 2) NOT NULL,
    unit_cost_vnd     NUMERIC(14, 2) NOT NULL,
    is_discontinued   BOOLEAN NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_employees (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    employee_id       INT NOT NULL,
    employee_code     VARCHAR(32) NOT NULL,
    full_name         VARCHAR(150) NOT NULL,
    role_title        VARCHAR(100) NOT NULL,
    manager_id        INT,
    hire_date         DATE NOT NULL,
    assigned_cities   TEXT[] NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_orders (
    batch_run_id        BIGINT NOT NULL,
    extracted_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    order_id            BIGINT NOT NULL,
    order_no            VARCHAR(32) NOT NULL,
    customer_id         INT NOT NULL,
    employee_id         INT NOT NULL,
    channel_code        VARCHAR(20) NOT NULL,
    order_date          TIMESTAMPTZ NOT NULL,
    ship_date           TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL,
    currency_code       CHAR(3) NOT NULL,
    shipping_city       VARCHAR(100) NOT NULL,
    shipping_province   VARCHAR(100) NOT NULL,
    shipping_country    VARCHAR(80) NOT NULL,
    freight_amount_orig NUMERIC(14, 2) NOT NULL,
    source_updated_at   TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_order_items (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    order_id          BIGINT NOT NULL,
    line_no           SMALLINT NOT NULL,
    product_id        INT NOT NULL,
    quantity          INT NOT NULL,
    unit_price_orig   NUMERIC(14, 2) NOT NULL,
    discount_rate     NUMERIC(5, 4) NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_order_promotions (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    order_id          BIGINT NOT NULL,
    line_no           SMALLINT NOT NULL,
    promotion_id      INT NOT NULL,
    allocation_weight NUMERIC(5, 4) NOT NULL
);

CREATE TABLE stg.stg_warehouse_stock (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    snapshot_date     DATE NOT NULL,
    warehouse_code    VARCHAR(32) NOT NULL,
    sku               VARCHAR(40) NOT NULL,
    quantity_on_hand  INT NOT NULL,
    quantity_reserved INT NOT NULL,
    units_received    INT NOT NULL,
    units_sold_day    INT NOT NULL
);

-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: dw
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS dw;

-- 1. Conformed Dimension: Time (Alternative Hierarchy: Calendar vs Fiscal)
CREATE TABLE dw.dim_time (
    time_key         INT PRIMARY KEY, -- YYYYMMDD; 0 = Unknown / Unshipped
    full_date        DATE UNIQUE,
    day_of_week      SMALLINT NOT NULL,
    day_name         VARCHAR(15) NOT NULL,
    day_of_month     SMALLINT NOT NULL,
    day_of_year      SMALLINT NOT NULL,
    week_of_year     SMALLINT NOT NULL,
    calendar_month   SMALLINT NOT NULL,
    month_name       VARCHAR(15) NOT NULL,
    calendar_quarter SMALLINT NOT NULL, -- 1..4
    calendar_semester SMALLINT NOT NULL, -- 1..2
    calendar_year    SMALLINT NOT NULL,
    is_weekend       BOOLEAN NOT NULL,
    -- Alternative Hierarchy: Fiscal Year (starts April 1)
    fiscal_month     SMALLINT NOT NULL, -- Apr = 1 .. Mar = 12
    fiscal_quarter   SMALLINT NOT NULL, -- 1..4
    fiscal_year      SMALLINT NOT NULL
);

-- 2. Conformed Dimension: Geography (Balanced Hierarchy flattened as Star Dim)
-- Path: City -> Province -> Region -> Country
CREATE TABLE dw.dim_geography (
    city_key      SERIAL PRIMARY KEY, -- 0 reserved for Unknown
    city_name     VARCHAR(100) NOT NULL,
    province_name VARCHAR(100) NOT NULL,
    region_name   VARCHAR(100) NOT NULL,
    region_code   VARCHAR(20) NOT NULL,
    country_name  VARCHAR(80) NOT NULL,
    population    INT NOT NULL DEFAULT 0,
    UNIQUE (city_name, province_name, country_name)
);

-- 3. Snowflaked Product Hierarchies (Balanced + Parallel Hierarchy)
CREATE TABLE dw.dim_category (
    category_key  SERIAL PRIMARY KEY,
    category_id   INT NOT NULL UNIQUE,
    category_name VARCHAR(100) NOT NULL,
    description   TEXT NOT NULL DEFAULT ''
);

CREATE TABLE dw.dim_subcategory (
    subcategory_key  SERIAL PRIMARY KEY,
    subcategory_id   INT NOT NULL UNIQUE,
    subcategory_name VARCHAR(100) NOT NULL,
    category_key     INT NOT NULL REFERENCES dw.dim_category(category_key)
);

CREATE TABLE dw.dim_supplier (
    supplier_key   SERIAL PRIMARY KEY,
    supplier_id    INT NOT NULL UNIQUE,
    supplier_name  VARCHAR(150) NOT NULL,
    origin_country VARCHAR(80) NOT NULL,
    origin_region  VARCHAR(80) NOT NULL
);

-- 4. Product Dimension (SCD Type 1 & Type 2 + Parallel Hierarchies)
-- Path A (Balanced): Product -> Subcategory -> Category
-- Path B (Parallel): Product -> Supplier -> OriginCountry -> OriginRegion
CREATE TABLE dw.dim_product (
    product_key     SERIAL PRIMARY KEY,
    product_id      INT NOT NULL,
    sku             VARCHAR(40) NOT NULL,
    product_name    VARCHAR(200) NOT NULL,
    brand           VARCHAR(100) NOT NULL,
    subcategory_key INT NOT NULL REFERENCES dw.dim_subcategory(subcategory_key),
    supplier_key    INT NOT NULL REFERENCES dw.dim_supplier(supplier_key),
    list_price_vnd  NUMERIC(14, 2) NOT NULL,
    unit_cost_vnd   NUMERIC(14, 2) NOT NULL,
    is_discontinued BOOLEAN NOT NULL DEFAULT FALSE,
    -- SCD Type 2 Tracking Columns
    effective_from  TIMESTAMPTZ NOT NULL,
    effective_to    TIMESTAMPTZ NOT NULL DEFAULT '9999-12-31 23:59:59+00',
    is_current      BOOLEAN NOT NULL DEFAULT TRUE,
    version_num     INT NOT NULL DEFAULT 1,
    row_hash        CHAR(64) NOT NULL
);
CREATE UNIQUE INDEX uq_dim_product_current ON dw.dim_product(product_id) WHERE is_current = TRUE;

-- 5. Customer Dimension (Generalized Hierarchy B2C/B2B + SCD Type 1 & Type 2)
-- Path B2C: Customer -> AgeGroup -> Profession -> Segment
-- Path B2B: Customer -> Industry -> CompanySize -> Segment
-- Shared Geography Path: Customer -> City (dim_geography)
CREATE TABLE dw.dim_customer (
    customer_key     SERIAL PRIMARY KEY,
    customer_id      INT NOT NULL,
    customer_code    VARCHAR(32) NOT NULL,
    full_name        VARCHAR(150) NOT NULL,
    email            VARCHAR(150) NOT NULL,
    phone            VARCHAR(30) NOT NULL,
    customer_type    VARCHAR(10) NOT NULL CHECK (customer_type IN ('B2C', 'B2B')),
    age_group        VARCHAR(30),
    profession       VARCHAR(80),
    industry         VARCHAR(80),
    company_size     VARCHAR(40),
    customer_segment VARCHAR(50) NOT NULL,
    loyalty_tier     VARCHAR(30) NOT NULL,
    city_key         INT NOT NULL REFERENCES dw.dim_geography(city_key),
    -- SCD Type 2 Tracking Columns
    effective_from   TIMESTAMPTZ NOT NULL,
    effective_to     TIMESTAMPTZ NOT NULL DEFAULT '9999-12-31 23:59:59+00',
    is_current       BOOLEAN NOT NULL DEFAULT TRUE,
    version_num      INT NOT NULL DEFAULT 1,
    row_hash         CHAR(64) NOT NULL,
    CONSTRAINT chk_dw_customer_b2c CHECK (
        customer_type <> 'B2C' OR (
            age_group IS NOT NULL AND profession IS NOT NULL
            AND industry IS NULL AND company_size IS NULL
        )
    ),
    CONSTRAINT chk_dw_customer_b2b CHECK (
        customer_type <> 'B2B' OR (
            industry IS NOT NULL AND company_size IS NOT NULL
            AND age_group IS NULL AND profession IS NULL
        )
    )
);
CREATE UNIQUE INDEX uq_dim_customer_current ON dw.dim_customer(customer_id) WHERE is_current = TRUE;

-- 6. Employee Dimension (Unbalanced / Recursive Parent-Child Hierarchy)
CREATE TABLE dw.dim_employee (
    employee_key  SERIAL PRIMARY KEY,
    employee_id   INT NOT NULL UNIQUE,
    employee_code VARCHAR(32) NOT NULL,
    full_name     VARCHAR(150) NOT NULL,
    role_title    VARCHAR(100) NOT NULL,
    hire_date     DATE NOT NULL,
    manager_key   INT REFERENCES dw.dim_employee(employee_key)
);

-- 7. Channel Dimension
CREATE TABLE dw.dim_channel (
    channel_key   SERIAL PRIMARY KEY,
    channel_code  VARCHAR(20) NOT NULL UNIQUE,
    channel_name  VARCHAR(60) NOT NULL,
    channel_group VARCHAR(40) NOT NULL -- 'ONLINE' | 'DIRECT_ENTERPRISE' | 'OFFLINE'
);

-- 8. Promotion Dimension
CREATE TABLE dw.dim_promotion (
    promotion_key SERIAL PRIMARY KEY, -- 0 reserved for No Promotion
    promotion_id  INT NOT NULL UNIQUE,
    promo_code    VARCHAR(40) NOT NULL,
    promo_name    VARCHAR(150) NOT NULL,
    promo_type    VARCHAR(50) NOT NULL,
    discount_pct  NUMERIC(5, 4) NOT NULL
);

-- 9. Warehouse Dimension
CREATE TABLE dw.dim_warehouse (
    warehouse_key  SERIAL PRIMARY KEY,
    warehouse_id   INT NOT NULL UNIQUE,
    warehouse_code VARCHAR(32) NOT NULL,
    warehouse_name VARCHAR(150) NOT NULL,
    city_key       INT NOT NULL REFERENCES dw.dim_geography(city_key),
    capacity_units INT NOT NULL
);

-- 10. Bridge Table: Employee <-> Territory (Nonstrict Hierarchy: 1 Employee -> N Cities)
CREATE TABLE dw.bridge_employee_territory (
    employee_key  INT NOT NULL REFERENCES dw.dim_employee(employee_key),
    city_key      INT NOT NULL REFERENCES dw.dim_geography(city_key),
    is_primary    BOOLEAN NOT NULL DEFAULT FALSE,
    weight_factor NUMERIC(5, 4) NOT NULL CHECK (weight_factor > 0 AND weight_factor <= 1),
    PRIMARY KEY (employee_key, city_key)
);

-- 11. Fact Table 1: FactSales (Partitioned by Range on order_date_key)
-- Grain: 1 Order Line Item (order_no, order_line_no)
CREATE TABLE dw.fact_sales (
    sales_fact_key        BIGSERIAL,
    order_date_key        INT NOT NULL REFERENCES dw.dim_time(time_key),
    ship_date_key         INT NOT NULL REFERENCES dw.dim_time(time_key),
    customer_key          INT NOT NULL REFERENCES dw.dim_customer(customer_key),
    product_key           INT NOT NULL REFERENCES dw.dim_product(product_key),
    employee_key          INT NOT NULL REFERENCES dw.dim_employee(employee_key),
    shipping_city_key     INT NOT NULL REFERENCES dw.dim_geography(city_key),
    channel_key           INT NOT NULL REFERENCES dw.dim_channel(channel_key),
    -- Degenerate Dimensions
    order_no              VARCHAR(32) NOT NULL,
    order_line_no         SMALLINT NOT NULL,
    currency_code         CHAR(3) NOT NULL,
    -- Additive & Non-Additive Measures
    quantity              INT NOT NULL,
    unit_price_vnd        NUMERIC(14, 2) NOT NULL,
    exchange_rate_to_vnd  NUMERIC(12, 4) NOT NULL,
    discount_rate         NUMERIC(5, 4) NOT NULL,
    gross_amount_vnd      NUMERIC(16, 2) NOT NULL,
    discount_amount_vnd   NUMERIC(16, 2) NOT NULL,
    net_sales_vnd         NUMERIC(16, 2) NOT NULL,
    cogs_vnd              NUMERIC(16, 2) NOT NULL,
    gross_profit_vnd      NUMERIC(16, 2) NOT NULL,
    freight_allocated_vnd NUMERIC(14, 2) NOT NULL,
    etl_batch_id          BIGINT NOT NULL,
    PRIMARY KEY (sales_fact_key, order_date_key),
    UNIQUE (order_no, order_line_no, order_date_key)
) PARTITION BY RANGE (order_date_key);

-- Range Partitions by Year (Ch. 5 Slides 23-24, 27-28)
CREATE TABLE dw.fact_sales_2023 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20230101) TO (20240101);
CREATE TABLE dw.fact_sales_2024 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20240101) TO (20250101);
CREATE TABLE dw.fact_sales_2025 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20250101) TO (20260101);
CREATE TABLE dw.fact_sales_2026 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20260101) TO (20270101);
CREATE TABLE dw.fact_sales_default PARTITION OF dw.fact_sales
    DEFAULT;

-- 12. Bridge Table: FactSales <-> Promotion (Many-to-Many Dimension)
CREATE TABLE dw.bridge_order_promotion (
    sales_fact_key BIGINT NOT NULL,
    order_date_key INT NOT NULL,
    promotion_key  INT NOT NULL REFERENCES dw.dim_promotion(promotion_key),
    weight_factor  NUMERIC(5, 4) NOT NULL CHECK (weight_factor > 0 AND weight_factor <= 1),
    PRIMARY KEY (sales_fact_key, order_date_key, promotion_key),
    FOREIGN KEY (sales_fact_key, order_date_key)
        REFERENCES dw.fact_sales(sales_fact_key, order_date_key) ON DELETE CASCADE
);

-- 13. Fact Table 2: FactInventorySnapshot (Semi-Additive Measures)
-- Grain: 1 Snapshot Date x 1 Product x 1 Warehouse
CREATE TABLE dw.fact_inventory_snapshot (
    snapshot_date_key   INT NOT NULL REFERENCES dw.dim_time(time_key),
    product_key         INT NOT NULL REFERENCES dw.dim_product(product_key),
    warehouse_key       INT NOT NULL REFERENCES dw.dim_warehouse(warehouse_key),
    quantity_on_hand    INT NOT NULL,       -- Semi-Additive (SUM across Warehouse/Product, LAST/AVG over Time)
    quantity_reserved   INT NOT NULL,       -- Semi-Additive
    inventory_value_vnd NUMERIC(16, 2) NOT NULL, -- Semi-Additive
    units_received      INT NOT NULL DEFAULT 0,  -- Additive
    units_sold_day      INT NOT NULL DEFAULT 0,  -- Additive
    etl_batch_id        BIGINT NOT NULL,
    PRIMARY KEY (snapshot_date_key, product_key, warehouse_key)
);

-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: mart
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS mart;

-- MV 1: Tổng hợp doanh số & lợi nhuận theo Tháng x Danh mục x Vùng x Kênh
CREATE MATERIALIZED VIEW mart.mv_sales_monthly_category_region AS
SELECT
    t.calendar_year,
    t.calendar_month,
    t.fiscal_year,
    t.fiscal_quarter,
    c.category_key,
    c.category_name,
    g.region_name,
    ch.channel_code,
    SUM(f.net_sales_vnd)    AS total_net_sales_vnd,
    SUM(f.gross_profit_vnd) AS total_gross_profit_vnd,
    SUM(f.quantity)         AS total_quantity,
    COUNT(*)                AS line_count
FROM dw.fact_sales f
JOIN dw.dim_time t        ON f.order_date_key = t.time_key
JOIN dw.dim_product p     ON f.product_key = p.product_key
JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key
JOIN dw.dim_category c    ON s.category_key = c.category_key
JOIN dw.dim_geography g   ON f.shipping_city_key = g.city_key
JOIN dw.dim_channel ch    ON f.channel_key = ch.channel_key
GROUP BY
    t.calendar_year, t.calendar_month, t.fiscal_year, t.fiscal_quarter,
    c.category_key, c.category_name, g.region_name, ch.channel_code;

CREATE UNIQUE INDEX uq_mv_sales_monthly_cat_reg
    ON mart.mv_sales_monthly_category_region (
        calendar_year, calendar_month, fiscal_year, fiscal_quarter,
        category_key, region_name, channel_code
    );

-- MV 2: Tổng hợp theo Quý x Loại khách hàng (B2C/B2B) x Phân khúc x Hạng x Vùng
CREATE MATERIALIZED VIEW mart.mv_sales_customer_segment_quarter AS
SELECT
    t.calendar_year,
    t.calendar_quarter,
    cu.customer_type,
    cu.customer_segment,
    cu.loyalty_tier,
    g.region_name,
    COUNT(DISTINCT f.order_no) AS order_count,
    SUM(f.net_sales_vnd)       AS total_net_sales_vnd,
    SUM(f.gross_profit_vnd)    AS total_gross_profit_vnd,
    SUM(f.quantity)            AS total_quantity
FROM dw.fact_sales f
JOIN dw.dim_time t      ON f.order_date_key = t.time_key
JOIN dw.dim_customer cu ON f.customer_key = cu.customer_key
JOIN dw.dim_geography g ON cu.city_key = g.city_key
GROUP BY
    t.calendar_year, t.calendar_quarter,
    cu.customer_type, cu.customer_segment, cu.loyalty_tier, g.region_name;

CREATE UNIQUE INDEX uq_mv_sales_cust_seg_qtr
    ON mart.mv_sales_customer_segment_quarter (
        calendar_year, calendar_quarter,
        customer_type, customer_segment, loyalty_tier, region_name
    );

-- MV 3: Tổng hợp tồn kho cuối tháng theo Danh mục x Kho x Vùng
CREATE MATERIALIZED VIEW mart.mv_inventory_monthly_summary AS
WITH month_end AS (
    SELECT
        t.calendar_year,
        t.calendar_month,
        MAX(inv.snapshot_date_key) AS last_snapshot_date_key
    FROM dw.fact_inventory_snapshot inv
    JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key
    GROUP BY t.calendar_year, t.calendar_month
)
SELECT
    me.calendar_year,
    me.calendar_month,
    c.category_key,
    c.category_name,
    w.warehouse_key,
    w.warehouse_name,
    g.region_name,
    SUM(inv.quantity_on_hand)    AS ending_on_hand,
    SUM(inv.quantity_reserved)   AS ending_reserved,
    SUM(inv.inventory_value_vnd) AS ending_inventory_value_vnd
FROM month_end me
JOIN dw.fact_inventory_snapshot inv ON inv.snapshot_date_key = me.last_snapshot_date_key
JOIN dw.dim_product p               ON inv.product_key = p.product_key
JOIN dw.dim_subcategory s           ON p.subcategory_key = s.subcategory_key
JOIN dw.dim_category c              ON s.category_key = c.category_key
JOIN dw.dim_warehouse w             ON inv.warehouse_key = w.warehouse_key
JOIN dw.dim_geography g             ON w.city_key = g.city_key
GROUP BY
    me.calendar_year, me.calendar_month,
    c.category_key, c.category_name,
    w.warehouse_key, w.warehouse_name, g.region_name;

CREATE UNIQUE INDEX uq_mv_inv_monthly_summary
    ON mart.mv_inventory_monthly_summary (
        calendar_year, calendar_month, category_key, warehouse_key, region_name
    );

-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: meta
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS meta;

CREATE TABLE meta.etl_runs (
    run_id              BIGSERIAL PRIMARY KEY,
    run_mode            VARCHAR(20) NOT NULL CHECK (run_mode IN ('FULL', 'INCREMENTAL')),
    trigger_source      VARCHAR(20) NOT NULL CHECK (trigger_source IN ('UI', 'CLI', 'SCHEDULE')),
    status              VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'PARTIAL_ERROR', 'FAILED')),
    started_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at         TIMESTAMPTZ,
    duration_ms         INT,
    rows_extracted      INT NOT NULL DEFAULT 0,
    rows_loaded         INT NOT NULL DEFAULT 0,
    rows_scd2_versioned INT NOT NULL DEFAULT 0,
    rows_rejected       INT NOT NULL DEFAULT 0,
    error_summary       TEXT
);

CREATE TABLE meta.etl_step_logs (
    step_log_id   BIGSERIAL PRIMARY KEY,
    run_id        BIGINT NOT NULL REFERENCES meta.etl_runs(run_id) ON DELETE CASCADE,
    step_name     VARCHAR(100) NOT NULL,
    bpmn_lane     VARCHAR(40) NOT NULL, -- 'SOURCE_EXTRACT' | 'STAGING' | 'DW_TRANSFORM_LOAD' | 'MART_REFRESH'
    task_type     VARCHAR(20) NOT NULL CHECK (task_type IN ('CONTROL', 'DATA', 'LOOKUP', 'SCD', 'MV_REFRESH')),
    status        VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'WARNING', 'FAILED')),
    started_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at   TIMESTAMPTZ,
    duration_ms   INT,
    input_rows    INT NOT NULL DEFAULT 0,
    output_rows   INT NOT NULL DEFAULT 0,
    rejected_rows INT NOT NULL DEFAULT 0,
    detail_json   JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE meta.etl_watermarks (
    source_name       VARCHAR(64) PRIMARY KEY,
    last_extracted_at TIMESTAMPTZ NOT NULL,
    last_run_id       BIGINT REFERENCES meta.etl_runs(run_id)
);

CREATE TABLE meta.etl_error_log (
    error_id      BIGSERIAL PRIMARY KEY,
    run_id        BIGINT NOT NULL REFERENCES meta.etl_runs(run_id) ON DELETE CASCADE,
    source_name   VARCHAR(64) NOT NULL,
    natural_key   VARCHAR(120) NOT NULL,
    error_code    VARCHAR(40) NOT NULL,
    error_message TEXT NOT NULL,
    raw_payload   JSONB NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE meta.benchmark_runs (
    benchmark_id           BIGSERIAL PRIMARY KEY,
    scenario_code          VARCHAR(40) NOT NULL,
    query_label            VARCHAR(150) NOT NULL,
    unoptimized_ms         NUMERIC(10, 3) NOT NULL,
    indexed_partitioned_ms NUMERIC(10, 3) NOT NULL,
    mv_ms                  NUMERIC(10, 3) NOT NULL,
    speedup_factor         NUMERIC(10, 2) NOT NULL,
    explain_unoptimized    JSONB NOT NULL,
    explain_optimized      JSONB NOT NULL,
    explain_mv             JSONB NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes trên bảng Partitioned dw.fact_sales (tự động kế thừa xuống từng partition năm)
CREATE INDEX idx_fact_sales_date_prod_cust
    ON dw.fact_sales (order_date_key, product_key, customer_key)
    INCLUDE (net_sales_vnd, gross_profit_vnd, quantity);

CREATE INDEX idx_fact_sales_date_brin
    ON dw.fact_sales USING BRIN (order_date_key);

CREATE INDEX idx_fact_sales_channel
    ON dw.fact_sales (channel_key);

CREATE INDEX idx_fact_sales_shipping_city
    ON dw.fact_sales (shipping_city_key);

CREATE INDEX idx_fact_sales_customer
    ON dw.fact_sales (customer_key);

CREATE INDEX idx_fact_sales_product
    ON dw.fact_sales (product_key);

CREATE INDEX idx_fact_sales_employee
    ON dw.fact_sales (employee_key);

-- Indexes trên Bridge & Inventory Fact
CREATE INDEX idx_bridge_order_promo_key
    ON dw.bridge_order_promotion (promotion_key);

CREATE INDEX idx_fact_inv_prod_wh
    ON dw.fact_inventory_snapshot (product_key, warehouse_key);

-- Indexes hỗ trợ truy vấn Dimension & SCD2
CREATE INDEX idx_dim_product_subcat ON dw.dim_product (subcategory_key);
CREATE INDEX idx_dim_product_supplier ON dw.dim_product (supplier_key);
CREATE INDEX idx_dim_customer_city ON dw.dim_customer (city_key);
CREATE INDEX idx_dim_customer_type ON dw.dim_customer (customer_type, customer_segment);
CREATE INDEX idx_dim_time_cal_ym ON dw.dim_time (calendar_year, calendar_month);
CREATE INDEX idx_dim_time_fis_yq ON dw.dim_time (fiscal_year, fiscal_quarter);

-- ============================================================================
-- UNKNOWN MEMBERS (key = 0) & SEQUENCE ALIGNMENT
-- ============================================================================
INSERT INTO dw.dim_time (
    time_key, full_date, day_of_week, day_name, day_of_month, day_of_year,
    week_of_year, calendar_month, month_name, calendar_quarter, calendar_semester,
    calendar_year, is_weekend, fiscal_month, fiscal_quarter, fiscal_year
) VALUES (
    0, NULL, 0, 'Unknown', 0, 0,
    0, 0, 'Unknown', 0, 0,
    0, FALSE, 0, 0, 0
) ON CONFLICT (time_key) DO NOTHING;

INSERT INTO dw.dim_geography (
    city_key, city_name, province_name, region_name, region_code, country_name, population
) VALUES (
    0, 'Unknown', 'Unknown', 'Unknown', 'UNK', 'Unknown', 0
) ON CONFLICT (city_key) DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('dw.dim_geography', 'city_key'),
    GREATEST((SELECT COALESCE(MAX(city_key), 0) FROM dw.dim_geography) + 1, 1),
    FALSE
);

INSERT INTO dw.dim_promotion (
    promotion_key, promotion_id, promo_code, promo_name, promo_type, discount_pct
) VALUES (
    0, 0, 'NO_PROMO', 'No Promotion Applied', 'NONE', 0.0000
) ON CONFLICT (promotion_key) DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('dw.dim_promotion', 'promotion_key'),
    GREATEST((SELECT COALESCE(MAX(promotion_key), 0) FROM dw.dim_promotion) + 1, 1),
    FALSE
);
