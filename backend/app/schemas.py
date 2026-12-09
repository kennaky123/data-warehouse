from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class HealthResponse(BaseModel):
    """Health check payload reporting connectivity for both PostgreSQL databases."""

    status: Literal["ok", "degraded"]
    oltp_ok: bool
    dw_ok: bool
    fact_sales_count: int


class OlapQueryRequest(BaseModel):
    """Structured OLAP query request validated against a strict backend whitelist."""

    cube: Literal["sales", "inventory", "drill_across"]
    rows: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    measures: list[str] = Field(..., min_length=1)
    filters: dict[str, list[Any]] = Field(default_factory=dict)
    calendar_mode: Literal["CALENDAR", "FISCAL"] = "CALENDAR"
    olap_mode: Literal["STANDARD", "ROLLUP", "CUBE", "GROUPING_SETS", "WINDOW"] = "STANDARD"
    window_fn: Literal["NONE", "RANK", "MOV_AVG_3M", "YTD"] = "NONE"
    limit: int = Field(default=200, ge=1, le=5000)


class OlapQueryResponse(BaseModel):
    """Serialized OLAP query result alongside generated SQL, MDX, and routing metadata."""

    columns: list[str]
    rows: list[dict[str, Any]]
    executed_sql: str
    equivalent_mdx: str
    execution_ms: float
    source_layer: Literal["mart", "dw"]


class EmployeeTreeNode(BaseModel):
    """Recursive employee hierarchy node with personal, rolled-up team sales, and territory count."""

    employee_key: int
    employee_id: int
    employee_code: str
    full_name: str
    role_title: str
    manager_key: int | None
    depth: int
    team_size: int
    personal_net_sales_vnd: float
    team_net_sales_vnd: float
    territory_count: int


class ShopProductItem(BaseModel):
    """Catalog product item with category hierarchy and aggregated warehouse stock."""

    id: int
    sku: str
    name: str
    brand: str
    category_name: str
    subcategory_name: str
    supplier_name: str
    list_price_vnd: float
    unit_cost_vnd: float
    is_discontinued: bool
    stock_on_hand: int


class ShopCustomerItem(BaseModel):
    """Sample OLTP customer available for storefront checkout selection."""

    id: int
    customer_code: str
    full_name: str
    email: str
    phone: str
    customer_type: Literal["B2C", "B2B"]
    age_group: str | None = None
    profession: str | None = None
    industry: str | None = None
    company_size: str | None = None
    customer_segment: str
    loyalty_tier: str
    city_name: str
    province_name: str
    country_name: str


class ShopEmployeeItem(BaseModel):
    """Sales representative available for storefront order attribution."""

    id: int
    employee_code: str
    full_name: str
    role_title: str
    manager_id: int | None = None
    assigned_cities: list[str]


class ShopPromotionItem(BaseModel):
    """Active promotional campaign selectable during checkout."""

    id: int
    promo_code: str
    promo_name: str
    promo_type: str
    discount_pct: float
    start_date: date
    end_date: date
    is_active: bool


class ShopCatalogResponse(BaseModel):
    """Storefront catalog payload with categories, products, customers, employees, and promotions."""

    categories: list[str]
    products: list[ShopProductItem]
    customers: list[ShopCustomerItem]
    employees: list[ShopEmployeeItem]
    promotions: list[ShopPromotionItem]


class CreateOrderItemRequest(BaseModel):
    """Single line item requested in a storefront checkout order."""

    product_id: int = Field(ge=1)
    quantity: int = Field(ge=1, le=1000)


class CreateOrderRequest(BaseModel):
    """Storefront order creation payload supporting multi-currency and multi-promotion checkout."""

    customer_id: int = Field(ge=1)
    employee_id: int = Field(ge=1)
    channel_code: Literal["WEB", "MOBILE", "B2B_PORTAL", "POS"] = "WEB"
    currency_code: Literal["VND", "USD", "EUR"] = "VND"
    items: list[CreateOrderItemRequest] = Field(..., min_length=1)
    promotion_ids: list[int] = Field(default_factory=list)
    shipping_city: str | None = None
    shipping_province: str | None = None
    shipping_country: str | None = None
    order_date: datetime | None = None
    status: Literal["PENDING", "PAID", "SHIPPED", "COMPLETED"] = "PAID"

    @field_validator("promotion_ids")
    @classmethod
    def validate_promotion_ids(cls, value: list[int]) -> list[int]:
        """Reject non-positive promotion identifiers."""
        for pid in value:
            if pid < 1:
                raise ValueError("promotion_ids must contain positive integers (>= 1)")
        return value


