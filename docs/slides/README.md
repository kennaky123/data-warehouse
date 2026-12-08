# Danh mục Tài liệu Slide Data Warehouse

Thư mục này lưu trữ toàn bộ bài giảng Data Warehouse gồm bản gốc PDF (`pdf/`) và bản chuyển đổi sang Markdown (`md/`) để AI agent và thành viên dự án tra cứu nhanh.

- **Nguồn PDF gốc:** `C:\Users\chipt\OneDrive\Máy tính\data-warehouse\`
- **Script chuyển đổi:** [`scripts/convert_slides.py`](../../scripts/convert_slides.py)

## Mục lục 6 chương

| Chương | Tiêu đề | Số slide | Nội dung chính | Markdown | PDF gốc |
| :---: | --- | :---: | --- | --- | --- |
| 1 | Data Warehouse Concepts | 65 | Khái niệm DW, OLTP vs DW, Kiến trúc 4 tầng (Back-end, DW, OLAP, Front-end), Multidimensional Model, Dimensions, Hierarchies, Measures, OLAP Operations (Roll-up, Drill-down, Slice, Dice, Pivot), BI Tools | [01-data-warehouse-concepts.md](./md/01-data-warehouse-concepts.md) | [PDF](./pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf) |
| 2 | Conceptual Data Warehouse Design | 19 | Conceptual modeling, MultiDim schema, Fact/Measure/Dimension/Level/Attribute, các loại Hierarchy (Balanced, Unbalanced, Generalized, Alternative, Parallel, Nonstrict), Multiple Granularities, Many-to-Many Dimensions, Northwind DW conceptual schema | [02-conceptual-data-warehouse-design.md](./md/02-conceptual-data-warehouse-design.md) | [PDF](./pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf) |
| 3 | Logical Data Warehouse Design | 139 | ROLAP / MOLAP / HOLAP, Star Schema, Snowflake Schema, Fact Constellation, chuyển đổi Conceptual sang Relational, Time Dimension, ánh xạ các loại Hierarchy, SCD (Slowly Changing Dimensions), SQL OLAP (`ROLLUP`, `CUBE`, `GROUPING SETS`, Window Functions), Analysis Services & Mondrian | [03-logical-data-warehouse-design.md](./md/03-logical-data-warehouse-design.md) | [PDF](./pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf) |
| 4 | Querying Data Warehouses | 45 | Ngôn ngữ truy vấn MDX: Tuples & Sets, Basic Queries, Slicing, Navigation, Cross Join, Subqueries, Calculated Members & Named Sets, Relative Navigation, Time Series, Filtering, Sorting, Top/Bottom, Aggregation, bài tập Northwind Cube | [04-querying-data-warehouses.md](./md/04-querying-data-warehouses.md) | [PDF](./pdf/DW%204-%20Querying%20Data%20Warehouses.pdf) |
| 5 | Physical Data Warehouse Design | 53 | Physical modeling, Materialized Views, Data Cube Maintenance & Computation (Summary-Delta), Indexes (Bitmap, Join Index), Evaluation of Star Queries, Partitioning, tối ưu hiệu năng trong SQL Server Analysis Services & Mondrian | [05-physical-data-warehouse-design.md](./md/05-physical-data-warehouse-design.md) | [PDF](./pdf/DW%205-%20Physical%20Data%20WareHouse%20Design.pdf) |
| 6 | Extraction, Transformation, and Loading (ETL) | 61 | Quy trình ETL, BPMN (Activities, Gateways, Events, Swimlanes, Artifacts), Conceptual ETL Design bằng BPMN (Control Tasks, Data Tasks, Rowset Data Tasks), Northwind ETL bằng Microsoft SSIS và Pentaho Kettle | [06-extraction-transformation-and-loading.md](./md/06-extraction-transformation-and-loading.md) | [PDF](./pdf/DW%206_Extraction%2C%20Transformation%2C%20and%20Loading%20%281%29.pdf) |

## Cập nhật lại Markdown khi thêm/sửa slide

1. Đặt file `.pdf` vào `docs/slides/pdf/` và cập nhật danh sách `SLIDE_DECKS` trong [`scripts/convert_slides.py`](../../scripts/convert_slides.py) nếu có deck mới.
2. Chạy lệnh tại thư mục gốc dự án:

```powershell
python scripts/convert_slides.py
```

3. Kiểm tra lại các file `.md` được sinh ra trong `docs/slides/md/`, đặc biệt là các slide có nhiều sơ đồ (khi cần chi tiết trực quan, luôn đối chiếu trực tiếp file PDF gốc trong `docs/slides/pdf/`).
