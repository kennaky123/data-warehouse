# Chapter 4: Querying Data Warehouses

- **File PDF trong dự án:** [DW 4- Querying Data Warehouses.pdf](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf)
- **Nguồn gốc:** `C:\Users\chipt\OneDrive\Máy tính\data-warehouse\DW 4- Querying Data Warehouses.pdf`
- **Tổng số slide:** 45

---

## Slide 1: Nhân bản – Phụng sự – Khai phóng

Data Warehouse

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 1](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=1) nếu cần chi tiết trực quan.*

---

## Slide 2

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 2](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=2) nếu cần chi tiết trực quan.*

---

## Slide 3

- 4.1.1 Tuples and Sets, Two fundamental concepts in MDX are tuples and sets. Intuitively, a tuple identifies a single cell in a multidimensional cube. A tuple is defined by stating one member from one or several dimensions of the cube.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 3](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=3) nếu cần chi tiết trực quan.*

---

## Slide 4

- 4.1.2 Basic Queries,
- The syntax of a typical MDX query is as follows:
- SELECT ⟨ axis specification ⟩
- FROM ⟨ cube ⟩
- [ WHERE⟨ slicer specification ⟩ ]
- As can be seen, at a first glance, MDX resembles SQL, but as we will see in this chapter, the two languages differ in several significant ways.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 4](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=4) nếu cần chi tiết trực quan.*

---

## Slide 5

- 4.1.3 Slicing, Removes a dimension from a cube by fixing a single value in a level of the dimension.
- To restrict the result to Belgium, we can write the following query:
- SELECT Measures.MEMBERS ON COLUMNS, [Order Date].Year.MEMBERS ON ROWS
- FROM Sales
- WHERE (Customer.Country.Belgium)

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 5](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=5) nếu cần chi tiết trực quan.*

---

## Slide 6

- 4.1.4 Navigation
- SELECT [Order Date].Year.MEMBERS ON COLUMNS,
- {Customer.Country.France,Customer.Country.Italy} ON ROWS
- FROM Sales
- WHERE Measures.[Sales Amount]
- SELECT [Order Date].Year.MEMBERS ON COLUMNS,
- NON EMPTY { Customer.France.CHILDREN, Customer.Italy.CHILDREN } ON ROWS
- FROM Sales
- WHERE Measures.[Sales Amount]

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 6](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=6) nếu cần chi tiết trực quan.*

---

## Slide 7

- 4.1.5 Cross Join
- SELECT Product.Category.MEMBERS ON COLUMNS,
- CROSSJOIN(Customer.Country.MEMBERS,
- [Order Date].Calendar.Quarter.MEMBERS) ON ROWS
- FROM Sales
- WHERE Measures.[Sales Amount]
- SELECT Product.Category.MEMBERS ON COLUMNS,
- Customer.Country.MEMBERS *
- [Order Date].Calendar.Quarter.MEMBERS ON ROWS
- FROM Sales
- WHERE Measures.[Sales Amount]

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 7](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=7) nếu cần chi tiết trực quan.*

---

## Slide 8

- 4.1.6 Subqueries
- SELECT Measures.[Sales Amount] ON COLUMNS,
- [Order Date].Calendar.Quarter.MEMBERS ON ROWS
- FROM (SELECT { Product.Category.Beverages,
- Product.Category.Condiments } ON COLUMNS
- FROM Sales)
- SELECT Measures.[Sales Amount] ON COLUMNS,
- [Order Date].Calendar.Quarter.MEMBERS *
- Product.Category.MEMBERS ON ROWS
- FROM ( SELECT { Product.Category.Beverages,
- Product.Category.Condiments } ON COLUMNS
- FROM Sales )

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 8](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=8) nếu cần chi tiết trực quan.*

---

## Slide 9

- 4.1.7 Calculated Members and Named Sets
- WITH MEMBER Measures.Profit% AS

(Measures.[Sales Amount] - Measures.[Freight]) / (Measures.[Sales Amount]),
FORMAT STRING = '#0.00%'
- SELECT { [Sales Amount], Freight, Profit% } ON COLUMNS,

Customer.Country ON ROWS
- FROM Sales
- WITH MEMBER Product.Categories.[All].[Meat & Fish] AS

