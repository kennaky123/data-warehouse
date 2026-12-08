"""Single Source of Truth domain constants shared by external feeds and OLTP seeders."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class GeoRegionSpec:
    city_name: str
    province_name: str
    region_name: str
    country_name: str
    region_code: str
    population: int


@dataclass(frozen=True)
class CategorySpec:
    id: int
    name: str
    description: str


@dataclass(frozen=True)
class SubcategorySpec:
    id: int
    category_id: int
    name: str


@dataclass(frozen=True)
class SupplierSpec:
    id: int
    name: str
    origin_country: str
    origin_region: str
    contact_email: str


@dataclass(frozen=True)
class ProductSpec:
    id: int
    sku: str
    name: str
    brand: str
    subcategory_id: int
    supplier_id: int
    list_price_vnd: Decimal
    unit_cost_vnd: Decimal
    is_discontinued: bool = False


@dataclass(frozen=True)
class WarehouseSpec:
    id: int
    warehouse_code: str
    name: str
    city_name: str
    province_name: str
    country_name: str
    capacity_units: int


@dataclass(frozen=True)
class PromotionSpec:
    id: int
    promo_code: str
    promo_name: str
    promo_type: str
    discount_pct: Decimal
    start_date: date
    end_date: date
    is_active: bool = True


@dataclass(frozen=True)
class EmployeeSpec:
    id: int
    employee_code: str
    full_name: str
    role_title: str
    manager_id: int | None
    hire_date: date
    assigned_cities: tuple[str, ...]


GEO_REGIONS: tuple[GeoRegionSpec, ...] = (
    # Miền Bắc (7)
    GeoRegionSpec("Hà Nội", "Hà Nội", "Miền Bắc", "Vietnam", "NORTH", 8500000),
    GeoRegionSpec("Hải Phòng", "Hải Phòng", "Miền Bắc", "Vietnam", "NORTH", 2100000),
    GeoRegionSpec("Hạ Long", "Quảng Ninh", "Miền Bắc", "Vietnam", "NORTH", 320000),
    GeoRegionSpec("Bắc Ninh", "Bắc Ninh", "Miền Bắc", "Vietnam", "NORTH", 1500000),
    GeoRegionSpec("Thái Nguyên", "Thái Nguyên", "Miền Bắc", "Vietnam", "NORTH", 1350000),
    GeoRegionSpec("Nam Định", "Nam Định", "Miền Bắc", "Vietnam", "NORTH", 1880000),
    GeoRegionSpec("Vĩnh Yên", "Vĩnh Phúc", "Miền Bắc", "Vietnam", "NORTH", 1200000),
    # Miền Trung (7)
    GeoRegionSpec("Đà Nẵng", "Đà Nẵng", "Miền Trung", "Vietnam", "CENTRAL", 1250000),
    GeoRegionSpec("Huế", "Thừa Thiên Huế", "Miền Trung", "Vietnam", "CENTRAL", 1170000),
    GeoRegionSpec("Nha Trang", "Khánh Hòa", "Miền Trung", "Vietnam", "CENTRAL", 1260000),
    GeoRegionSpec("Vinh", "Nghệ An", "Miền Trung", "Vietnam", "CENTRAL", 560000),
    GeoRegionSpec("Quy Nhơn", "Bình Định", "Miền Trung", "Vietnam", "CENTRAL", 510000),
    GeoRegionSpec("Thanh Hóa", "Thanh Hóa", "Miền Trung", "Vietnam", "CENTRAL", 615000),
    GeoRegionSpec("Đà Lạt", "Lâm Đồng", "Miền Trung", "Vietnam", "CENTRAL", 410000),
    # Miền Nam (7)
    GeoRegionSpec("Hồ Chí Minh", "Hồ Chí Minh", "Miền Nam", "Vietnam", "SOUTH", 9450000),
    GeoRegionSpec("Cần Thơ", "Cần Thơ", "Miền Nam", "Vietnam", "SOUTH", 1260000),
    GeoRegionSpec("Biên Hòa", "Đồng Nai", "Miền Nam", "Vietnam", "SOUTH", 1150000),
    GeoRegionSpec("Thủ Dầu Một", "Bình Dương", "Miền Nam", "Vietnam", "SOUTH", 360000),
    GeoRegionSpec("Vũng Tàu", "Bà Rịa - Vũng Tàu", "Miền Nam", "Vietnam", "SOUTH", 430000),
    GeoRegionSpec("Mỹ Tho", "Tiền Giang", "Miền Nam", "Vietnam", "SOUTH", 240000),
    GeoRegionSpec("Rạch Giá", "Kiên Giang", "Miền Nam", "Vietnam", "SOUTH", 250000),
)

GEO_BY_CITY: dict[str, GeoRegionSpec] = {geo.city_name: geo for geo in GEO_REGIONS}


CATEGORIES: tuple[CategorySpec, ...] = (
    CategorySpec(1, "Laptop", "Ultrabooks, gaming laptops, and mobile workstations"),
    CategorySpec(2, "Smartphone", "Flagship, mid-range, and foldable smartphones"),
    CategorySpec(3, "Tablet & Audio", "Pro tablets, wireless earbuds, and smartwatches"),
    CategorySpec(4, "Accessories", "Keyboards, mice, USB-C hubs, and chargers"),
)


SUBCATEGORIES: tuple[SubcategorySpec, ...] = (
    SubcategorySpec(1, 1, "Ultrabook"),
    SubcategorySpec(2, 1, "Gaming Laptop"),
    SubcategorySpec(3, 1, "Workstation"),
    SubcategorySpec(4, 2, "Flagship Phone"),
    SubcategorySpec(5, 2, "Mid-range Phone"),
    SubcategorySpec(6, 2, "Foldable Phone"),
    SubcategorySpec(7, 3, "Pro Tablet"),
    SubcategorySpec(8, 3, "Wireless Earbuds"),
    SubcategorySpec(9, 3, "Smartwatch"),
    SubcategorySpec(10, 4, "Mechanical Keyboard"),
    SubcategorySpec(11, 4, "Gaming Mouse"),
    SubcategorySpec(12, 4, "USB-C Hub & Charger"),
)


SUPPLIERS: tuple[SupplierSpec, ...] = (
    SupplierSpec(1, "VinTech Distribution VN", "Vietnam", "Southeast Asia", "sales@vintech-dist.vn"),
    SupplierSpec(2, "FPT Trading Vietnam", "Vietnam", "Southeast Asia", "partners@fpt-trading.vn"),
    SupplierSpec(3, "Sony Electronics Japan", "Japan", "East Asia", "b2b@sony-jp.example"),
    SupplierSpec(4, "Fujitsu Devices Tokyo", "Japan", "East Asia", "orders@fujitsu-jp.example"),
    SupplierSpec(5, "Samsung Electronics Korea", "Korea", "East Asia", "supply@samsung-kr.example"),
    SupplierSpec(6, "Apple Distribution USA", "USA", "North America", "apac@apple-dist.example"),
    SupplierSpec(7, "Dell Technologies USA", "USA", "North America", "channel@dell-us.example"),
    SupplierSpec(8, "Sennheiser Audio Germany", "Germany", "Europe", "export@sennheiser-de.example"),
)


PRODUCTS: tuple[ProductSpec, ...] = (
    # Laptop (subcategories 1..3)
    ProductSpec(1, "SKU-LAP-001", "MacBook Pro 14 M4", "Apple", 1, 6, Decimal("42990000.00"), Decimal("33500000.00")),
    ProductSpec(2, "SKU-LAP-002", "Dell XPS 13 OLED", "Dell", 1, 7, Decimal("35990000.00"), Decimal("27900000.00")),
    ProductSpec(3, "SKU-LAP-003", "Fujitsu Lifebook U94", "Fujitsu", 1, 4, Decimal("31990000.00"), Decimal("24500000.00")),
    ProductSpec(4, "SKU-LAP-004", "Dell Alienware M16", "Dell", 2, 7, Decimal("52990000.00"), Decimal("41800000.00")),
    ProductSpec(5, "SKU-LAP-005", "VinTech Nitro Pro 16", "VinTech", 2, 1, Decimal("26990000.00"), Decimal("20500000.00")),
    ProductSpec(6, "SKU-LAP-006", "Dell Precision 5690", "Dell", 3, 7, Decimal("64990000.00"), Decimal("51200000.00")),
    ProductSpec(7, "SKU-LAP-007", "MacBook Pro 16 M4 Max", "Apple", 3, 6, Decimal("79990000.00"), Decimal("63500000.00")),
    ProductSpec(8, "SKU-LAP-008", "Fujitsu Celsius H7510", "Fujitsu", 3, 4, Decimal("48990000.00"), Decimal("38200000.00")),
    # Smartphone (subcategories 4..6)
    ProductSpec(9, "SKU-PHN-001", "iPhone 16 Pro Max 256GB", "Apple", 4, 6, Decimal("34990000.00"), Decimal("27400000.00")),
    ProductSpec(10, "SKU-PHN-002", "Galaxy S25 Ultra 256GB", "Samsung", 4, 5, Decimal("32990000.00"), Decimal("25200000.00")),
    ProductSpec(11, "SKU-PHN-003", "Sony Xperia 1 VI", "Sony", 4, 3, Decimal("29990000.00"), Decimal("23100000.00")),
    ProductSpec(12, "SKU-PHN-004", "Galaxy A56 5G", "Samsung", 5, 5, Decimal("10990000.00"), Decimal("8200000.00")),
    ProductSpec(13, "SKU-PHN-005", "iPhone 16e 128GB", "Apple", 5, 2, Decimal("16990000.00"), Decimal("13100000.00")),
    ProductSpec(14, "SKU-PHN-006", "Sony Xperia 10 VI", "Sony", 5, 3, Decimal("11490000.00"), Decimal("8700000.00")),
    ProductSpec(15, "SKU-PHN-007", "Galaxy Z Fold6 512GB", "Samsung", 6, 5, Decimal("43990000.00"), Decimal("34100000.00")),
    ProductSpec(16, "SKU-PHN-008", "Galaxy Z Flip6 256GB", "Samsung", 6, 2, Decimal("26990000.00"), Decimal("20400000.00")),
    # Tablet & Audio (subcategories 7..9)
    ProductSpec(17, "SKU-TAB-001", "iPad Pro 13 M4", "Apple", 7, 6, Decimal("36990000.00"), Decimal("28900000.00")),
    ProductSpec(18, "SKU-TAB-002", "Galaxy Tab S10 Ultra", "Samsung", 7, 5, Decimal("30990000.00"), Decimal("23800000.00")),
    ProductSpec(19, "SKU-AUD-001", "Sennheiser Momentum TW4", "Sennheiser", 8, 8, Decimal("7490000.00"), Decimal("5400000.00")),
    ProductSpec(20, "SKU-AUD-002", "Sony WF-1000XM5", "Sony", 8, 3, Decimal("6490000.00"), Decimal("4650000.00")),
    ProductSpec(21, "SKU-AUD-003", "AirPods Pro 2 USB-C", "Apple", 8, 6, Decimal("6190000.00"), Decimal("4450000.00")),
    ProductSpec(22, "SKU-WCH-001", "Apple Watch Ultra 2", "Apple", 9, 6, Decimal("21990000.00"), Decimal("16900000.00")),
    ProductSpec(23, "SKU-WCH-002", "Galaxy Watch Ultra", "Samsung", 9, 5, Decimal("15990000.00"), Decimal("11900000.00")),
    ProductSpec(24, "SKU-AUD-004", "Sennheiser Momentum 4", "Sennheiser", 8, 8, Decimal("8990000.00"), Decimal("6500000.00")),
    # Accessories (subcategories 10..12)
    ProductSpec(25, "SKU-ACC-001", "VinTech KeyPro TKL", "VinTech", 10, 1, Decimal("2490000.00"), Decimal("1650000.00")),
    ProductSpec(26, "SKU-ACC-002", "Dell Premier Keyboard KB900", "Dell", 10, 7, Decimal("2990000.00"), Decimal("2050000.00")),
    ProductSpec(27, "SKU-ACC-003", "Fujitsu Silent Pro Mouse", "Fujitsu", 11, 4, Decimal("1290000.00"), Decimal("820000.00")),
    ProductSpec(28, "SKU-ACC-004", "VinTech HyperGlide X", "VinTech", 11, 1, Decimal("1590000.00"), Decimal("980000.00")),
    ProductSpec(29, "SKU-ACC-005", "FPT GaN 100W 4-Port Hub", "FPT", 12, 2, Decimal("1490000.00"), Decimal("920000.00")),
    ProductSpec(30, "SKU-ACC-006", "Dell Thunderbolt 4 Dock", "Dell", 12, 7, Decimal("6890000.00"), Decimal("4800000.00")),
)


WAREHOUSES: tuple[WarehouseSpec, ...] = (
    WarehouseSpec(1, "WH-HN", "TechRetail Hub Hà Nội", "Hà Nội", "Hà Nội", "Vietnam", 15000),
    WarehouseSpec(2, "WH-DN", "TechRetail Hub Đà Nẵng", "Đà Nẵng", "Đà Nẵng", "Vietnam", 8000),
    WarehouseSpec(3, "WH-HCM", "TechRetail Hub Hồ Chí Minh", "Hồ Chí Minh", "Hồ Chí Minh", "Vietnam", 20000),
    WarehouseSpec(4, "WH-CT", "TechRetail Hub Cần Thơ", "Cần Thơ", "Cần Thơ", "Vietnam", 6500),
)


PROMOTIONS: tuple[PromotionSpec, ...] = (
    PromotionSpec(1, "TET2025", "Tết Nguyên Đán Sale", "SEASONAL", Decimal("0.1000"), date(2025, 1, 1), date(2025, 2, 15)),
    PromotionSpec(2, "SUMMER2025", "Summer Tech Fest", "SEASONAL", Decimal("0.0800"), date(2025, 6, 1), date(2025, 8, 31)),
    PromotionSpec(3, "WELCOME5", "New Member 5% Voucher", "VOUCHER", Decimal("0.0500"), date(2025, 1, 1), date(2026, 12, 31)),
    PromotionSpec(4, "TECHVIP10", "TechVIP 10% Voucher", "VOUCHER", Decimal("0.1000"), date(2025, 1, 1), date(2026, 12, 31)),
    PromotionSpec(5, "B2B_CORP15", "Enterprise Contract 15%", "B2B_CONTRACT", Decimal("0.1500"), date(2025, 1, 1), date(2026, 12, 31)),
    PromotionSpec(6, "FLASH1212", "12.12 Flash Deal", "FLASH_SALE", Decimal("0.1200"), date(2025, 12, 1), date(2026, 12, 15)),
)


# 4-level unbalanced reporting hierarchy (depth 0..3; leaves at depths 1, 2, 3)
EMPLOYEES: tuple[EmployeeSpec, ...] = (
    EmployeeSpec(1, "EMP-001", "Trần Quốc Bảo", "Chief Executive Officer", None, date(2020, 1, 10), ("Hà Nội", "Đà Nẵng", "Hồ Chí Minh")),
    EmployeeSpec(2, "EMP-002", "Lê Hoàng Nam", "Director North", 1, date(2020, 6, 1), ("Hà Nội", "Hải Phòng", "Hạ Long")),
    EmployeeSpec(3, "EMP-003", "Phạm Thu Hà", "Director Central", 1, date(2020, 7, 15), ("Đà Nẵng", "Huế", "Nha Trang")),
    EmployeeSpec(4, "EMP-004", "Nguyễn Tấn Phát", "Director South", 1, date(2020, 8, 1), ("Hồ Chí Minh", "Cần Thơ", "Biên Hòa")),
    EmployeeSpec(5, "EMP-005", "Võ Minh Tuấn", "Enterprise Key Account Director", 1, date(2021, 2, 10), ("Hà Nội", "Hồ Chí Minh")),
    EmployeeSpec(6, "EMP-006", "Đặng Ngọc Linh", "Sales Lead North", 2, date(2021, 5, 20), ("Hà Nội", "Bắc Ninh")),
    EmployeeSpec(7, "EMP-007", "Hoàng Gia Huy", "Sales Lead Central", 3, date(2021, 9, 1), ("Đà Nẵng", "Vinh", "Quy Nhơn")),
    EmployeeSpec(8, "EMP-008", "Bùi Thảo Vy", "Sales Lead South", 4, date(2022, 1, 15), ("Hồ Chí Minh", "Thủ Dầu Một")),
    EmployeeSpec(9, "EMP-009", "Trịnh Công Sơn", "Sales Rep Mekong", 4, date(2022, 4, 1), ("Cần Thơ", "Mỹ Tho")),
    EmployeeSpec(10, "EMP-010", "Ngô Phương Anh", "Sales Rep Hanoi", 6, date(2023, 3, 10), ("Hà Nội",)),
    EmployeeSpec(11, "EMP-011", "Vũ Đức Mạnh", "Sales Rep North Provinces", 6, date(2023, 6, 1), ("Hải Phòng", "Thái Nguyên", "Nam Định")),
    EmployeeSpec(12, "EMP-012", "Huỳnh Thanh Tâm", "Sales Rep HCMC", 8, date(2023, 9, 15), ("Hồ Chí Minh", "Vũng Tàu")),
)