class CreateOrderResponse(BaseModel):
    """Created OLTP order summary returned after atomic checkout commit."""

    order_id: int
    order_no: str
    status: str
    currency_code: str
    exchange_rate_to_vnd: float
    order_date: datetime
    subtotal_orig: float
    discount_orig: float
    freight_amount_orig: float
    total_orig: float
    line_count: int
    promotion_count: int


class DemoCustomerSnapshot(BaseModel):
    """Current OLTP state for a demo customer record."""

    customer_id: int
    customer_code: str
    full_name: str
    email: str
    phone: str
    customer_type: str
    customer_segment: str
    loyalty_tier: str
    city_name: str
    province_name: str
    country_name: str
    updated_at: datetime


class DemoCustomerDwSnapshot(BaseModel):
    """Current DW dimension version for a demo customer record."""

    customer_key: int
    customer_id: int
    full_name: str
    email: str
    phone: str
    customer_segment: str
    loyalty_tier: str
    city_name: str
    province_name: str
    country_name: str
    version_num: int
    is_current: bool
    effective_from: datetime
    effective_to: datetime


class DemoProductSnapshot(BaseModel):
    """Current OLTP state for a demo product record."""

    product_id: int
    sku: str
    name: str
    brand: str
    list_price_vnd: float
    unit_cost_vnd: float
    is_discontinued: bool
    updated_at: datetime


class DemoProductDwSnapshot(BaseModel):
    """Current DW dimension version for a demo product record."""

    product_key: int
    product_id: int
    sku: str
    product_name: str
    list_price_vnd: float
    unit_cost_vnd: float
    is_discontinued: bool
    version_num: int
    is_current: bool
    effective_from: datetime
    effective_to: datetime


class DemoStatusResponse(BaseModel):
    """Side-by-side OLTP vs DW sync status and bad-record counts for the demo triggers page."""

    customer_oltp: DemoCustomerSnapshot
    customer_dw_current: DemoCustomerDwSnapshot | None = None
    customer_dw_version_count: int
    customer_in_sync: bool
    product_oltp: DemoProductSnapshot
    product_dw_current: DemoProductDwSnapshot | None = None
    product_dw_version_count: int
    product_in_sync: bool
    bad_city_oltp_count: int
    error_log_count: int


class DemoCustomerUpdateRequest(BaseModel):
    """SCD1 or SCD2 mutation payload for an OLTP customer."""

    mode: Literal["SCD1", "SCD2"] = "SCD1"
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    city_name: str | None = None
    province_name: str | None = None
    country_name: str | None = None
    loyalty_tier: Literal["STANDARD", "SILVER", "GOLD", "PLATINUM"] | None = None
    customer_segment: str | None = None


class DemoCustomerMutationResponse(BaseModel):
    """Response after mutating an OLTP customer in SCD1 or SCD2 mode."""

    mode: Literal["SCD1", "SCD2"]
    changed_fields: list[str]
    customer: DemoCustomerSnapshot


class DemoProductUpdateRequest(BaseModel):
    """SCD1/SCD2 mutation payload for an OLTP product."""

    list_price_vnd: float | None = Field(default=None, gt=0)
    unit_cost_vnd: float | None = Field(default=None, ge=0)
    name: str | None = None
    is_discontinued: bool | None = None


class DemoProductMutationResponse(BaseModel):
    """Response after mutating an OLTP product."""

    changed_fields: list[str]
    product: DemoProductSnapshot


class InjectBadRecordRequest(BaseModel):
    """Optional overrides for injecting an unmapped-city customer record."""

    bad_city_name: str = "Atlantis City"
    bad_province_name: str = "Atlantis Province"


class InjectBadRecordResponse(BaseModel):
    """Summary of an injected OLTP customer record destined for ETL quarantine."""

    injected_customer_id: int
    customer_code: str
    email: str
    bad_city_name: str
    bad_province_name: str
