"""Chapter 4 MDX equivalent translator and 10-query reference catalog."""

from dataclasses import dataclass
import re

from app.olap.whitelist import (
    DIMENSIONS,
    TIME_ORDER,
    YEAR_DIMS,
    ValidatedOlapPlan,
    validate_olap_request,
)
from app.schemas import OlapQueryRequest


@dataclass(frozen=True)
class MdxDimensionSpec:
    """MDX hierarchy and level metadata aligned with a whitelisted OLAP dimension."""

    key: str
    hierarchy: str
    level: str
    all_member: str
    inventory_hierarchy: str | None = None
    inventory_level: str | None = None
    inventory_all_member: str | None = None


@dataclass(frozen=True)
class MdxMeasureSpec:
    """MDX measure member metadata and optional WITH MEMBER definition."""

    key: str
    member_name: str
    calc_definition: str | None = None


MDX_CUBE_NAMES: dict[str, str] = {
    "sales": "[TechRetailSales]",
    "inventory": "[TechRetailInventory]",
    "drill_across": "[TechRetailConstellation]",
}

MDX_DIMENSIONS: dict[str, MdxDimensionSpec] = {
    # Time (6) — Calendar & Fiscal alternative hierarchies
    "calendar_year": MdxDimensionSpec(
        key="calendar_year",
        hierarchy="[Order Date].[Calendar]",
        level="[Order Date].[Calendar].[Calendar Year]",
        all_member="[Order Date].[Calendar].[All]",
        inventory_hierarchy="[Snapshot Date].[Calendar]",
        inventory_level="[Snapshot Date].[Calendar].[Calendar Year]",
        inventory_all_member="[Snapshot Date].[Calendar].[All]",
    ),
    "calendar_quarter": MdxDimensionSpec(
        key="calendar_quarter",
        hierarchy="[Order Date].[Calendar]",
        level="[Order Date].[Calendar].[Calendar Quarter]",
        all_member="[Order Date].[Calendar].[All]",
        inventory_hierarchy="[Snapshot Date].[Calendar]",
        inventory_level="[Snapshot Date].[Calendar].[Calendar Quarter]",
        inventory_all_member="[Snapshot Date].[Calendar].[All]",
    ),
    "calendar_month": MdxDimensionSpec(
        key="calendar_month",
        hierarchy="[Order Date].[Calendar]",
        level="[Order Date].[Calendar].[Calendar Month]",
        all_member="[Order Date].[Calendar].[All]",
        inventory_hierarchy="[Snapshot Date].[Calendar]",
        inventory_level="[Snapshot Date].[Calendar].[Calendar Month]",
        inventory_all_member="[Snapshot Date].[Calendar].[All]",
    ),
    "fiscal_year": MdxDimensionSpec(
        key="fiscal_year",
        hierarchy="[Order Date].[Fiscal]",
        level="[Order Date].[Fiscal].[Fiscal Year]",
        all_member="[Order Date].[Fiscal].[All]",
        inventory_hierarchy="[Snapshot Date].[Fiscal]",
        inventory_level="[Snapshot Date].[Fiscal].[Fiscal Year]",
        inventory_all_member="[Snapshot Date].[Fiscal].[All]",
    ),
    "fiscal_quarter": MdxDimensionSpec(
        key="fiscal_quarter",
        hierarchy="[Order Date].[Fiscal]",
        level="[Order Date].[Fiscal].[Fiscal Quarter]",
        all_member="[Order Date].[Fiscal].[All]",
        inventory_hierarchy="[Snapshot Date].[Fiscal]",
        inventory_level="[Snapshot Date].[Fiscal].[Fiscal Quarter]",
        inventory_all_member="[Snapshot Date].[Fiscal].[All]",
    ),
    "fiscal_month": MdxDimensionSpec(
        key="fiscal_month",
        hierarchy="[Order Date].[Fiscal]",
        level="[Order Date].[Fiscal].[Fiscal Month]",
        all_member="[Order Date].[Fiscal].[All]",
        inventory_hierarchy="[Snapshot Date].[Fiscal]",
        inventory_level="[Snapshot Date].[Fiscal].[Fiscal Month]",
        inventory_all_member="[Snapshot Date].[Fiscal].[All]",
    ),
    # Product Snowflaked Balanced + Parallel Supplier Hierarchy (8)
    "category_name": MdxDimensionSpec(
        key="category_name",
        hierarchy="[Product].[Category Hierarchy]",
        level="[Product].[Category Hierarchy].[Category Name]",
        all_member="[Product].[Category Hierarchy].[All]",
    ),
    "subcategory_name": MdxDimensionSpec(
        key="subcategory_name",
        hierarchy="[Product].[Category Hierarchy]",
        level="[Product].[Category Hierarchy].[Subcategory Name]",
        all_member="[Product].[Category Hierarchy].[All]",
    ),
    "product_name": MdxDimensionSpec(
        key="product_name",
        hierarchy="[Product].[Category Hierarchy]",
        level="[Product].[Category Hierarchy].[Product Name]",
        all_member="[Product].[Category Hierarchy].[All]",
    ),
    "sku": MdxDimensionSpec(
        key="sku",
        hierarchy="[Product].[SKU]",
        level="[Product].[SKU].[SKU]",
        all_member="[Product].[SKU].[All]",
    ),
    "brand": MdxDimensionSpec(
        key="brand",
        hierarchy="[Product].[Brand]",
        level="[Product].[Brand].[Brand]",
        all_member="[Product].[Brand].[All]",
    ),
    "supplier_name": MdxDimensionSpec(
        key="supplier_name",
        hierarchy="[Product].[Supplier Hierarchy]",
        level="[Product].[Supplier Hierarchy].[Supplier Name]",
        all_member="[Product].[Supplier Hierarchy].[All]",
    ),
    "origin_country": MdxDimensionSpec(
        key="origin_country",
        hierarchy="[Product].[Supplier Hierarchy]",
        level="[Product].[Supplier Hierarchy].[Origin Country]",
        all_member="[Product].[Supplier Hierarchy].[All]",
    ),
    "origin_region": MdxDimensionSpec(
        key="origin_region",
        hierarchy="[Product].[Supplier Hierarchy]",
        level="[Product].[Supplier Hierarchy].[Origin Region]",
        all_member="[Product].[Supplier Hierarchy].[All]",
    ),
    # Conformed Geography (4)
    "region_name": MdxDimensionSpec(
        key="region_name",
        hierarchy="[Geography].[Region Name]",
        level="[Geography].[Region Name]",
        all_member="[Geography].[All]",
    ),
    "province_name": MdxDimensionSpec(
        key="province_name",
        hierarchy="[Geography].[Province Name]",
        level="[Geography].[Province Name]",
        all_member="[Geography].[All]",
    ),
    "city_name": MdxDimensionSpec(
        key="city_name",
        hierarchy="[Geography].[City Name]",
        level="[Geography].[City Name]",
        all_member="[Geography].[All]",
    ),
    "country_name": MdxDimensionSpec(
        key="country_name",
        hierarchy="[Geography].[Country Name]",
        level="[Geography].[Country Name]",
        all_member="[Geography].[All]",
    ),
    # Generalized Customer Hierarchy B2C/B2B + SCD2 (7)
    "customer_type": MdxDimensionSpec(
        key="customer_type",
        hierarchy="[Customer].[Customer Type]",
        level="[Customer].[Customer Type]",
        all_member="[Customer].[Customer Type].[All]",
    ),
    "age_group": MdxDimensionSpec(
        key="age_group",
        hierarchy="[Customer].[B2C Hierarchy]",
        level="[Customer].[B2C Hierarchy].[Age Group]",
        all_member="[Customer].[B2C Hierarchy].[All]",
    ),
    "profession": MdxDimensionSpec(
        key="profession",
        hierarchy="[Customer].[B2C Hierarchy]",
        level="[Customer].[B2C Hierarchy].[Profession]",
        all_member="[Customer].[B2C Hierarchy].[All]",
    ),
    "industry": MdxDimensionSpec(
        key="industry",
        hierarchy="[Customer].[B2B Hierarchy]",
        level="[Customer].[B2B Hierarchy].[Industry]",
        all_member="[Customer].[B2B Hierarchy].[All]",
    ),
    "company_size": MdxDimensionSpec(
        key="company_size",
        hierarchy="[Customer].[B2B Hierarchy]",
        level="[Customer].[B2B Hierarchy].[Company Size]",
        all_member="[Customer].[B2B Hierarchy].[All]",
    ),
    "customer_segment": MdxDimensionSpec(
        key="customer_segment",
        hierarchy="[Customer].[Customer Segment]",
        level="[Customer].[Customer Segment]",
        all_member="[Customer].[Customer Segment].[All]",
    ),
    "loyalty_tier": MdxDimensionSpec(
        key="loyalty_tier",
        hierarchy="[Customer].[Loyalty Tier]",
        level="[Customer].[Loyalty Tier]",
        all_member="[Customer].[Loyalty Tier].[All]",
    ),
    # Channel (3)
    "channel_code": MdxDimensionSpec(
        key="channel_code",
        hierarchy="[Channel].[Channel Code]",
        level="[Channel].[Channel Code]",
        all_member="[Channel].[Channel Code].[All]",
    ),
    "channel_name": MdxDimensionSpec(
        key="channel_name",
        hierarchy="[Channel].[Channel Name]",
        level="[Channel].[Channel Name]",
        all_member="[Channel].[Channel Name].[All]",
    ),
    "channel_group": MdxDimensionSpec(
        key="channel_group",
        hierarchy="[Channel].[Channel Group]",
        level="[Channel].[Channel Group]",
        all_member="[Channel].[Channel Group].[All]",
    ),
    # Promotion M:N Bridge (3)
    "promo_code": MdxDimensionSpec(
        key="promo_code",
        hierarchy="[Promotion].[Promo Code]",
        level="[Promotion].[Promo Code]",
        all_member="[Promotion].[Promo Code].[All]",
    ),
    "promo_type": MdxDimensionSpec(
        key="promo_type",
        hierarchy="[Promotion].[Promo Type]",
        level="[Promotion].[Promo Type]",
        all_member="[Promotion].[Promo Type].[All]",
    ),
    "promo_name": MdxDimensionSpec(
        key="promo_name",
        hierarchy="[Promotion].[Promo Name]",
        level="[Promotion].[Promo Name]",
        all_member="[Promotion].[Promo Name].[All]",
    ),
    # Employee & Nonstrict Territory Bridge (4)
    "employee_name": MdxDimensionSpec(
        key="employee_name",
        hierarchy="[Employee].[Supervision]",
        level="[Employee].[Supervision].[Employee Name]",
        all_member="[Employee].[Supervision].[All]",
    ),
    "employee_code": MdxDimensionSpec(
        key="employee_code",
        hierarchy="[Employee].[Employee Code]",
        level="[Employee].[Employee Code]",
        all_member="[Employee].[Employee Code].[All]",
    ),
    "role_title": MdxDimensionSpec(
        key="role_title",
        hierarchy="[Employee].[Role Title]",
        level="[Employee].[Role Title]",
        all_member="[Employee].[Role Title].[All]",
    ),
    "territory_city": MdxDimensionSpec(
        key="territory_city",
        hierarchy="[Employee Territory].[City Name]",
        level="[Employee Territory].[City Name]",
        all_member="[Employee Territory].[City Name].[All]",
    ),
    # Warehouse (2) — Inventory-only
    "warehouse_name": MdxDimensionSpec(
        key="warehouse_name",
        hierarchy="[Warehouse].[Warehouse Name]",
        level="[Warehouse].[Warehouse Name]",
        all_member="[Warehouse].[Warehouse Name].[All]",
    ),
    "warehouse_code": MdxDimensionSpec(
        key="warehouse_code",
        hierarchy="[Warehouse].[Warehouse Code]",
        level="[Warehouse].[Warehouse Code]",
        all_member="[Warehouse].[Warehouse Code].[All]",
    ),
}

