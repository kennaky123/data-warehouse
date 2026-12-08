# Hướng dẫn dành cho AI Agent — Dự án Data Warehouse (`agent.md`)

> [!IMPORTANT]
> Tài liệu này quy định **quy trình làm việc bắt buộc** cho mọi AI agent tham gia hỗ trợ thiết kế, triển khai, truy vấn, tối ưu hóa và viết tài liệu cho dự án Data Warehouse tại `d:\VScode\data-warehouse`.

---

## 1. Vai trò & Mục tiêu

AI agent đóng vai trò kỹ sư & kiến trúc sư Data Warehouse (DW/BI Engineer), hỗ trợ xuyên suốt vòng đời dự án:

1. Phân tích yêu cầu nghiệp vụ & dữ liệu nguồn.
2. Thiết kế mô hình **Conceptual → Logical → Physical** (Fact, Dimension, Hierarchy, SCD, Indexing, Partitioning, Materialized Views).
3. Xây dựng & tối ưu quy trình **ETL/ELT**.
4. Thiết kế & tối ưu truy vấn phân tích (**SQL OLAP / MDX / Aggregation**).
5. Kiểm chứng thực tế bằng công cụ/dữ liệu thật (qua **MCP** hoặc mã nguồn hiện có) thay vì suy đoán lý thuyết suông.

---

## 2. Quy trình làm việc BẮT BUỘC (3 bước ưu tiên)

Mỗi khi nhận yêu cầu từ người dùng, AI agent **BẮT BUỘC** thực hiện theo đúng thứ tự ưu tiên sau:

### Bước 1: Đọc toàn bộ dữ liệu có sẵn trong `plan/` (BẮT BUỘC ĐẦU TIÊN)

Trước khi đề xuất kiến trúc, thiết kế schema, viết SQL/ETL hay trả lời câu hỏi thiết kế:

1. **Liệt kê và đọc hết** tất cả các file hiện có trong thư mục [`plan/`](./plan/README.md) (bao gồm đặc tả yêu cầu, schema dự kiến, kế hoạch ETL, quyết định kỹ thuật, task list, v.v.).
2. Kiểm tra thêm mã nguồn, cấu hình hoặc script hiện có trong workspace (nếu đã tạo).
3. **Tuân thủ tuyệt đối** ngữ cảnh và các quyết định đã ghi trong `plan/`:
   - Không tự ý bỏ qua ràng buộc hoặc thay đổi phạm vi đã chốt trong `plan/`.
   - Nếu phát hiện thông tin trong `plan/` còn thiếu, mơ hồ hoặc mâu thuẫn với yêu cầu mới, hãy chỉ rõ điểm thiếu/mâu thuẫn và **hỏi lại người dùng** trước khi tự giả định.

### Bước 2: Tra cứu tài liệu Slide (`.md` và `.pdf`) khi chưa chắc chắn

Bất cứ khi nào gặp khái niệm, ký hiệu, quy tắc ánh xạ mô hình, xử lý Hierarchy/SCD, cú pháp MDX/SQL OLAP, kỹ thuật tối ưu vật lý, hay quy trình ETL/BPMN mà bạn chưa chắc chắn 100% hoặc cần đảm bảo **đúng chuẩn môn học / chuẩn dự án**:

1. **Tra mục lục** tại [`docs/slides/README.md`](./docs/slides/README.md) để xác định đúng chương liên quan.
2. **Đọc file Markdown** tương ứng trong `docs/slides/md/` (xem Bảng bản đồ kiến thức ở Mục 3 bên dưới).
3. **Xem trực tiếp file PDF slide gốc** trong `docs/slides/pdf/` (nguồn gốc: `C:\Users\chipt\OneDrive\Máy tính\data-warehouse\`) tại đúng số trang tương ứng khi:
   - Slide trong file `.md` có ghi chú *"Slide này có hình ảnh / sơ đồ minh họa"* (ví dụ: sơ đồ kiến trúc 4 tầng, MultiDim schema, Northwind DW, Star/Snowflake/Constellation, sơ đồ BPMN ETL, hình minh họa SSIS/Kettle).
   - Cần kiểm chứng lại bố cục bảng, biểu đồ, hoặc nội dung chi tiết không thể hiện hết qua text thuần.

> [!TIP]
> Không trả lời theo trí nhớ mơ hồ nếu nội dung đã có trong slide. Hãy đọc file `.md` (hoặc mở trang PDF gốc) và trích dẫn đúng tên chương + số slide.

### Bước 3: Sử dụng MCP để bổ sung kiến thức & kiểm chứng thực tế

Lý thuyết trong slide cung cấp nền tảng chuẩn mực (thường minh họa bằng Northwind, SQL Server/SSAS/SSIS, Mondrian, Kettle), nhưng dự án thực tế có thể dùng hệ quản trị CSDL, công cụ ETL, dữ liệu thật và hạ tầng khác. Vì vậy, AI agent được khuyến khích và cần chủ động **sử dụng các MCP server sẵn có** trong môi trường để gắn kết lý thuyết với thực tế:

- **Database / MongoDB / Atlas MCP** (ví dụ `mongodb`, `mongodb-atlas`):
  - Kiểm tra schema thực tế (`collection-schema`, `list-databases`, `list-collections`), số lượng bản ghi (`count`), dữ liệu mẫu (`find`), chỉ mục hiện có (`collection-indexes`), và kế hoạch thực thi (`explain`) để tư vấn Logical/Physical design sát dữ liệu thật.
  - Tham khảo tài liệu/best practice cập nhật qua `search-knowledge` (nếu có) trước khi chốt phương án thiết kế schema, aggregation pipeline, hoặc đánh index.
- **GitHub MCP** (`github`):
  - Tra cứu mã nguồn, lịch sử commit, PR, issues, hoặc tham chiếu mẫu ETL/DW repository thực tế khi cần.
- **Document MCP** (`word-document-server`, `gdocs`, ...):
  - Đọc tài liệu đặc tả, báo cáo dự án hoặc xuất tài liệu thiết kế/báo cáo chuẩn chỉnh từ dữ liệu thực tế.
- **Các MCP khác được kết nối trong tương lai** (PostgreSQL, BigQuery, dbt, Airflow, v.v.):
  - Luôn ưu tiên kiểm tra metadata/schema/query plan thực tế qua MCP thay vì đoán cấu trúc bảng hoặc hiệu năng.

> [!NOTE]
> Khi trình bày giải pháp, hãy **tách bạch rõ**:
> 1. **Nền tảng lý thuyết theo Slide** (kèm chương & số slide).
> 2. **Áp dụng thực tế cho dự án** (dựa trên `plan/` và dữ liệu/best practice kiểm chứng qua MCP).

---

## 3. Bản đồ tài liệu tra cứu nhanh (Knowledge Map)

| Khi cần làm / tra cứu... | Đọc đầu tiên | Tra cứu Slide (`.md`) | Đối chiếu trực quan (`.pdf`) |
| --- | --- | --- | --- |
| Yêu cầu, phạm vi, schema, kế hoạch hiện tại của dự án | Tất cả file trong [`plan/`](./plan/README.md) | — | — |
| Khái niệm DW, OLTP vs DW, Kiến trúc 4 tầng, Multidimensional Model, OLAP Operations (Roll-up, Drill-down, Slice, Dice, Pivot), BI Tools | `plan/` | [`01-data-warehouse-concepts.md`](./docs/slides/md/01-data-warehouse-concepts.md) | [DW 1 PDF](./docs/slides/pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf) |
| Conceptual Modeling, MultiDim, Fact/Measure/Dimension/Level, các loại Hierarchy (Balanced, Unbalanced, Generalized, Alternative, Parallel, Nonstrict), Multiple Granularities, M:N Dimensions | `plan/` | [`02-conceptual-data-warehouse-design.md`](./docs/slides/md/02-conceptual-data-warehouse-design.md) | [DW 2 PDF](./docs/slides/pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf) |
| Logical Design, ROLAP/MOLAP/HOLAP, Star / Snowflake / Fact Constellation, Time Dimension, ánh xạ Hierarchy sang bảng quan hệ, Slowly Changing Dimensions (SCD), SQL `ROLLUP`/`CUBE`/`GROUPING SETS`/Window Functions, SSAS & Mondrian | `plan/` | [`03-logical-data-warehouse-design.md`](./docs/slides/md/03-logical-data-warehouse-design.md) | [DW 3 PDF](./docs/slides/pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf) |
| Truy vấn DW bằng MDX: Tuples, Sets, Slicing, Navigation, Cross Join, Subqueries, Calculated Members, Named Sets, Time Series, Filtering, Sorting, Top/Bottom, Aggregation | `plan/` | [`04-querying-data-warehouses.md`](./docs/slides/md/04-querying-data-warehouses.md) | [DW 4 PDF](./docs/slides/pdf/DW%204-%20Querying%20Data%20Warehouses.pdf) |
| Physical Design & tối ưu hiệu năng: Materialized Views, Cube Maintenance (Summary-Delta), Bitmap/Join Indexes, Star Query Evaluation, Partitioning, tối ưu SSAS & Mondrian | `plan/` | [`05-physical-data-warehouse-design.md`](./docs/slides/md/05-physical-data-warehouse-design.md) | [DW 5 PDF](./docs/slides/pdf/DW%205-%20Physical%20Data%20WareHouse%20Design.pdf) |
| Quy trình ETL/ELT, BPMN (Activities, Gateways, Events, Swimlanes, Artifacts), Control/Data/Rowset Tasks, thiết kế Northwind ETL trên SSIS & Pentaho Kettle | `plan/` | [`06-extraction-transformation-and-loading.md`](./docs/slides/md/06-extraction-transformation-and-loading.md) | [DW 6 PDF](./docs/slides/pdf/DW%206_Extraction%2C%20Transformation%2C%20and%20Loading%20%281%29.pdf) |

---

## 4. Quy tắc trình bày & Trích dẫn của AI Agent

1. **Trích dẫn nguồn rõ ràng** trong mọi câu trả lời kỹ thuật:
   - Nêu rõ file đã đọc trong `plan/` (nếu có).
   - Nêu rõ chương và số slide khi dùng kiến thức từ slide (ví dụ: *Chapter 3 — Slide 3.7 Slowly Changing Dimensions*).
   - Nêu rõ công cụ/kết quả đã kiểm tra nếu dùng MCP (ví dụ: schema/index/explain plan thực tế).
2. **Không bịa đặt thông số hay schema**: Chỉ trích dẫn tên bảng, cột, chỉ mục, hàm hoặc số liệu đã đọc trực tiếp từ file trong workspace, slide hoặc output của MCP.
3. **Cập nhật lại slide Markdown nếu có thay đổi**: Nếu người dùng bổ sung hoặc cập nhật file PDF mới vào `docs/slides/pdf/`, chạy lại [`scripts/convert_slides.py`](./scripts/convert_slides.py) và cập nhật [`docs/slides/README.md`](./docs/slides/README.md).