Product.Categories.[Meat/Poultry] + Product.Categories.[Seafood]
- SELECT { Measures.[Unit Price], Measures.Quantity, Measures.Discount,

Measures.[Sales Amount] } ON COLUMNS,
Category.ALLMEMBERS ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 9](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=9) nếu cần chi tiết trực quan.*

---

## Slide 10

- 4.1.8 Relative Navigation
- WITH MEMBER Measures.[Percentage Sales] AS
- (Measures.[Sales Amount], Customer.Geography.CURRENTMEMBER) /
- (Measures.[Sales Amount], Customer.Geography.CURRENTMEMBER.PARENT),
- FORMAT STRING = '#0.00%'
- SELECT {Measures.[Sales Amount], Measures.[Percentage Sales] }
- ON COLUMNS, DESCENDANTS(Customer.Europe,
- Customer.Country, SELF AND BEFORE) ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 10](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=10) nếu cần chi tiết trực quan.*

---

## Slide 11

- 4.1.8 Relative Navigation
- SELECT Product.Category.MEMBERS ON COLUMNS,
- GENERATE({Customer.Belgium, Customer.France},
- DESCENDANTS(Customer.Geography.CURRENTMEMBER,
- [Company Name])) ON ROWS
- FROM Sales
- WHERE Measures.[Sales Amount]

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 11](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=11) nếu cần chi tiết trực quan.*

---

## Slide 12

- 4.1.9 Time Series Functions
- WITH MEMBER Measures.[Previous Year] AS
- (Measures.[Net Sales],
- PARALLELPERIOD([Order Date].Calendar.Quarter, 4)),
- FORMAT STRING = '$###,##0.00’
- MEMBER Measures.[Net Sales Growth] AS
- Measures.[Net Sales] - Measures.[Previous Year],
- FORMAT STRING = '$###,##0.00; $-###,##0.00'
- SELECT { [Net Sales], [Previous Year], [Net Sales Growth] } ON COLUMNS,
- [Order Date].Calendar.Quarter ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 12](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=12) nếu cần chi tiết trực quan.*

---

## Slide 13

- 4.1.9 Time Series Functions
- WITH MEMBER Measures.[Quantity Difference] AS
- (Measures.[Quantity]) - (Measures.[Quantity],
- OPENINGPERIOD([Order Date].Calendar.Month,
- [Order Date].Calendar.CURRENTMEMBER.PARENT))
- SELECT { Measures.[Quantity], Measures.[Quantity Difference] } ON COLUMNS,
- [Order Date].Calendar.[Month] ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 13](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=13) nếu cần chi tiết trực quan.*

---

## Slide 14

- 4.1.10 Filtering
- SELECT Product.Category.MEMBERS ON COLUMNS,
- FILTER(Customer.City.MEMBERS, (Measures.[Sales Amount],
- [Order Date].Calendar.[1997]) > 25000) ON ROWS
- FROM Sales
- WHERE (Measures.[Net Sales Growth], [Order Date].Calendar.[1997])

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 14](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=14) nếu cần chi tiết trực quan.*

---

## Slide 15

4.1.10 Filtering
WITH MEMBER Measures.[Profit%] AS
(Measures.[Sales Amount] - Measures.[Freight]) /
(Measures.[Sales Amount]), FORMAT STRING = '#0.00%'
MEMBER Measures.[Profit%City] AS
(Measures.[Profit%],
Customer.Geography.CURRENTMEMBER.PARENT),
FORMAT STRING = '#0.00%'
SELECT { Measures.[Sales Amount], Measures.[Freight], Measures.[Net Sales],
Measures.[Profit%], Measures.[Profit%City] } ON COLUMNS,
FILTER(NONEMPTY(Customer.Customer.MEMBERS),
(Measures.[Profit%]) < (Measures.[Profit%City])) ON ROWS
FROM Sales
WHERE [Order Date].Calendar.[1997]

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 15](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=15) nếu cần chi tiết trực quan.*

---

## Slide 16

- 4.1.11 Sorting
- SELECT Measures.[Sales Amount] ON COLUMNS,
- NON EMPTY GENERATE(
- ORDER( Customer.Geography.Continent.ALLMEMBERS,
- Customer.Geography.CURRENTMEMBER.NAME, BASC ),
- ORDER( { Customer.Geography.CURRENTMEMBER } *
- Product.Categories.Category.ALLMEMBERS,
- Product.Categories.CURRENTMEMBER.NAME, BASC ) ) ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 16](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=16) nếu cần chi tiết trực quan.*