MDX_MEASURES: dict[str, MdxMeasureSpec] = {
    "net_sales_vnd": MdxMeasureSpec(
        key="net_sales_vnd",
        member_name="Measures.[Net Sales VND]",
    ),
    "gross_profit_vnd": MdxMeasureSpec(
        key="gross_profit_vnd",
        member_name="Measures.[Gross Profit VND]",
    ),
    "quantity": MdxMeasureSpec(
        key="quantity",
        member_name="Measures.[Quantity]",
    ),
    "line_count": MdxMeasureSpec(
        key="line_count",
        member_name="Measures.[Line Count]",
    ),
    "avg_order_value": MdxMeasureSpec(
        key="avg_order_value",
        member_name="Measures.[Avg Order Value]",
        calc_definition=(
            "MEMBER Measures.[Avg Order Value] AS "
            "IIF(Measures.[Order Count] = 0, NULL, Measures.[Net Sales VND] / Measures.[Order Count]), "
            "FORMAT_STRING = '#,##0.00'"
        ),
    ),
    "discount_rate": MdxMeasureSpec(
        key="discount_rate",
        member_name="Measures.[Discount Rate]",
        calc_definition=(
            "MEMBER Measures.[Discount Rate] AS "
            "IIF(Measures.[Gross Amount VND] = 0, NULL, Measures.[Discount Amount VND] / Measures.[Gross Amount VND]), "
            "FORMAT_STRING = '#0.00%'"
        ),
    ),
    "gross_margin_pct": MdxMeasureSpec(
        key="gross_margin_pct",
        member_name="Measures.[Gross Margin %]",
        calc_definition=(
            "MEMBER Measures.[Gross Margin %] AS "
            "IIF(Measures.[Net Sales VND] = 0, NULL, Measures.[Gross Profit VND] / Measures.[Net Sales VND]), "
            "FORMAT_STRING = '#0.00%'"
        ),
    ),
    "ending_stock_qty": MdxMeasureSpec(
        key="ending_stock_qty",
        member_name="Measures.[Ending Stock Qty]",
    ),
    "ending_stock_value_vnd": MdxMeasureSpec(
        key="ending_stock_value_vnd",
        member_name="Measures.[Ending Stock Value VND]",
    ),
    "stock_turnover_ratio": MdxMeasureSpec(
        key="stock_turnover_ratio",
        member_name="Measures.[Stock Turnover Ratio]",
        calc_definition=(
            "MEMBER Measures.[Stock Turnover Ratio] AS "
            "IIF(Measures.[Ending Stock Qty] = 0, NULL, Measures.[Quantity] / Measures.[Ending Stock Qty]), "
            "FORMAT_STRING = '#0.00'"
        ),
    ),
}

