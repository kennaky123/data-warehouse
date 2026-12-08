# Chapter 1: Data Warehouse Concepts

- **File PDF trong dự án:** [DW 1- Data WareHouse Concepts.pdf](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf)
- **Nguồn gốc:** `C:\Users\chipt\OneDrive\Máy tính\data-warehouse\DW 1- Data WareHouse Concepts.pdf`
- **Tổng số slide:** 65

---

## Slide 1: Nhân bản – Phụng sự– Khai phóng

Data Warehouse
Faculty of Computer Science
Danang, 01/2023

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 1](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=1) nếu cần chi tiết trực quan.*

---

## Slide 2: Chapter 1: Data Warehouse Concepts

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 2](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=2) nếu cần chi tiết trực quan.*

---

## Slide 3: Chapter Content

Data Warehouses
Data warehouse architectures
Multidimensional Model
OLAP Operations
Data warehouse Design
Business Intelligence Tools

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 3](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=3) nếu cần chi tiết trực quan.*

---

## Slide 4: Challenges of Traditional/Transactional Databases

- only designed and optimized to support daily business operations

focused on transactions known as operational databases or online
transaction processing (OLTP) systems.
- refers to techniques that guarantee data consistency (normalization)
- did not satisfy the requirements for data analysis to support the

decision making processes.
- contain detailed data, do not include historical data
- perform poorly when executing complex queries that involve many

tables or aggregate large volumes of data.
- users need to analyze the behavior of an organization as a whole, data

from several different operational systems must be integrated.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 4](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=4) nếu cần chi tiết trực quan.*

---

## Slide 5: Data Warehouse

- A DW is a particular database targeted toward decision support

that takes data from various operational databases and other
data sources and transforms it into new structures that fit better
for the task of performing business analysis.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 5](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=5) nếu cần chi tiết trực quan.*

---

## Slide 6: Characteristics of DW

- A data warehouse (DW) is a collection of subject-oriented,

integrated,
nonvolatile,
and
time-varying
data
to
support
management
decisions.
(W.H.
Inmon,
Building
the
Data
Warehouse, 1992).
- Subject oriented: data warehouses focus on the analytical

needs of different areas depending on the kind of activities
performed by the organization.
- Integrated: data obtained from several operational and external

systems must be joined together.
- Nonvolatile: durability of data is ensured by disallowing data

modification and removal.
- Time varying: the possibility of retaining different values for the

same information, as well as the time when changes to these
values
occurred.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 6](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=6) nếu cần chi tiết trực quan.*

---

## Slide 7: Data Warehouse Architecture

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 7](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=7) nếu cần chi tiết trực quan.*

---

## Slide 8: Data Warehouse Architecture: Back-end Tier

- Back-end tier is composed of extraction, transformation, and loading (ETL) tools used

to feed data into the data warehouse
- Extraction gathers data from multiple, heterogeneous data sources from operational

databases and other data sources (internal or external) from the organizations.
- Loading feeds the data warehouse with the transformed data includes refreshing

the data warehouse, that is, propagating updates from the data sources to the data
warehouse at a specified frequency (e.g., monthly or several times a day)
- Transformation modifies the data from the format of the data sources to the

warehouse format.
✓Cleaning: removes errors and inconsistencies in the data and converts it into a
standardized format.
✓Integration: reconciles data from different data sources, both at the schema and
at the data level.
✓Aggregation: summarizes the data obtained from data sources according to the
level of detail, or granularity, of the data warehouse.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 8](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=8) nếu cần chi tiết trực quan.*

---

## Slide 9: Data Warehouse Architecture: Back-end Tier

- ELT processes usually require a data staging area.
- It is an intermediate database usually called operational

data store in which the data extracted from the sources
undergoes successive modifications to eventually be
ready to be loaded into the data warehouse.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 9](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=9) nếu cần chi tiết trực quan.*

---

## Slide 10: Data Warehouse Architecture: Data Warehouse Tier

- Data warehouse tier stores information about the data warehouse and its

contents composed of:
- An enterprise data warehouse is centralized and encompasses an entire

organization.
- A data mart is a specialized data warehouse targeted toward a particular