---

## Slide 17

- 4.1.12 Top and Bottom Analysis
- SELECT Measures.MEMBERS ON COLUMNS,
- HEAD(ORDER(Customer.Geography.City.MEMBERS,
- Measures.[Sales Amount], BDESC), 3) ON ROWS
- FROM Sales
- SELECT Measures.MEMBERS ON COLUMNS,
- TOPCOUNT(Customer.Geography.City.MEMBERS, 3,
- Measures.[Sales Amount]) ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 17](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=17) nếu cần chi tiết trực quan.*

---

## Slide 18

- 4.1.12 Top and Bottom Analysis
- WITH SET SetTop3Cities AS TOPCOUNT(
- Customer.Geography.City.MEMBERS, 3, [Sales Amount])
- MEMBER Customer.Geography.[Top 3 Cities] AS
- AGGREGATE(SetTop3Cities)
- MEMBER Customer.Geography.[Other Cities] AS (Customer.[All]) –
- (Customer.[Top 3 Cities])
- SELECT Measures.MEMBERS ON COLUMNS,
- { SetTop3Cities, [Top 3 Cities], [Other Cities], Customer.[All] } ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 18](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=18) nếu cần chi tiết trực quan.*

---

## Slide 19

4.1.13 Aggregation Functions
WITH MEMBER Measures.[Maximum Sales] AS
MAX(DESCENDANTS([Order Date].Calendar.Year.[1997],
[Order Date].Calendar.Month), Measures.[Sales Amount])
MEMBER Measures.[Minimum Sales] AS
MIN(DESCENDANTS([Order Date].Calendar.Year.[1997],
[Order Date].Calendar.Month), Measures.[Sales Amount])
MEMBER Measures.[Average Sales] AS
AVG(DESCENDANTS([Order Date].Calendar.Year.[1997],
[Order Date].Calendar.Month), Measures.[Sales Amount])
SELECT { [Sales Amount], [Maximum Sales],
[Minimum Sales], [Average Sales] } ON COLUMNS,
Product.Categories.Category.MEMBERS ON ROWS
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 19](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=19) nếu cần chi tiết trực quan.*

---

## Slide 20

- 4.1.13 Aggregation Functions
- WITH MEMBER Measures.[Maximum Sales] AS
- MAX(DESCENDANTS([Order Date].Calendar.Year.[1997],
- [Order Date].Calendar.Month), Measures.[Sales Amount])
- MEMBER Measures.[Maximum Period] AS
- TOPCOUNT(DESCENDANTS([Order Date].Calendar.Year.[1997],
- [Order Date].Calendar.Month), 1,
- Measures.[Sales Amount]).ITEM(0).NAME
- SELECT { [Maximum Sales], [Maximum Period] } ON COLUMNS,
- Product.Categories.Category.MEMBERS ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 20](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=20) nếu cần chi tiết trực quan.*

---

## Slide 21

- 4.1.13 Aggregation Functions
- WITH MEMBER Measures.[Maximum Sales] AS
- MAX(DESCENDANTS([Order Date].Calendar.Year.[1997],
- [Order Date].Calendar.[Month]), Measures.[Sales Amount])
- MEMBER Measures.[Maximum Period] AS
- TOPCOUNT(DESCENDANTS([Order Date].Calendar.Year.[1997],
- [Order Date].Calendar.[Month]), 1,
- Measures.[Sales Amount]).ITEM(0).NAME
- SELECT { [Maximum Sales], [Maximum Period] } ON COLUMNS,
- Product.Categories.Category.MEMBERS *
- Customer.Geography.Country.MEMBERS ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 21](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=21) nếu cần chi tiết trực quan.*

---

## Slide 22

- 4.1.13 Aggregation Functions
- WITH MEMBER Measures.[Customer Count] AS
- COUNT({Measures.[Sales Amount] *
- [Customer].[Company Name].MEMBERS}, EXCLUDEEMPTY)
- SELECT { Measures.[Sales Amount], Measures.[Customer Count] } ON COLUMNS,
- Product.Category.MEMBERS ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 22](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=22) nếu cần chi tiết trực quan.*

---

## Slide 23

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 23](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=23) nếu cần chi tiết trực quan.*

---

## Slide 24