MDX_REFERENCE_CATALOG: list[dict[str, str]] = [
    {
        "id": "MDX-01",
        "title": "Slicing & Basic Query",
        "chapter_ref": "Ch. 4 — Slides 4–5",
        "concept": "Slicing",
        "description": "Doanh số theo Năm dương lịch, cắt lát tại vùng Miền Nam.",
        "mdx": (
            "SELECT { Measures.[Net Sales VND], Measures.[Gross Profit VND] } ON COLUMNS,\n"
            "       [Order Date].[Calendar].[Calendar Year].MEMBERS ON ROWS\n"
            "FROM [TechRetailSales]\n"
            "WHERE ( [Geography].[Region Name].[Miền Nam] )"
        ),
    },
    {
        "id": "MDX-02",
        "title": "Navigation .CHILDREN & NON EMPTY",
        "chapter_ref": "Ch. 4 — Slide 6",
        "concept": "Navigation & NON EMPTY",
        "description": "Duyệt cấp con trực tiếp (.CHILDREN) và loại bỏ lát cắt rỗng với NON EMPTY.",
        "mdx": (
            "SELECT [Order Date].[Calendar].[Calendar Year].MEMBERS ON COLUMNS,\n"
            "       NON EMPTY { [Geography].[Miền Bắc].CHILDREN, [Geography].[Miền Nam].CHILDREN } ON ROWS\n"
            "FROM [TechRetailSales]\n"
            "WHERE ( Measures.[Net Sales VND] )"
        ),
    },
    {
        "id": "MDX-03",
        "title": "Cross Join (CROSSJOIN / *)",
        "chapter_ref": "Ch. 4 — Slide 7",
        "concept": "CROSSJOIN",
        "description": "Kết hợp Quốc gia khách hàng × Quốc gia nhà cung cấp (Parallel Hierarchy).",
        "mdx": (
            "SELECT [Product].[Category Hierarchy].[Category Name].MEMBERS ON COLUMNS,\n"
            "       NON EMPTY CROSSJOIN(\n"
            "           [Geography].[Country Name].MEMBERS,\n"
            "           [Product].[Supplier Hierarchy].[Origin Country].MEMBERS\n"
            "       ) ON ROWS\n"
            "FROM [TechRetailSales]\n"
            "WHERE ( Measures.[Net Sales VND] )"
        ),
    },
    {
        "id": "MDX-04",
        "title": "Subqueries",
        "chapter_ref": "Ch. 4 — Slide 8",
        "concept": "Subquery",
        "description": "Lọc tập con trong Subquery trước khi tổng hợp trên trục chính (tránh xung đột WHERE).",
        "mdx": (
            "SELECT Measures.[Net Sales VND] ON COLUMNS,\n"
            "       [Order Date].[Fiscal].[Fiscal Quarter].MEMBERS *\n"
            "       [Product].[Category Hierarchy].[Category Name].MEMBERS ON ROWS\n"
            "FROM (\n"
            "    SELECT { [Product].[Category Hierarchy].[Laptop],\n"
            "             [Product].[Category Hierarchy].[Smartphone] } ON COLUMNS\n"
            "    FROM [TechRetailSales]\n"
            ")"
        ),
    },
    {
        "id": "MDX-05",
        "title": "Calculated Members & Formatting",
        "chapter_ref": "Ch. 4 — Slide 9",
        "concept": "Calculated Members",
        "description": "Tính Biên lợi nhuận gộp (Profit Margin %) bằng WITH MEMBER, IIF chống chia 0 và FORMAT_STRING.",
        "mdx": (
            "WITH MEMBER Measures.[Gross Margin %] AS\n"
            "    IIF(Measures.[Net Sales VND] = 0, NULL,\n"
            "        Measures.[Gross Profit VND] / Measures.[Net Sales VND]),\n"
            "    FORMAT_STRING = '#0.00%'\n"
            "SELECT { Measures.[Net Sales VND], Measures.[Gross Profit VND], Measures.[Gross Margin %] } ON COLUMNS,\n"
            "       [Channel].[Channel Group].MEMBERS ON ROWS\n"
            "FROM [TechRetailSales]"
        ),
    },
    {
        "id": "MDX-06",
        "title": "Relative Navigation (CURRENTMEMBER.PARENT, DESCENDANTS)",
        "chapter_ref": "Ch. 4 — Slides 10–11",
        "concept": "Relative Navigation",
        "description": "Tỷ trọng đóng góp của từng Tỉnh trong Vùng bằng CURRENTMEMBER.PARENT và DESCENDANTS.",
        "mdx": (
            "WITH MEMBER Measures.[Share Of Region %] AS\n"
            "    (Measures.[Net Sales VND], [Geography].CURRENTMEMBER) /\n"
            "    (Measures.[Net Sales VND], [Geography].CURRENTMEMBER.PARENT),\n"
            "    FORMAT_STRING = '#0.00%'\n"
            "SELECT { Measures.[Net Sales VND], Measures.[Share Of Region %] } ON COLUMNS,\n"
            "       DESCENDANTS([Geography].[Miền Nam], [Geography].[Province Name], SELF_AND_BEFORE) ON ROWS\n"
            "FROM [TechRetailSales]"
        ),
    },
    {
        "id": "MDX-07",
        "title": "Time Series (PARALLELPERIOD, PERIODSTODATE, LAG)",
        "chapter_ref": "Ch. 4 — Slides 12–13, 25–26, 30–31",
        "concept": "Time Series",
        "description": "So sánh cùng kỳ năm trước (YoY) và Trung bình trượt 3 tháng (LAG).",
        "mdx": (
            "WITH MEMBER Measures.[Prev Year Sales] AS\n"
            "    (Measures.[Net Sales VND], PARALLELPERIOD([Order Date].[Calendar].[Calendar Quarter], 4)),\n"
            "    MEMBER Measures.[YoY Growth] AS\n"
            "    Measures.[Net Sales VND] - Measures.[Prev Year Sales],\n"
            "    MEMBER Measures.[MovAvg 3M] AS\n"
            "    AVG([Order Date].[Calendar].CURRENTMEMBER.LAG(2) : [Order Date].[Calendar].CURRENTMEMBER,\n"
            "        Measures.[Net Sales VND])\n"
            "SELECT { Measures.[Net Sales VND], Measures.[Prev Year Sales],\n"
            "         Measures.[YoY Growth], Measures.[MovAvg 3M] } ON COLUMNS,\n"
            "       [Order Date].[Calendar].[Calendar Month].MEMBERS ON ROWS\n"
            "FROM [TechRetailSales]"
        ),
    },
    {
        "id": "MDX-08",
        "title": "Filtering & Sorting (FILTER, ORDER(..., BDESC))",
        "chapter_ref": "Ch. 4 — Slides 14–16",
        "concept": "Filtering & Sorting",
        "description": "Lọc cặp Customer Type × Segment có doanh số năm 2025 > 500M và sắp xếp giảm dần phá phân cấp (BDESC).",
        "mdx": (
            "SELECT { Measures.[Net Sales VND], Measures.[Gross Profit VND] } ON COLUMNS,\n"
            "       ORDER(\n"
            "           FILTER([Customer].[Customer Type].MEMBERS * [Customer].[Customer Segment].MEMBERS,\n"
            "                  (Measures.[Net Sales VND], [Order Date].[Calendar].[2025]) > 500000000),\n"
            "           Measures.[Net Sales VND], BDESC\n"
            "       ) ON ROWS\n"
            "FROM [TechRetailSales]"
        ),
    },
    {
        "id": "MDX-09",
        "title": "Top/Bottom Analysis (TOPCOUNT, TOPPERCENT, AGGREGATE)",
        "chapter_ref": "Ch. 4 — Slides 17–18, 27",
        "concept": "Top/Bottom & AGGREGATE",
        "description": "Lấy Top 3 thành phố theo doanh số bằng WITH SET + TOPCOUNT, tính tổng Top 3 và phần còn lại.",
        "mdx": (
            "WITH SET [Top 3 Cities] AS\n"
            "    TOPCOUNT([Geography].[City Name].MEMBERS, 3, Measures.[Net Sales VND])\n"
            "MEMBER [Geography].[Top 3 Sum] AS AGGREGATE([Top 3 Cities])\n"
            "MEMBER [Geography].[Other Cities] AS [Geography].[All] - [Geography].[Top 3 Sum]\n"
            "SELECT { Measures.[Net Sales VND], Measures.[Quantity] } ON COLUMNS,\n"
            "       { [Top 3 Cities], [Geography].[Top 3 Sum], [Geography].[Other Cities], [Geography].[All] } ON ROWS\n"
            "FROM [TechRetailSales]"
        ),
    },
    {
        "id": "MDX-10",
        "title": "Aggregation & Recursive Employee (.DATAMEMBER, COUNT EXCLUDEEMPTY)",
        "chapter_ref": "Ch. 4 — Slides 19–22, 32",
        "concept": "Aggregation & Recursive Employee",
        "description": "Phân cấp nhân viên đệ quy (.DATAMEMBER tách doanh số cá nhân vs đội nhóm) và đếm khách hàng có giao dịch (EXCLUDEEMPTY).",
        "mdx": (
            "WITH MEMBER Measures.[Personal Sales] AS\n"
            "    ([Employee].[Supervision].DATAMEMBER, Measures.[Net Sales VND])\n"
            "MEMBER Measures.[Active Customers] AS\n"
            "    COUNT({ Measures.[Net Sales VND] * [Customer].[Customer Code].MEMBERS }, EXCLUDEEMPTY)\n"
            "SELECT { Measures.[Personal Sales], Measures.[Net Sales VND], Measures.[Active Customers] } ON COLUMNS,\n"
            "       ORDER([Employee].[Supervision].MEMBERS - [Employee].[Supervision].[All],\n"
            "             Measures.[Net Sales VND], BDESC) ON ROWS\n"
            "FROM [TechRetailSales]\n"
            "WHERE ( [Order Date].[Calendar].[2025] )"
        ),
    },
]