functional or departmental area in an organization as a small local data
warehouse either derived from an enterprise data warehouse or collected
directly from data sources.
- A metadata repository contain metadata (defined as “data about data”)

describing the data warehouse system (e.g. its structure and the data
marts), the data sources (e.g., their schemas, update frequencies, legal
limitations, and access methods…), and the ETL process.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 10](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=10) nếu cần chi tiết trực quan.*

---

## Slide 11: Data Warehouse Architecture: OLAP Tier

- OLAP tier is composed of an OLAP server, which presents business users with

multidimensional data from data warehouses or data marts.
- Most database products provide OLAP extensions and related tools allowing

the construction and querying of cubes, as well as navigation, analysis, and
reporting.
- MDX (MultiDimensional eXpressions) is a query language for OLAP

databases.
- The SQL standard has also been extended for providing analytical capabilities

referred to as SQL/OLAP.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 11](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=11) nếu cần chi tiết trực quan.*

---

## Slide 12: Data Warehouse Architecture: Front-end Tier

- Front-end tier contains client tools that allow users to exploit the contents of the

data warehouse including:
- OLAP tools allow interactive exploration and manipulation of the warehouse

data that facilitate the formulation of complex queries (called ad hoc queries)
involving a large amounts of data.
- Reporting tools enable the production, delivery, and management of reports,

which can be paper-based reports or interactive, web-based reports by using
predefined queries (queries asking for specific information in a specific format
that are performed on a regular basis).
- Statistical tools are used to analyze and visualize the cube data using statistical

methods.
- Data mining tools allow users to analyze data in order to discover or predict

valuable knowledge such as patterns and trends on the basis of current data.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 12](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=12) nếu cần chi tiết trực quan.*

---

## Slide 13: Variations of the Architecture

- Some of the components of DW can be missing in a real environment
- Only an enterprise data warehouse without datamarts, or alternatively, an

enterprise data warehouse does not exist.
- OLAP server does not exist and/or the client tools directly access the data

warehouse indicated by the arrow connecting the data warehouse tier to
the front-end tier.
- Neither a data warehouse nor an OLAP server called a virtual data

warehouse (the data sources to the front-end tier).

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 13](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=13) nếu cần chi tiết trực quan.*

---

## Slide 14: Multidimensional Model

- DWs are based on a multidimensional model, where data are represented

in an n-dimensional space as a data cube or hypercubes defined by data
cells (or facts) and dimensions.
- data cells ( or facts) contain the measures (usually numeric values) to be

analyzed.
- dimensions used to see the measures from several perpectives

correspond to the various business perspectives
dimensions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 14](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=14) nếu cần chi tiết trực quan.*

---

## Slide 15: Example

A three-dimensional
cube for sales data with dimensions Product,
Time, and Customer ,and a measure Quantity

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 15](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=15) nếu cần chi tiết trực quan.*

---

## Slide 16: Dimensions

- A dimension level represents the granularity, or level of detail, at which

measures are represented for each dimension of the cube corresponding to
each axis of the cube.
Example: Sales ﬁgures are aggregated to the levels Category, Quarter, and City,
respectively.
- Instances of a dimension are called members.

Example: Seafood and Beverages are members of the Product dimension at the
Category level.
- Dimensions also have associated attributes describing them.

Example: the Product dimension could contain attributes such as
ProductNumber and UnitPrice,

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 16](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=16) nếu cần chi tiết trực quan.*

---

## Slide 17: Hierarchies

- Hierarchies allow viewing the data at several levels of detail by deﬁning a

sequence of mappings relating lower-level, detailed concepts to higher-level,
more general concepts.
- The lower level is called the child and the higher level is called the parent.
- The hierarchical structure of a dimension is called the dimension schema
- A dimension instance comprises the members at all levels in a dimension

Time

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 17](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=17) nếu cần chi tiết trực quan.*

---

## Slide 18: Example

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 18](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=18) nếu cần chi tiết trực quan.*

---

## Slide 19: Data Cells

- Data cells (Data cube or facts), have often associated numeric values,

called measures which are used to evaluate quantitatively various
aspects of the analysis at hand.
Example: a measure Quantity, indicating the number of units sold (in
thousands) by category, quarter, and customer’s city that might help to
analyze sales activities in various stores
- A data cell typically can contain several measures.