- 4.2 Querying the Northwind Cube in MDX
- SELECT [Order Date].Year.CHILDREN ON COLUMNS,
- NON EMPTY Customer.[Company Name].CHILDREN *
- Product.[Category Name].CHILDREN ON ROWS
- FROM Sales
- WHERE Measures.[Sales Amount]
- SELECT [Order Date].Year.MEMBERS ON COLUMNS,
- NON EMPTY Customer.Country.MEMBERS *
- Supplier.Country.MEMBERS ON ROWS
- FROM Sales
- WHERE Measures.[Sales Amount]

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 24](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=24) nếu cần chi tiết trực quan.*

---

## Slide 25

- 4.2 Querying the Northwind Cube in MDX
- WITH MEMBER Measures.[Previous Year] AS
- (Measures.[Sales Amount],
- PARALLELPERIOD([Order Date].Calendar.Month,12)),
- FORMAT STRING = '$###,##0.00'
- SELECT { Measures.[Sales Amount], Measures.[Previous Year] } ON COLUMNS,
- NON EMPTY ORDER(Customer.Geography.State.MEMBERS,
- Customer.Geography.CURRENTMEMBER.NAME, BASC) *
- [Order Date].Calendar.Month.MEMBERS ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 25](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=25) nếu cần chi tiết trực quan.*

---

## Slide 26

4.2 Querying the Northwind Cube in MDX
WITH MEMBER Measures.[Previous Month] AS
(Measures.[Sales Amount],
[Order Date].Calendar.CURRENTMEMBER.PREVMEMBER),
FORMAT STRING = '$###,##0.00’
MEMBER Measures.[Sales Growth] AS
(Measures.[Sales Amount]) - (Measures.[Previous Month]),
FORMAT STRING = '$###,##0.00; $-###,##0.00’
SELECT { Measures.[Sales Amount], Measures.[Previous Month],
Measures.[Sales Growth] } ON COLUMNS,
NON EMPTY ORDER(Product.Categories.Product.MEMBERS,
Product.Categories.CURRENTMEMBER.NAME, BASC) *
[Order Date].Calendar.Month.MEMBERS ON ROWS
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 26](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=26) nếu cần chi tiết trực quan.*

---

## Slide 27

- 4.2 Querying the Northwind Cube in MDX
- SELECT Measures.[Sales Amount] ON COLUMNS,
- TOPCOUNT(Employee.[Full Name].CHILDREN, 3,
- Measures.[Sales Amount]) ON ROWS
- FROM Sales
- SELECT Measures.[Sales Amount] ON COLUMNS,
- { Customer.Geography.[All],
- TOPPERCENT([Customer].Geography.Country.MEMBERS, 50,
- Measures.[Sales Amount]) } ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 27](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=27) nếu cần chi tiết trực quan.*

---

## Slide 28

- 4.2 Querying the Northwind Cube in MDX
- WITH MEMBER Measures.[Avg Monthly Sales] AS
- AVG(DESCENDANTS([Order Date].Calendar.CURRENTMEMBER,
- [Order Date].Calendar.Month),Measures.[Sales Amount]),
- FORMAT STRING = '$###,##0.00'
- SELECT { Measures.[Sales Amount], Measures.[Avg Monthly Sales] } ON COLUMNS,
- Employee.[Full Name].CHILDREN *
- [Order Date].Calendar.Year.MEMBERS ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 28](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=28) nếu cần chi tiết trực quan.*

---

## Slide 29

- 4.2 Querying the Northwind Cube in MDX
- WITH MEMBER Measures.[TotalDisc] AS
- Measures.Discount * Measures.Quantity *
- Measures.[Unit Price], FORMAT STRING = '$###,##0.00'
- SELECT { Measures.[Sales Amount], [TotalDisc] } ON COLUMNS,
- NON EMPTY ORDER(Product.Categories.Product.MEMBERS,
- Product.Categories.CURRENTMEMBER.NAME, BASC) *
- [Order Date].Calendar.Month.MEMBERS ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 29](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=29) nếu cần chi tiết trực quan.*

---

## Slide 30

- 4.2 Querying the Northwind Cube in MDX
- WITH MEMBER Measures.YTDSales AS
- SUM(PERIODSTODATE([Order Date].Calendar.[Year],
- [Order Date].Calendar.CURRENTMEMBER),
- Measures.[Sales Amount]), FORMAT STRING = '###,##0.00'
- SELECT DESCENDANTS([Order Date].[1996], [Order Date].[Month])
- ON COLUMNS, Product.[Category].MEMBERS ON ROWS
- FROM Sales
- WHERE (Measures.YTDSales)

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 30](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=30) nếu cần chi tiết trực quan.*