def _resolve_dim(dim_key: str, cube: str) -> tuple[str, str, str]:
    """Resolve (hierarchy, level, all_member) for the target cube."""
    spec = MDX_DIMENSIONS[dim_key]
    if cube == "inventory" and spec.inventory_hierarchy is not None:
        assert spec.inventory_level is not None and spec.inventory_all_member is not None
        return (spec.inventory_hierarchy, spec.inventory_level, spec.inventory_all_member)
    return (spec.hierarchy, spec.level, spec.all_member)


def _escape_mdx_member(raw_val: str | int) -> str:
    """Escape closing brackets and strip control newlines for MDX bracketed identifiers."""
    cleaned = re.sub(r"[\r\n]+", " ", str(raw_val)).strip()
    return cleaned.replace("]", "]]")


def _combine_axis_sets(sets: list[str]) -> str:
    """Combine dimension sets for an axis using CROSSJOIN (2 sets) or * (3+ sets)."""
    if len(sets) == 1:
        return sets[0]
    if len(sets) == 2:
        return f"CROSSJOIN({sets[0]}, {sets[1]})"
    return " * ".join(sets)


def _build_axis_dim_sets(
    dim_keys: tuple[str, ...],
    plan: ValidatedOlapPlan,
    excluded_hiers: set[str] | None = None,
) -> list[str]:
    """Group axis dimensions by hierarchy so no single axis cross-joins the same hierarchy."""
    grouped: dict[str, list[str]] = {}
    for dim_key in dim_keys:
        hier = _resolve_dim(dim_key, plan.cube)[0]
        if excluded_hiers and hier in excluded_hiers:
            continue
        grouped.setdefault(hier, []).append(dim_key)

    sets: list[str] = []
    for dims_in_hier in grouped.values():
        if plan.olap_mode in ("ROLLUP", "CUBE", "GROUPING_SETS"):
            all_member = _resolve_dim(dims_in_hier[0], plan.cube)[2]
            level_sets = [f"{_resolve_dim(d, plan.cube)[1]}.MEMBERS" for d in dims_in_hier]
            sets.append(f"{{ {all_member}, {', '.join(level_sets)} }}")
        else:
            leaf_level = _resolve_dim(dims_in_hier[-1], plan.cube)[1]
            sets.append(f"{leaf_level}.MEMBERS")
    return sets