Example: another measure Amount indicates the total sales amount.
- A data cube may be sparse or dense depending on whether it has

measures associated with each combination of dimension values.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 19](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=19) nếu cần chi tiết trực quan.*

---

## Slide 20: Example

This depends on whether all products are bought by all customers during
the period of time considered. For example, not all customers may have
ordered products of all categories during all quarters of the year.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 20](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=20) nếu cần chi tiết trực quan.*

---

## Slide 21: Measures

- Each measure in a cube is associated with an aggregation function that

combines several measure values into a single one.
- Aggregation of measures takes place when one changes the level of

detail at which data in a cube are visualized.
- This is performed by traversing the hierarchies of the dimensions.

Example:
if the Customer hierarchy is used for changing the granularity of the data
cube from City to Country, then the sales ﬁgures for all customers in the
same country will be aggregated using the SUM operation.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 21](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=21) nếu cần chi tiết trực quan.*

---

## Slide 22: Measures

- Summarizability refers to the correct aggregation of cube measures along

dimension hierarchies, in order to obtain consistent aggregation results.
- A set of conditions may hold to ensure summarizability:
- Disjointness of instances: The grouping of instances in a level with

respect to their parent in the next level must result in disjoint
subsets.
- Completeness: All instances must be included in the hierarchy and

each
instance must be related to one parent in the next level.
- Correctness: It refers to the correct use of the aggregation functions.
- In order to deﬁne a measure, it is necessary to determine the aggregation

functions that will be used in the various dimensions.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 22](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=22) nếu cần chi tiết trực quan.*

---

## Slide 23: Measures: Classification

- Additive measures can be meaningfully summarized along all the dimensions, using addition. Example: the measure Quantity in the cube is additive: it can be summarized when the hierarchies in the Product, Time, and Customer dimensions are traversed.
- Semi-additive measures can be meaningfully summarized using addition

along some, but not all, dimensions.
Example: inventory quantities, which cannot be meaningfully aggregated in
the Time dimension, for instance, by adding the inventory quantities for two
diﬀerent quarters
- Nonadditive measures cannot be meaningfully summarized using

addition across any dimension.
Example: item price, cost per unit, and exchange rate.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 23](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=23) nếu cần chi tiết trực quan.*

---

## Slide 24: Measures: Classification

- Distributive measures are defined by an aggregation function that can be computed in a distributed way. The data are partitioned into n sets and that the aggregate function is applied to each set, giving n aggregated values. Example: The set of measure values {3, 3, 4, 5, 8, 4, 7, 3, 8} is divided into the subsets {3, 3, 4}, {5, 8, 4}, and {7, 3, 8}. Summing up the result of the distinct count function applied to each subset gives us a result of 8
- Algebraic measures are defined by an aggregation function that can be expressed as a scalar function of distributive ones. Example: The average, which can be computed by dividing the sum by the count, the latter two functions being distributive.
- Holistic measures are measures that cannot be computed from other

subaggregates.
Example: the median, the mode, and the rank.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 24](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=24) nếu cần chi tiết trực quan.*

---

## Slide 25: OLAP Operations

- OLAP provides an interactive data analysis environment.
- OLAP operations allow multiple perspectives and levels of detail to be

materialized by exploiting the dimensions and their hierarchies.
- OLAP Operations involves tasks to operate over a data cube in order to analyze

data in different ways.
- Roll-up
- Drill-down
- Slice and dice
- Pivot (rotate)
- Add measure
- Sum Aggregation
- Max/Min
- ……

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 25](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=25) nếu cần chi tiết trực quan.*

---

## Slide 26: OLAP Operations: Roll-up

- Roll-up performs aggregation on a data cube by climbing up a concept

hierarchy for a dimension
ROLLUP(CubeName, (Dimension → Level)*, AggFunction(Measure)*)
Example: A roll-up operation is
applied from the City level to the
Country level along the Customer
dimension to compute the sales
quantities by country.
Roll-up

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 26](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=26) nếu cần chi tiết trực quan.*

---

## Slide 27: OLAP Operations: Drill-down

- Drill-up is the reverse operation of roll-up. It is performed by stepping down a