---

## Slide 31

- 4.2 Querying the Northwind Cube in MDX
- WITH MEMBER Measures.MovAvg3Months AS
- AVG([Order Date].Calendar.CURRENTMEMBER.LAG(2):
- [Order Date].Calendar.CURRENTMEMBER,
- Measures.[Sales Amount]), FORMAT STRING = '$###,##0.00'
- SELECT [Order Date].Calendar.Month.MEMBERS ON COLUMNS,
- Product.[Category].MEMBERS ON ROWS
- FROM Sales
- WHERE (Measures.MovAvg3Months)

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 31](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=31) nếu cần chi tiết trực quan.*

---

## Slide 32

- 4.2 Querying the Northwind Cube in MDX
- WITH MEMBER Measures.[Personal Sales] AS
- (Employee.Supervision.DATAMEMBER, [Measures].[Sales Amount]),
- FORMAT STRING = '$###,##0.00'
- SELECT { Measures.[Personal Sales], Measures.[Sales Amount] } ON COLUMNS,
- ORDER(Employee.Supervision.MEMBERS - Employee.Supervision.[All],
- Employee.Supervision.CURRENTMEMBER.NAME, BASC) ON ROWS
- FROM Sales
- WHERE [Order Date].Calendar.Year.[1997]

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 32](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=32) nếu cần chi tiết trực quan.*

---

## Slide 33

- 4.2 Querying the Northwind Cube in MDX
- SELECT Measures.[Sales Amount] on COLUMNS,
- Employee.[Full Name].CHILDREN ON ROWS
- FROM Sales
- WHERE [Order Date].Calendar.Year.[1997]
- WITH MEMBER Measures.[NbProducts] AS
- COUNT(NONEMPTY([Order].[Order No].CURRENTMEMBER *
- [Order].[Order Line].MEMBERS))
- SELECT { Measures.[Sales Amount], NbProducts, Quantity } on COLUMNS,
- [Order].[Order No].CHILDREN ON ROWS
- FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 33](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=33) nếu cần chi tiết trực quan.*

---

## Slide 34

4.2 Querying the Northwind Cube in MDX
WITH MEMBER Measures.AvgSales AS
Measures.[Sales Amount]/Measures.[Order No],
FORMAT STRING = '$###,##0.00'
SELECT { Measures.[Order No], [Sales Amount], AvgSales } ON COLUMNS,
NON EMPTY [Order Date].Calendar.Month.MEMBERS ON ROWS
FROM Sales
WITH MEMBER NoCities AS
Measures.[Territories Count]
MEMBER NoStates AS
DISTINCTCOUNT(Employee.[Full Name].CURRENTMEMBER *
City.Geography.State.MEMBERS)
SELECT { Measures.[Sales Amount], Measures.NoCities, Measures.NoStates }
ON COLUMNS, Employee.[Full Name].CHILDREN ON ROWS
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 34](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=34) nếu cần chi tiết trực quan.*

---

## Slide 35

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 35](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=35) nếu cần chi tiết trực quan.*

---

## Slide 36

- 4.3.1 Total sales amount per customer, year, and product category
- SELECT C.CompanyName, T.Year, A.CategoryName,
- FORMAT(SUM(SalesAmount),'$###,##0.00') AS SalesAmount
- FROM Sales S, Customer C, Time T, Product P, Category A
- WHERE S.CustomerKey = C.CustomerKey AND
- S.OrderDateKey = T.TimeKey AND
- S.ProductKey = P.ProductKey AND P.CategoryKey = A.CategoryKey
- GROUP BY C.CompanyName, T.Year, A.CategoryName

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 36](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=36) nếu cần chi tiết trực quan.*

---

## Slide 37

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 37](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=37) nếu cần chi tiết trực quan.*

---

## Slide 38