def _build_rank_window_defs(
    plan: ValidatedOlapPlan,
    target_member: str,
) -> list[str]:
    """Build WITH MEMBER definitions for RANK() and Share Of Partition % aligned with SQL PARTITION BY."""
    rank_dim = plan.rows[-1] if plan.rows else plan.all_dims[-1]
    rank_hier, rank_level, _ = _resolve_dim(rank_dim, plan.cube)

    if len(plan.all_dims) == 1:
        part_all_member = _resolve_dim(plan.all_dims[0], plan.cube)[2]
        rank_set = f"{rank_level}.MEMBERS"
        denom_tuple = f"({target_member}, {part_all_member})"
    else:
        part_hier, part_level, _ = _resolve_dim(plan.all_dims[0], plan.cube)
        if rank_hier == part_hier:
            rank_set = f"DESCENDANTS(ANCESTOR({part_hier}.CURRENTMEMBER, {part_level}), {rank_level})"
        else:
            rank_set = f"{rank_level}.MEMBERS"

        overrides: list[str] = []
        seen_override_hiers: set[str] = set()
        for dim_key in plan.all_dims[1:]:
            d_hier, _, d_all = _resolve_dim(dim_key, plan.cube)
            if d_hier in seen_override_hiers:
                continue
            seen_override_hiers.add(d_hier)
            if d_hier == part_hier:
                overrides.append(f"ANCESTOR({part_hier}.CURRENTMEMBER, {part_level})")
            else:
                overrides.append(d_all)
        denom_tuple = f"({', '.join([target_member] + overrides)})"

    return [
        (
            "MEMBER Measures.[Rank Pos] AS "
            f"RANK({rank_hier}.CURRENTMEMBER, ORDER({rank_set}, {target_member}, BDESC))"
        ),
        (
            "MEMBER Measures.[Share Of Partition %] AS "
            f"IIF({denom_tuple} = 0, NULL, {target_member} / {denom_tuple}), "
            "FORMAT_STRING = '#0.00%'"
        ),
    ]