concept hierarchy for a dimension.
DRILLDOWN(CubeName, (Dimension → Level)*)
Example: A drill-up operation is
applied by stepping down from the
Quater level to the Month level
along the Time dimension to find
out whether the high value occurred
during a particular month.
(Month)
Drill-down

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 27](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=27) nếu cần chi tiết trực quan.*

---

## Slide 28: OLAP Operations: Slice

- Slice operation performs to select one particular dimension from a given

cube and provides a new sub-cube.
SLICE(CubeName, Dimension, Level =
Value)
Example: A sclice operation
is applied to visualize the data
only for Paris
Slice
on City= ‘Paris'

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 28](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=28) nếu cần chi tiết trực quan.*

---

## Slide 29: OLAP Operations: Dice

- Dice operation performs to select two and more particular dimension

from a given cube based on a Boolean condition Φ and provides a new
sub-cube.
DICE(CubeName, Φ)
Example: A dice
operation is applied to
visualize the data only
for sales figures for the
first two quarters and
for the cities Lyon and
Paris
Dice
on City= ‘Paris' or ‘’Lyon’
and Quarter='Q1' or 'Q2'

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 29](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=29) nếu cần chi tiết trực quan.*

---

## Slide 30: OLAP Operations: Pivot

- Pivot operation performs to rotate the data axes in view in order to provide

an alternative presentation of cube to better understand the data contained
in it.
PIVOT(CubeName, (Dimension → Axis)*)
Example: A pivot operation
is applied to rotate the cube
with the Time dimension on
the x-axis without changing
granularities.
Pivot

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 30](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=30) nếu cần chi tiết trực quan.*

---

## Slide 31: OLAP Operations: Drill-across

- Drill-across operation combines cells from two data cubes that have the

same schema and instances.
2011
DRILLACROSS(CubeName1, CubeName2, [Condition])
Example: A drill-across
operation is applied to
compare the sales
quantities in 2012 with
those in 2011.
2012
Drill-across

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 31](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=31) nếu cần chi tiết trực quan.*

---

## Slide 32: OLAP Operations: Add Measure

- Add Measure operation adds new measures to the cube computed

from other measures or dimensions.
ADDMEASURE(CubeName, (NewMeasure = Expression, [AggFct])* )
Example: An add measure
operation is applied to
compute the percentage
change for each cell from
the values in the cube
Add
measure

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 32](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=32) nếu cần chi tiết trực quan.*

---

## Slide 33: OLAP Operations: Aggregation

- Aggregation operations perform to aggregate measures of a cube at the

current granularity, that is, without performing a roll-up operation.
AggFunction(CubeName, Measure) [BY Dimension*]
- SUM
- MAX/MIN
- AVG
- COUNT
- TOPPERCENT
- BOTTOM PERCENT
- RANK
- DENSERANK

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 33](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=33) nếu cần chi tiết trực quan.*

---

## Slide 34: OLAP Operations: Aggregation

- Example: An Sum operation is applied to to compute to total sales by quarter

and city.
Sum
on Quarter and City

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 34](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=34) nếu cần chi tiết trực quan.*

---

## Slide 35: OLAP Operations: Aggregation

- Example: An MAX/MIN operation is applied to measures to obtain

the maximum/minimum sales by quarter and city
Max
on Quarter and City

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 35](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=35) nếu cần chi tiết trực quan.*

---

## Slide 36: Data warehouse Design: Approaches

- Top-down approach: The requirements of users at different

organizational levels are merged before the design process begins, and
one schema for the entire data warehouse is built. Then, separate data
marts are tailored according to the characteristics of each business
area or process.
- Bottom-up approach: A separate schema is built for each data mart,

taking into account the requirements of the decision-making users
responsible for the corresponding specific business area or process.
Later, these schemas are merged in a global schema for the entire data
warehouse.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 36](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=36) nếu cần chi tiết trực quan.*

---

## Slide 37: Data warehouse Design: Approach Comparison

- The choice between the top-down and the bottom-up approach depends on

many factors, such as the professional skills of the development team, the size of
the data warehouse, the users’ motivation for having a data warehouse, and the
financial support,...
- Top down approach: may be overwhelming for many organizations in terms of

cost and duration and also for designers because of its size and complexity.
- Bottom-up approach: may deliver a data mart faster and at less cost, allowing