- 4.3.2 Yearly sales amount for each pair of customer country and supplier countries
- SELECT CO.CountryName AS CustomerCountry,
- SO.CountryName AS SupplierCountry, T.Year,
- FORMAT(SUM(SalesAmount),'$###,##0.00') AS SalesAmount
- FROM Sales F, Customer C, City CC, State CS, Country CO,
- Supplier S, City SC, State SS, Country SO, Time T
- WHERE F.CustomerKey = C.CustomerKey AND C.CityKey = CC.CityKey AND
- CC.StateKey = CS.StateKey AND CS.CountryKey = CO.CountryKey AND
- F.SupplierKey = S.SupplierKey AND S.CityKey = SC.CityKey AND SC.StateKey = SS.StateKey AND
- SS.CountryKey = SO.CountryKey AND F.OrderDateKey = T.TimeKey
- GROUP BY CO.CountryName, SO.CountryName, T.Year
- ORDER BY CO.CountryName, SO.CountryName, T.Year

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 38](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=38) nếu cần chi tiết trực quan.*

---

## Slide 39

- 4.3.3 Three best-selling employees
- SELECT TOP(3) E.FirstName + ' ' + E.LastName AS EmployeeName,
- FORMAT(SUM(F.SalesAmount), '$###,##0.00') AS SalesAmount
- FROM Sales F, Employee E
- WHERE F.EmployeeKey = E.EmployeeKey
- GROUP BY E.FirstName, E.LastName
- ORDER BY SUM(F.SalesAmount) DESC

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 39](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=39) nếu cần chi tiết trực quan.*

---

## Slide 40

4.3.4 Best-selling employee per product and year
WITH SalesProdYearEmp AS (
SELECT P.ProductName, T.Year, SUM(S.SalesAmount) AS SalesAmount,
E.FirstName + ' ' + E.LastName AS EmployeeName FROM Sales S, Employee E, Time T, Product P
FROM Sales S, Employee E, Time T, Product P
WHERE S.EmployeeKey = E.EmployeeKey AND
S.OrderDateKey = T.TimeKey AND S.ProductKey = P.ProductKey
GROUP BY P.ProductName, T.Year, E.FirstName, E.LastName)
SELECT ProductName, Year,
FORMAT(SalesAmount,'$###,##0.00') AS TopSales, EmployeeName AS TopEmployee
FROM SalesProdYearEmp S1
WHERE S1.SalesAmount = (
SELECT MAX(SalesAmount) FROM SalesProdYearEmp S2
WHERE S1.ProductName = S2.ProductName AND S1.Year = S2.Year )

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 40](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=40) nếu cần chi tiết trực quan.*

---

## Slide 41

- 4.3.5 For each month, total number of orders, total sales amount, and average sales amount by order
- WITH OrderAgg AS (
- SELECT OrderNo, OrderDateKey, SUM(SalesAmount) AS SalesAmount Sales
- FROM Sales GROUP BY OrderNo, OrderDateKey )
- SELECT MonthYear(MonthNumber,Year) AS Month, COUNT(OrderNo) AS NoOrders,
- FORMAT(SUM(SalesAmount), '$###,##0.00') AS SalesAmount,
- FORMAT(AVG(SalesAmount), '$###,##0.00') AS AvgAmount
- FROM OrderAgg O, Time T
- WHERE O.OrderDateKey = T.TimeKey
- GROUP BY Year, MonthNumber
- ORDER BY Year, MonthNumber

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 41](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=41) nếu cần chi tiết trực quan.*

---

## Slide 42

- 4.3.6 For each employee, total sales amount, number of cities, and number of states to which she is assigned
- SELECT FirstName + ' ' + LastName AS FullName,
- FORMAT(SUM(SalesAmount) / COUNT(DISTINCT CityName), '$###,##0.00') AS TotalSales,
- COUNT(DISTINCT CityName) AS NoCities,
- COUNT(DISTINCT StateName) AS NoStates
- FROM Sales F, Employee E, Territories T, City C, State S
- WHERE F.EmployeeKey = E.EmployeeKey AND
- E.EmployeeKey = T.EmployeeKey AND T.CityKey = C.CityKey AND C.StateKey = S.StateKey
- GROUP BY FirstName + ' ' + LastName
- ORDER BY FirstName + ' ' + LastName

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 42](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=42) nếu cần chi tiết trực quan.*

---

## Slide 43

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 43](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=43) nếu cần chi tiết trực quan.*

---

## Slide 44

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 44](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=44) nếu cần chi tiết trực quan.*

---

## Slide 45

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 45](../pdf/DW%204-%20Querying%20Data%20Warehouses.pdf#page=45) nếu cần chi tiết trực quan.*