def _build_nested_subquery_from(cube_name: str, subquery_items: list[tuple[str, str]]) -> str:
    """Group subquery filter sets into conflict-free hierarchy layers wrapped as nested FROM subqueries."""
    if not subquery_items:
        return f"FROM {cube_name}"

    layers: list[list[str]] = []
    current_layer: list[str] = []
    seen_hiers: set[str] = set()
    for hierarchy, set_expr in subquery_items:
        if hierarchy in seen_hiers:
            layers.append(current_layer)
            current_layer = [set_expr]
            seen_hiers = {hierarchy}
        else:
            current_layer.append(set_expr)
            seen_hiers.add(hierarchy)
    if current_layer:
        layers.append(current_layer)

    inner = cube_name
    for layer_sets in layers:
        joined = " * ".join(layer_sets)
        indented_inner = "\n".join(f"    {line}" for line in inner.splitlines())
        inner = f"(\n    SELECT {joined} ON COLUMNS\n    FROM {indented_inner.lstrip()}\n)"
    return f"FROM {inner}"


def translate_plan_to_mdx(plan: ValidatedOlapPlan) -> str:
    """Translate a pre-validated OLAP plan into equivalent Chapter 4 MDX syntax."""
    cube_name = MDX_CUBE_NAMES[plan.cube]
    include_rollup_comment = plan.olap_mode in ("ROLLUP", "CUBE", "GROUPING_SETS")

    member_defs: list[str] = []
    measure_members: list[str] = []
    for m_key in plan.measures:
        mspec = MDX_MEASURES[m_key]
        measure_members.append(mspec.member_name)
        if mspec.calc_definition is not None:
            member_defs.append(mspec.calc_definition)

    target_member = measure_members[0]
    if plan.olap_mode == "WINDOW":
        if plan.window_fn in ("MOV_AVG_3M", "YTD"):
            time_dims = [d for d in TIME_ORDER if d in plan.all_dims]
            leaf_time_key = time_dims[-1]
            leaf_time_hierarchy = _resolve_dim(leaf_time_key, plan.cube)[0]
            if plan.window_fn == "MOV_AVG_3M":
                member_defs.append(
                    "MEMBER Measures.[MovAvg 3M] AS "
                    f"AVG({leaf_time_hierarchy}.CURRENTMEMBER.LAG(2) : {leaf_time_hierarchy}.CURRENTMEMBER, {target_member}), "
                    "FORMAT_STRING = '#,##0.00'"
                )
                measure_members.append("Measures.[MovAvg 3M]")
            else:
                year_dims = [d for d in time_dims if d in YEAR_DIMS]
                if year_dims:
                    year_level = _resolve_dim(year_dims[0], plan.cube)[1]
                else:
                    fallback_year_key = (
                        "fiscal_year" if DIMENSIONS[leaf_time_key].time_hierarchy == "FISCAL" else "calendar_year"
                    )
                    year_level = _resolve_dim(fallback_year_key, plan.cube)[1]
                member_defs.append(
                    "MEMBER Measures.[YTD Total] AS "
                    f"SUM(PERIODSTODATE({year_level}, {leaf_time_hierarchy}.CURRENTMEMBER), {target_member}), "
                    "FORMAT_STRING = '#,##0.00'"
                )
                measure_members.append("Measures.[YTD Total]")
        elif plan.window_fn == "RANK" and plan.all_dims:
            member_defs.extend(_build_rank_window_defs(plan, target_member))
            measure_members.extend(["Measures.[Rank Pos]", "Measures.[Share Of Partition %]"])

    row_hierarchies = {_resolve_dim(d, plan.cube)[0] for d in plan.rows}
    col_measure_set = f"{{ {', '.join(measure_members)} }}"
    col_dim_sets = _build_axis_dim_sets(plan.columns, plan, excluded_hiers=row_hierarchies) if plan.columns else []
    if col_dim_sets:
        columns_expr = f"{_combine_axis_sets(col_dim_sets)} * {col_measure_set}"
    else:
        columns_expr = col_measure_set

    rows_clause: str | None = None
    if plan.rows:
        row_dim_sets = _build_axis_dim_sets(plan.rows, plan)
        rows_expr = _combine_axis_sets(row_dim_sets)
        if plan.olap_mode == "WINDOW" and plan.window_fn == "RANK":
            rows_expr = f"ORDER({rows_expr}, {target_member}, BDESC)"
        rows_clause = f"       NON EMPTY {rows_expr} ON ROWS"

    axis_hierarchies = {_resolve_dim(d, plan.cube)[0] for d in plan.all_dims}
    filter_hier_counts: dict[str, int] = {}
    for fkey, vals in plan.filters.items():
        if not vals:
            continue
        hier = _resolve_dim(fkey, plan.cube)[0]
        filter_hier_counts[hier] = filter_hier_counts.get(hier, 0) + 1

    slicer_members: list[str] = []
    subquery_items: list[tuple[str, str]] = []
    for fkey, vals in plan.filters.items():
        if not vals:
            continue
        hier, level, _ = _resolve_dim(fkey, plan.cube)
        members = [f"{level}.[{_escape_mdx_member(v)}]" for v in vals]
        if len(vals) == 1 and hier not in axis_hierarchies and filter_hier_counts.get(hier, 0) == 1:
            slicer_members.append(members[0])
        else:
            subquery_items.append((hier, f"{{ {', '.join(members)} }}"))

    lines: list[str] = []
    if include_rollup_comment:
        lines.append(f"-- SQL/OLAP Mode: {plan.olap_mode} (includes [All] subtotals)")
    if member_defs:
        lines.append("WITH " + "\n     ".join(member_defs))

    if rows_clause is not None:
        lines.append(f"SELECT {columns_expr} ON COLUMNS,")
        lines.append(rows_clause)
    else:
        lines.append(f"SELECT {columns_expr} ON COLUMNS")

    lines.append(_build_nested_subquery_from(cube_name, subquery_items))
    if slicer_members:
        lines.append(f"WHERE ( {', '.join(slicer_members)} )")

    return "\n".join(lines)


def translate_to_mdx(req: OlapQueryRequest) -> str:
    """Validate an OlapQueryRequest against the whitelist and translate it to Chapter 4 MDX."""
    plan = validate_olap_request(req)
    return translate_plan_to_mdx(plan)