users to quickly interact with OLAP tools and create new reports. It can improve
the motivation for having a data warehouse. However, it lack of the global
framework which can make integration difficult and costly in the long term.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 37](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=37) nếu cần chi tiết trực quan.*

---

## Slide 38: Data warehouse Design: Model based Approach

- Model-based approach follows the traditional phases for designing

operational databases to define the schema of the overall schema of the
organizational data warehouse or the schemas of individual data marts.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 38](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=38) nếu cần chi tiết trực quan.*

---

## Slide 39: Model based Approach: Requirement Specification

- is one of the earliest steps in system development in which it determines,

among other things, which data should be available and how these data
should be organized.
- The queries of interest for the users are also determined.
- lead the designer to discover the essential elements of a multidimensional

schema, like the facts and their associated dimensions, which are required to
facilitate future data manipulation and calculations in the DW development.it
has a major impact on the success of data.
- impact on the success of warehouse projects since it directly affects the

technical aspects, as well as the data warehouse structures and applications.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 39](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=39) nếu cần chi tiết trực quan.*

---

## Slide 40: Model based Approach: Requirement Specification

- Analysis-driven approach
- Source-driven approach
- Analysis/Source-driven approach

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 40](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=40) nếu cần chi tiết trực quan.*

---

## Slide 41: Requirement Specification: Analysis Driven Approach

- is based on whether the analysis goals that requires the identification of

key users that can provide useful input about the organizational goals.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 41](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=41) nếu cần chi tiết trực quan.*

---

## Slide 42: Analysis Driven Approach: Identify Users

- Users at various hierarchical levels in the organization should be considered when

analyzing requirements.
- Executive users at the top organizational level typically require global,

summarized information who help in understanding high-level objectives and
goals and the overall business vision.
- Management users may require more detailed information pertaining to a

specific area of the organization who provide more insight into the business
processes or the tactics used for achieving the business goals
- Professional users are responsible for a specific section or set of services and

may demand specific information related to their area of interest
- The identification of potential users should also consider different

entities in a horizontal division of the organization (e.g., departments). This
will help in providing an overall view of the project and its scope.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 42](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=42) nếu cần chi tiết trực quan.*

---

## Slide 43: Analysis Driven Approach: Determine Analysis Needs

- Analysis needs help developers understand what data should be available to

respond to the users’ expectations on the data warehouse system.
- discover a collection of facts, measures, dimensions, and hierarchies.
- includes several steps:
- Define, Refine, and Prioritize Goals: considering the business goals (both

general and specific), the list of goals are analyzed to detect redundancies and
dependencies, the interaction with the users is required to establish the final list
of goals.
- Operationalize Goals: making the goals concrete. A collection of representative

queries must be defined through interviews with the users (functional and non
functional requirements)
- Define Facts, Measures, and Dimensions: the analyst tries manually to identify

the underlying facts and dimensions from the queries.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 43](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=43) nếu cần chi tiết trực quan.*

---

## Slide 44: Analysis Driven Approach: Document Requirement Specification

- Documentize the obtained information which is the starting point to

transfer into technical and business metadata.
- Documents can include all elements required by the designers and also

a dictionary of the terminology, organizational structure, policies, and
constraints of the business,...
Example: the document could express in business terms what the
candidate measures or dimensions actually represent, who has access
to them, and what operations can be done.
- Documents will not be final since additional interactions could be

necessary during the conceptual design phase in order to refine or
clarify some aspects

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 44](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=44) nếu cần chi tiết trực quan.*

---

## Slide 45: Example

Apply the analysis-driven approach to produce a requirements specification for
the Northwind data warehouse.
Identify Users:
Three groups of users were identified:
1. Executive: the members of the board of directors of the Northwind
company who define the overall company goals.
2. Management: managers at departmental levels, for example, marketing,
regional sales, and human resources.
3. Professional: professional personnel who implement the indications of the
management. Examples are marketing executive officers.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 45](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=45) nếu cần chi tiết trực quan.*

---

## Slide 46: Example (cont.)

Determine Analysis Needs:
The general goal will be addressed: increase the overall company sales by 10%
percent yearly. This goal can be decomposed into subgoals:
1. Increase sales in underperforming regions.
2. For customers buying below their potential, increase their orders (in
number of orders and individual order amount).
3. Increase sales of products selling below the company expectations.
4. Take action on employees performing below their expected quota.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 46](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=46) nếu cần chi tiết trực quan.*

---

## Slide 47: Example (cont.)

Determine Analysis Needs:
some examples of the queries that operationalize the mentioned goals
1. Increase sales in underperforming regions:
(a) Five best- and worst-selling (measured as total sales amount) pairs of
customer and supplier countries.
(b) Countries, states, and cities whose customers have the highest total sales
amount.
(c) Five best- and worst-selling (measured as total sales amount) products
by customer country, state, and city

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 47](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=47) nếu cần chi tiết trực quan.*

---

## Slide 48: Example (cont.)

Determine Analysis Needs:
2. For customers buying below their potential, increase their orders (in
number of orders and individual order amount):
(a) Monthly sales by customer compared to the corresponding sales (for
the same customer) of the previous year.
(b) Total number of orders by customer, time period (e.g., year), and
product.
(c) Average unit price per customer.
3. Increase sales of products selling below the company expectations:
(a) Monthly sales for each product category for the current year.
(b) Average discount percentage per product and month.
(c) Average quantity ordered per product.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 48](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=48) nếu cần chi tiết trực quan.*

---

## Slide 49: Example (cont.)

Determine Analysis Needs:
4. Take action on employees performing below their expected quota:
(a) Best-selling employee per product per year with respect to sales amount.
(b) Average monthly sales by employee and year.
(c) Total sales by an employee and her subordinates during a certain time
period.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 49](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=49) nếu cần chi tiết trực quan.*

---

## Slide 50: Example (cont.)

Multidimensional elements of the
Northwind case study obtained
using analysis-driven approach

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 50](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=50) nếu cần chi tiết trực quan.*

---

## Slide 51: Requirement Specification: Source Driven Approach

- The source-driven approach is based on the data available at the

source systems aiming at identifying all multidimensional schemas that
can be implemented starting from the available operational databases.
- These databases are analyzed exhaustively in order to discover the

elements that can represent facts with associated dimensions,
hierarchies, and measures leading to an initial data warehouse schema.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 51](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=51) nếu cần chi tiết trực quan.*

---

## Slide 52: Source Driven Approach: Identify Source Systems

- The aim of this step is to determine the existing operational systems that can

be data providers for the warehouse and to assess their quality.
- External sources are not considered at this stage but they can be included

later on when the need for additional information has been identified
- It relies on system documentation, preferably represented using the entity-

relationship model or relational tables but it may be difficult to obtain, e.g.,
when the data sources include implicit structures that are not declared
through the data definition language of the database,
- Reverse engineering processes can be applied to rebuild the logical and

conceptual schemas of source systems whose documentation is missing or
outdated.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 52](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=52) nếu cần chi tiết trực quan.*

---

## Slide 53: Source Driven Approach: Apply Derivation Process

- require that the operational databases.
- are represented using either the entity-relationship or the relational model.
- External sources are not considered at this stage; they can be included later

on when the need for additional information has been identified
- It relies on system documentation, preferably represented using the entity-

relationship model or relational tables but it may be difficult to obtain, e.g.,
when the data sources include implicit structures that are not declared
through the data definition language of the database,
- Reverse engineering processes can be applied to rebuild the logical and

conceptual schemas of source systems whose documentation is missing or
outdated.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 53](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=53) nếu cần chi tiết trực quan.*

---

## Slide 54: Source Driven Approach: Document Requirement

- Like in the analysis-driven approach, the requirements specification

phase should be documented
- The documents describe those elements of the source systems that

can be considered as facts, measures, dimensions, and hierarchies
contained in the technical metadata.
- The document involve at this stage a domain expert who can help in

defining business terminology for these elements and in indicating, for
example, whether measures are additive, semiadditive, or nonadditive.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 54](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=54) nếu cần chi tiết trực quan.*

---

## Slide 55: Example

Given entity-relationship
schema of the operational
database in the Northwind
case study

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 55](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=55) nếu cần chi tiết trực quan.*

---

## Slide 56: Example (cont.)

Apply Derivation Process
Multidimensional elements
in the Northwind case
study obtained using the
source-driven approach

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 56](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=56) nếu cần chi tiết trực quan.*

---

## Slide 57: Example (cont.)

Document requirement specification
- all information specified in the previous steps is documented
- includes a detailed description of the source schemas that serve as a basis

for identifying the elements in the multidimensional schema
- also contain elements in the source schema for which it is not clear

whether they can be used as attributes or hierarchies in a dimension
- consider that the address of employees will not be used as a hierarchy.
- If the source schemas use attributes or relation names with unclear

semantics, the corresponding elements of the multidimensional schema
must be renamed, specifying clearly the correspondences between the
old and new names.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 57](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=57) nếu cần chi tiết trực quan.*

---

## Slide 58: Analysis/Source Driven Approach

- It is a combination of the analysis and source-driven approaches, which

can be used in parallel to achieve an optimal design
- It takes into account two types of activities including what are the analysis

needs from the users and what the source systems can provide involved
in creating a multidimensional schema from operational databases.
- Each type of activity results in the identification of elements for the initial

multidimensional schema.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 58](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=58) nếu cần chi tiết trực quan.*

---

## Slide 59: Business Intelligence Tools

- Microsoft’s SQL Server tools
- Pentaho Business Analytics

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 59](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=59) nếu cần chi tiết trực quan.*

---

## Slide 60: Microsoft’s SQL Server tools

- It provides an integrated platform for building analytical applications including

three main components: Analysis Services, Integration Services and Reporting
Services.
- SQL Server provides two tools for developing and managing these components:
- SQL Server Data Tools (SSDT) is a development platform integrated with

Microsoft Visual Studio supporting Analysis Services, Reporting Services, and
Integration Services projects.
- SQL Server Management Studio (SSMS) provides integrated management of

all SQL Server components.
- The underlying model across these tools is called the Business Intelligence

Semantic Model (BISM) which comes in two modes, the multidimensional and
tabular modes.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 60](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=60) nếu cần chi tiết trực quan.*

---

## Slide 61: Microsoft’s SQL Server tools: Analysis Services

- Analysis Services is an OLAP tool that provides analytical and data

mining capabilities. It is used to define, query, update, and manage OLAP
database.
- The MDX (MultiDimensional eXpressions) language is used to retrieve

data.
- Users may work with OLAP data via client tools (Excel or other OLAP

clients) that interact with Analysis Services’ server component.
- Analysis Services provides several data mining algorithms and uses the

DMX (Data Mining eXtensions) language for creating and querying data
mining models and obtaining predictions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 61](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=61) nếu cần chi tiết trực quan.*

---

## Slide 62: Microsoft’s SQL Server tools: Integration Services

- Integration Services supports ETL processes, which are used for loading and refreshing data warehouses on a periodic basis.
- It is used to extract data from a variety of data sources; to combine,

clean,
and summarize this data; and, finally, to populate a data warehouse with
the resulting data.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 62](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=62) nếu cần chi tiết trực quan.*

---

## Slide 63: Microsoft’s SQL Server tools: Reporting Services

- Reporting Services is used to define, generate, store, and manage reports.
- Reports can be built from various types of data sources, including

data warehouses and OLAP cubes.
- Reports can be personalized and delivered in a variety of formats.
- Users can view reports with a variety of clients, such as web browsers or

other reporting clients
- Clients access reports via Reporting Services’ server component

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 63](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=63) nếu cần chi tiết trực quan.*

---

## Slide 64: Pentaho Business Analytics

Pentaho Business Analytics is a suite of business intelligence products
with two versions: an enterprise edition that is commercial and a
community edition that is open source.
The main components include:
Several design tools are provided:
- Pentaho Business Analytics Platform
- Pentaho Analysis Services
- Pentaho Data Mining
- Pentaho Data Integration
- Pentaho Report Designer
- Pentaho Schema Workbench
- Pentaho Aggregation Designer
- Pentaho Metadata Editor

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 64](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=64) nếu cần chi tiết trực quan.*

---

## Slide 65: Enjoy the Course…!

Computer Graphics

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 65](../pdf/DW%201-%20Data%20WareHouse%20Concepts.pdf#page=65) nếu cần chi tiết trực quan.*
