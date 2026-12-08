# Chapter 3: Logical Data Warehouse Design

- **File PDF trong dự án:** [DW 3- Logical Data WareHouse Design.pdf](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf)
- **Nguồn gốc:** `C:\Users\chipt\OneDrive\Máy tính\data-warehouse\DW 3- Logical Data WareHouse Design.pdf`
- **Tổng số slide:** 139

---

## Slide 1: Nhân bản – Phụng sự– Khai phóng

Chapter 3:
Logical Data Warehouse Design
Data Warehouse

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 1](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=1) nếu cần chi tiết trực quan.*

---

## Slide 2: 3.1

Logical Modeling of Data Warehouses

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 2](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=2) nếu cần chi tiết trực quan.*

---

## Slide 3: 3.1 Logical Modeling of Data Warehouses

- Relational OLAP (ROLAP), which stores data in relational databases and supports extensions to SQL and special access methods to efficiently implement the multidimensional data model and the related operations.
- Multidimensional OLAP (MOLAP), which stores data in specialized multidimensional data structures and implements the OLAP operations over those data structures.
- Hybrid OLAP (HOLAP), which combines both approaches.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 3](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=3) nếu cần chi tiết trực quan.*

---

## Slide 4: 3.2

Relational Data Warehouse Design

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 4](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=4) nếu cần chi tiết trực quan.*

---

## Slide 5: 3.2 Relational Data Warehouse Design

- The star schema, where there is one central fact table, and a set of dimension tables, one for each dimension.
- In a star schema, the dimension tables are, in general, not normalized.
- Fact tables are usually normalized: their key is the union of the foreign keys since this union functionally determines all the measures, while there is no functional dependency between the foreign key attributes.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 5](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=5) nếu cần chi tiết trực quan.*

---

## Slide 6: 3.2 Relational Data Warehouse Design

Fig. 5.1 An
example of a
star schema

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 6](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=6) nếu cần chi tiết trực quan.*

---

## Slide 7: 3.2 Relational Data Warehouse Design

- A snowflake schema avoids the redundancy of star schemas by normalizing the dimension tables.

Therefore, a dimension is represented by several tables related by
referential integrity constraints.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 7](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=7) nếu cần chi tiết trực quan.*

---

## Slide 8: 3.2 Relational Data Warehouse Design

Fig. 5.2 An example
of a snowflake
schema

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 8](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=8) nếu cần chi tiết trực quan.*

---

## Slide 9: 3.2 Relational Data Warehouse Design

Fig. 5.1 An example of a star schema
SELECT CategoryName, SUM(Amount)
FROM Product P, Sales S
WHERE P.ProductKey = S.ProductKey
GROUP BY CategoryName
Fig. 5.2 An example of a snowflake schema
SELECT CategoryName, SUM(Amount)
FROM Product P, Category C, Sales S
WHERE P.ProductKey = S.ProductKey AND P.CategoryKey = C.CategoryKey
GROUP BY CategoryName

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 9](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=9) nếu cần chi tiết trực quan.*

---

## Slide 10: 3.2 Relational Data Warehouse Design

- A starflake schema is a combination of the star and the snowflake schemas, where some dimensions are normalized while others are not.
- A constellation schema has multiple fact tables that share dimension tables.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 10](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=10) nếu cần chi tiết trực quan.*

---

## Slide 11: 3.2 Relational Data Warehouse Design

Fig. 5.3 An example of a
constellation schema

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 11](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=11) nếu cần chi tiết trực quan.*

---

## Slide 12: 3.3

Relational Implementation of
the Conceptual Model

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 12](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=12) nếu cần chi tiết trực quan.*

---

## Slide 13: 3.3 Relational Implementation of the Conceptual Model

- Surrogate keys are generated for each dimension level in a data warehouse.
- The main reason for this is to provide independence from the keys of the underlying source systems because such keys can change across time.
- Surrogate keys are usually represented as integers in order to increase efficiency, whereas keys from source systems may be represented in less efficient data types such as strings. Nevertheless, the keys coming from the source systems should also be kept in the dimensions to be able to match data from sources with data in the warehouse.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 13](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=13) nếu cần chi tiết trực quan.*

---

## Slide 14: 3.3 Relational Implementation of the Conceptual Model

Fig. 5.4 Relational
representation of
the Northwind data
warehouse

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 14](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=14) nếu cần chi tiết trực quan.*

---

## Slide 15: 3.4

Time Dimension

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 15](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=15) nếu cần chi tiết trực quan.*

---

## Slide 16: 3.4 Time Dimension

- A data warehouse is, in the end, a historical database
- In OLTP database applications, temporal information is usually derived from attributes of type DATE using the functions provided by the database system

SELECT SUM(SalesAmount)
FROM Time T, Sales S
WHERE T.TimeKey = S.TimeKey AND T.WeekendFlag

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 16](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=16) nếu cần chi tiết trực quan.*

---

## Slide 17: 3.4 Time Dimension

- The granularity of the time dimension varies depending on their use.
- For example, if we are interested in monthly data, we would define the time dimension with a granularity that will correspond to a month.

5 years: 5 × 12 = 60 tuples
- If we are interested in more detailed data, we could define the time dimension with a granularity that corresponds to a second.

5 × 12 × 30 × 24 × 3,600 = 155,520,000 tuples

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 17](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=17) nếu cần chi tiết trực quan.*

---

## Slide 18: 3.4 Time Dimension

- Time dimension may have more than one hierarchy.
- If we use a single hierarchy, we must be careful to satisfy the summarizability conditions.
- For example, a day aggregates correctly over a month and a year level (a day belongs to exactly 1 month and 1 year), whereas a week may correspond to 2 different months, and thus the week level cannot be aggregated over the month level in a time dimension hierarchy.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 18](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=18) nếu cần chi tiết trực quan.*

---

## Slide 19: 3.5

Logical Representation of Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 19](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=19) nếu cần chi tiết trực quan.*

---

## Slide 20: 3.5.1

Balanced Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 20](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=20) nếu cần chi tiết trực quan.*

---

## Slide 21: 3.5.1 Balanced Hierarchies

- In a conceptual multidimensional schema, the levels of dimension hierarchies are represented independently, and these levels are linked by parent-child relationships

Fig. 5.5 Relations for a
balanced hierarchy. (a)
Snowflake structure. (b)
Flat table

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 21](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=21) nếu cần chi tiết trực quan.*

---

## Slide 22: 3.5.1 Balanced Hierarchies

- As we have seen in Sect. 5.2, snowflake schemas better represent hierarchical structures than star schemas, since every level can be easily distinguished and, further, levels can be reused between different hierarchies.
- On the other hand, star schemas facilitate query formulation since fewer joins are needed for expressing queries, owing to denormalization. Additionally, much research has been done to improve system performance for processing star queries. However, star schemas have some drawbacks. For example, they do not model hierarchies adequately since the hierarchy structure is not clear.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 22](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=22) nếu cần chi tiết trực quan.*

---

## Slide 23: 3.5.2

Unbalanced Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 23](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=23) nếu cần chi tiết trực quan.*

---

## Slide 24: 3.5.2 Unbalanced Hierarchies

Fig. 5.6 Transformation
of the unbalanced
hierarchy into a
balanced one using
placeholders

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 24](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=24) nếu cần chi tiết trực quan.*

---

## Slide 25: 3.5.2 Unbalanced Hierarchies

- The above transformation has the following consequences. First, the fact table contains measures belonging to all levels whose members can be a leaf at the instance level.
- In particular, recursive queries are necessary for traversing a parent- child hierarchy. Recursive queries are allowed both in SQL and in MDX.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 25](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=25) nếu cần chi tiết trực quan.*

---

## Slide 26: 3.5.3

Generalized Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 26](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=26) nếu cần chi tiết trực quan.*

---

## Slide 27: 3.5.2 Unbalanced Hierarchies

- Generalized hierarchies account for the case where dimension members are of different kinds, and each kind has a specific aggregation path.
- As was the case for balanced hierarchies, two approaches can be used for representing generalized hierarchies at the logical level: create a table for each level, leading to snowflake schemas, or create a single flat table for all the levels, where null values are used for attributes that do not pertain to specific members.
- Alternatively, a mix of these two approaches can be followed: create one table for the common levels and another table for the specific ones.
- Finally, we could also use separate fact and dimension tables for each path.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 27](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=27) nếu cần chi tiết trực quan.*

---

## Slide 28: 3.5.3 Generalized Hierarchies

Fig. 5.7 Relations for
the generalized
hierarchy

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 28](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=28) nếu cần chi tiết trực quan.*

---

## Slide 29: 3.5.3 Generalized Hierarchies

Fig. 5.8 Improved
relational
representation of the
generalized hierarchy

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 29](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=29) nếu cần chi tiết trực quan.*

---

## Slide 30: 3.5.3 Generalized Hierarchies

ALTER TABLE Customer ADD CONSTRAINT CustomerTypeCK
CHECK ( CustomerType IN ('Person', 'Company') )
ALTER TABLE Customer ADD CONSTRAINT CustomerPersonFK
CHECK ( (CustomerType != 'Person') OR
( ProfessionKey IS NOT NULL AND SectorKey IS NULL ) )
ALTER TABLE Customer ADD CONSTRAINT
CustomerCompanyFK
CHECK ( (CustomerType != 'Company') OR
( ProfessionKey IS NULL AND SectorKey IS NOT NULL ) )

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 30](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=30) nếu cần chi tiết trực quan.*

---

## Slide 31: 3.5.3 Generalized Hierarchies

- The mapping above can also be applied to ragged hierarchies since these hierarchies are a special case of generalized hierarchies.
- Finally, another solution would be to transform the hierarchy at the instance level by including placeholders in the missing intermediate levels.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 31](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=31) nếu cần chi tiết trực quan.*

---

## Slide 32: 3.5.4

Alternative Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 32](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=32) nếu cần chi tiết trực quan.*

---

## Slide 33: 3.5.4 Alternative Hierarchies

- For alternative hierarchies, the traditional mapping to relational tables can be applied.
- Note that even though generalized and alternative hierarchies can be easily distinguished at the conceptual level (see Figs. 4.6a and 4.9), this distinction cannot be made at the logical level (compare Figs. 5.7 and 5.9).

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 33](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=33) nếu cần chi tiết trực quan.*

---

## Slide 34: 3.5.4 Alternative Hierarchies

Fig. 5.9 Relations for the alternative hierarchy

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 34](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=34) nếu cần chi tiết trực quan.*

---

## Slide 35: 3.5.5

Parallel Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 35](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=35) nếu cần chi tiết trực quan.*

---

## Slide 36: 3.5.5 Parallel Hierarchies

- As parallel hierarchies are composed of several hierarchies, their logical mapping consists in combining the mappings for the specific types of hierarchies.
- Note that shared levels in parallel dependent hierarchies are represented in one table (State, in this example). Since these levels play different roles in each hierarchy, we can create views in order to facilitate queries and visualization.
- Finally, note also that both alternative and parallel dependent hierarchies can be easily distinguished at the conceptual level.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 36](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=36) nếu cần chi tiết trực quan.*

---

## Slide 37: 3.5.5 Parallel Hierarchies

Fig. 5.10 Relations
for the parallel
dependent
hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 37](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=37) nếu cần chi tiết trực quan.*

---

## Slide 38: 3.5.6

Nonstrict Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 38](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=38) nếu cần chi tiết trực quan.*

---

## Slide 39: 3.5.6 Nonstrict Hierarchies

Fig. 5.11 Relations
for the nonstrict
hierarchy

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 39](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=39) nếu cần chi tiết trực quan.*

---

## Slide 40: 3.5.6 Nonstrict Hierarchies

- Data structure and size: Bridge tables require less space than creating additional dimensions
- Performance and applications: For bridge tables, join operations, calculations, and programming effort are needed to aggregate measures correctly, while in the case of additional dimensions, measures in the fact table are ready for aggregation along the hierarchy
- Finally, still another option consists in transforming the many- to-manyrelationship into a one-to-many relationship by defining a “primary” relationship

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 40](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=40) nếu cần chi tiết trực quan.*

---

## Slide 41: 3.6

Advanced Modeling Aspects

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 41](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=41) nếu cần chi tiết trực quan.*

---

## Slide 42: 3.6.1

Facts with Multiple Granularities

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 42](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=42) nếu cần chi tiết trực quan.*

---

## Slide 43: 3.6.1 Facts with Multiple Granularities

- Two approaches can be used for the logical representation of facts with multiple granularities.
- The first one consists in using multiple foreign keys, one for each alternative granularit.
- The second approach consists in removing granularity variation at the instance level with the help of Placeholders.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 43](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=43) nếu cần chi tiết trực quan.*

---

## Slide 44: 3.6.1 Facts with Multiple Granularities

Fig. 5.12 Relations for the fact with multiple granularities

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 44](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=44) nếu cần chi tiết trực quan.*

---

## Slide 45: 3.6.1 Facts with Multiple Granularities

- Obviously, in both solutions, the issue is to guarantee the correct summarization of measures.
- In the first solution, when aggregating at the state level, we need to perform a union of two subqueries, one for each alternative path.
- In the second solution, when aggregating at the city level, we obtain the placeholders in the result.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 45](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=45) nếu cần chi tiết trực quan.*

---

## Slide 46: 3.6.1 Facts with Multiple Granularities

Fig. 5.13 Using placeholders for the fact with multiple granularities

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 46](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=46) nếu cần chi tiết trực quan.*

---

## Slide 47: 3.6.2

Many
-
to
-
Many Dimensions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 47](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=47) nếu cần chi tiết trực quan.*

---

## Slide 48: 3.6.2 Many

-
to
-
Many Dimensions
- The mapping to the relational model given in Sect. 5.3, applied to many-tomany dimensions, creates relations representing the fact, the dimension levels, and an additional bridge table representing the many-to-many relationship between the fact table and the dimension.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 48](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=48) nếu cần chi tiết trực quan.*

---

## Slide 49: 3.6.2 Many

-
to
-
Many Dimensions
Fig. 5.14
Relations for
the many-to-
many
dimension

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 49](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=49) nếu cần chi tiết trực quan.*

---

## Slide 50: 3.7

Slowly Changing Dimensions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 50](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=50) nếu cần chi tiết trực quan.*

---

## Slide 51: 3.7 Slowly Changing Dimensions

- So far, we have assumed that new data that arrives to the warehouse only corresponds to facts, which means dimensions are stable, and their data do not change. However, in many real-world situations, dimensions can change both at the structure and the instance level.
- First, when a correction must be made to the dimension tables due to an error, the new data should replace the old one.
- Second, when the contextual conditions of an analysis scenario change, the contents of dimension tables must change accordingly. We cover these two latter cases in this section.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 51](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=51) nếu cần chi tiết trực quan.*

---

## Slide 52: 3.7 Slowly Changing Dimensions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 52](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=52) nếu cần chi tiết trực quan.*

---

## Slide 53: 3.7 Slowly Changing Dimensions

SELECT E.EmployeeKey, P.CategoryName, SUM(SalesAmount)
FROM Sales S, Product P
WHERE S.ProductKey = P.ProductKey
GROUP BY E.EmployeeKey, P.CategoryName

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 53](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=53) nếu cần chi tiết trực quan.*

---

## Slide 54: 3.7 Slowly Changing Dimensions

- Type 1, consists in overwriting the old value of the attribute with the new one.
- Type 2, the tuples in the dimension table are versioned, and a new tuple is inserted each time a change takes place.
- Type 3, consists in introducing an additional column for each attribute subject to change, which will hold the new value of the attribute.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 54](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=54) nếu cần chi tiết trực quan.*

---

## Slide 55: 3.7 Slowly Changing Dimensions

- Type 4, a new dimension, called a minidimension, is created to store the most frequently changing attributes.
- Type 5 approach is an extension of type 4, where the primary dimension table is extended with a foreign key to the minidimension table.
- Type 6 approach extends a type 2 dimension with an additional column containing the current value of an attribute.
- Type 7, in the case that there are many attributes in the dimension table for which we need to support both current and historical perspectives.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 55](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=55) nếu cần chi tiết trực quan.*

---

## Slide 56: 3.8

SQL/OLAP Operations

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 56](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=56) nếu cần chi tiết trực quan.*

---

## Slide 57: 3.8.1

Data Cube

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 57](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=57) nếu cần chi tiết trực quan.*

---

## Slide 58: 3.8.1 Data Cube

- A relational database is not the best data structure to hold data that is, in nature, multidimensional.
- This explains why MOLAP systems, which store data in special arrays, deliver good performance.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 58](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=58) nếu cần chi tiết trực quan.*

---

## Slide 59: 3.8.1 Data Cube

Fig. 5.15 (a)
A data cube
with two
dimensions,
Product and
Customer.
(b) A fact
table
representing
the same
data

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 59](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=59) nếu cần chi tiết trực quan.*

---

## Slide 60: 3.8.1 Data Cube

SELECT ProductKey, CustomerKey, SalesAmount
FROM Sales
UNION
SELECT ProductKey, NULL, SUM(SalesAmount)
FROM Sales
GROUP BY ProductKey
UNION
SELECT NULL, CustomerKey, SUM(SalesAmount)
FROM Sales
GROUP BY CustomerKey
UNION
SELECT NULL, NULL, SUM(SalesAmount)
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 60](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=60) nếu cần chi tiết trực quan.*

---

## Slide 61: 3.8.1 Data Cube

Fig. 5.16 Data cube
corresponding to the
fact table

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 61](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=61) nếu cần chi tiết trực quan.*

---

## Slide 62: 3.8.2

ROLLUP, CUBE, and GROUPING SETS

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 62](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=62) nếu cần chi tiết trực quan.*

---

## Slide 63: 3.8.2 ROLLUP, CUBE, and GROUPING SETS

- Computing a cube with n dimensions in the way described above would require 2n GROUP BY statements, which is not very efficient.
- For this reason, SQL/OLAP extends the GROUP BY clause with the ROLLUP and CUBE operators. The former computes group subtotals in the order given by a list of attributes. The latter computes all totals of such a list.
- Over the grouped tuples, the HAVING clause can be applied, as in the case of a typical GROUP BY.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 63](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=63) nếu cần chi tiết trực quan.*

---

## Slide 64: 3.8.2 ROLLUP, CUBE, and GROUPING SETS

SELECT ProductKey, CustomerKey, SUM(SalesAmount)
FROM Sales
GROUP BY ROLLUP(ProductKey, CustomerKey)
SELECT ProductKey, CustomerKey, SUM(SalesAmount)
FROM Sales
GROUP BY CUBE(ProductKey, CustomerKey)

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 64](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=64) nếu cần chi tiết trực quan.*

---

## Slide 65: 3.8.1 Data Cube

Fig. 5.17 Operators.
GROUP BY ROLLUP
(a) and GROUP BY
CUBE (b)

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 65](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=65) nếu cần chi tiết trực quan.*

---

## Slide 66: 3.8.2 ROLLUP, CUBE, and GROUPING SETS

- The ROLLUP and CUBE operators are simply shorthands for a more powerful operator, called GROUPING SETS, which is used to precisely specify the aggregations to be computed.

SELECT ProductKey, CustomerKey, SUM(SalesAmount)
FROM Sales
GROUP BY GROUPING SETS((ProductKey, CustomerKey), (ProductKey), ())
SELECT ProductKey, CustomerKey, SUM(SalesAmount)
FROM Sales
GROUP BY GROUPING SETS((ProductKey, CustomerKey),
(ProductKey), (CustomerKey), ())

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 66](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=66) nếu cần chi tiết trực quan.*

---

## Slide 67: 3.8.3

Window Functions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 67](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=67) nếu cần chi tiết trực quan.*

---

## Slide 68: 3.8.3 Window Functions

- A very common OLAP need is to compare detailed data with aggregate values. SQL/OLAP provides the means to perform this through a feature called window partitioning.

SELECT ProductKey, CustomerKey, SalesAmount,
MAX(SalesAmount) OVER
(PARTITION BY ProductKey) AS MaxAmount
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 68](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=68) nếu cần chi tiết trực quan.*

---

## Slide 69: 3.8.3 Window Functions

Fig. 5.18 Sales of
products to
customers compared
with the maximum
amount sold for that
product

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 69](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=69) nếu cần chi tiết trực quan.*

---

## Slide 70: 3.8.3 Window Functions

- A second SQL/OLAP feature, called window ordering, is used to order the rows within a partition. This feature is useful, in particular, to compute rankings. Two common aggregate functions applied in this respect are ROW NUMBER and RANK.

SELECT ProductKey, CustomerKey, SalesAmount, ROW
NUMBER() OVER
(PARTITION BY CustomerKey ORDER BY SalesAmount DESC) AS
RowNo
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 70](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=70) nếu cần chi tiết trực quan.*

---

## Slide 71: 3.8.3 Window Functions

Fig. 5.19 (a) Ranking of products in the sales of customers. (b) Ranking of
customers in the sales of products

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 71](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=71) nếu cần chi tiết trực quan.*

---

## Slide 72: 3.8.3 Window Functions

- A third kind of feature of SQL/OLAP is window framing, which defines the size of the partition. This is used to compute statistical functions over time series, like moving averages.

SELECT ProductKey, CustomerKey, SalesAmount, RANK() OVER
(PARTITION BY ProductKey ORDER BY SalesAmount DESC) AS Rank
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 72](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=72) nếu cần chi tiết trực quan.*

---

## Slide 73: 3.8.3 Window Functions

SELECT ProductKey, Year, Month, SalesAmount, AVG(SalesAmount)
OVER
(PARTITION BY ProductKey ORDER BY Year, Month
ROWS 2 PRECEDING) AS MovAvg
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 73](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=73) nếu cần chi tiết trực quan.*

---

## Slide 74: 3.8.3 Window Functions

Fig. 5.20 (a)
Three-month
moving average
of the sales per
product. (b)
Year-to-date
sum of the sales
per product

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 74](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=74) nếu cần chi tiết trực quan.*

---

## Slide 75: 3.8.3 Window Functions

SELECT ProductKey, Year, Month, SalesAmount, AVG(SalesAmount)
OVER
(PARTITION BY ProductKey, Year ORDER BY Month
ROWS UNBOUNDED PRECEDING) AS YTD
FROM Sales

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 75](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=75) nếu cần chi tiết trực quan.*

---

## Slide 76: 3.8.3 Window Functions

SELECT ProductKey, Year, Month, SalesAmount, AVG(SalesAmount) AS
YTD
FROM Sales S1, Sales S2
WHERE S1.ProductKey = S2.ProductKey AND
S1.Year = S2.Year AND S1.Month >= S2.Month

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 76](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=76) nếu cần chi tiết trực quan.*

---

## Slide 77: 3.9

Definition of the Northwind Cube in
Analysis Services

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 77](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=77) nếu cần chi tiết trực quan.*

---

## Slide 78: 3.9.1

Data Sources

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 78](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=78) nếu cần chi tiết trực quan.*

---

## Slide 79: 3.9.1 Data Sources

- A data warehouse retrieves its data from one or several data stores.
- A data source contains connection information to a data store, which includes the location of the server, a login and password, a method to retrieve the data, and security permissions.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 79](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=79) nếu cần chi tiết trực quan.*

---

## Slide 80: 3.9.2

Data Source Views

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 80](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=80) nếu cần chi tiết trực quan.*

---

## Slide 81: 3.9.2 Data Source Views

- A data source view (DSV) defines the relational schema that is used for populating an Analysis Services database. This schema is derived from the schemas of the various data sources. Indeed, some transformations are often needed in order to load data from sources into the warehouse.
- Analysis Services allows the user to specify friendly names for tables and columns. In order to facilitate visibility and navigation for large data warehouses, it also offers the possibility to define customizable views within a DSV, called diagrams, that show only certain tables.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 81](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=81) nếu cần chi tiết trực quan.*

---

## Slide 82: 3.9.2 Data Source Views

Fig. 5.21 The data
source view for the
Northwind cube

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 82](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=82) nếu cần chi tiết trực quan.*

---

## Slide 83: 3.9.2 Data Source Views

- In the Employee dimension table:

FirstName + ' ' + LastName
- In the Time dimension table:

MonthName + ' ' + CONVERT(CHAR(4),Year)
'Q' + CONVERT(CHAR(1), Quarter) + ' ' + CONVERT(CHAR(4), Year)
'S' + CONVERT(CHAR(1), Semester) + ' ' + CONVERT(CHAR(4), Year)
- In the Sales fact table:

CONVERT(CHAR(5),OrderNo) + ' - ' + CONVERT(CHAR(1),OrderLineNo)

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 83](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=83) nếu cần chi tiết trực quan.*

---

## Slide 84: 3.9.3

Dimensions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 84](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=84) nếu cần chi tiết trực quan.*

---

## Slide 85: 3.9.3 Dimensions

- A regular dimension has a direct one-to-many link between a fact table and a dimension table.
- A reference dimension is indirectly related to the fact table through another dimension.
- In a role-playing dimension, a single fact table is related to a dimension table more than once.
- A fact dimension, also referred to as degenerate dimension, is similar to a regular dimension, but the dimension data are stored in the fact table.
- In a many-to-many dimension, a fact is related to multiple dimension members and a member is related to multiple facts.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 85](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=85) nếu cần chi tiết trực quan.*

---

## Slide 86: 3.9.3 Dimensions

Fig. 5.22 Definition of the Product dimension

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 86](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=86) nếu cần chi tiết trực quan.*

---

## Slide 87: 3.9.3 Dimensions

Fig. 5.23 Browsing the hierarchy of
the Product dimension

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 87](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=87) nếu cần chi tiết trực quan.*

---

## Slide 88: 3.9.3 Dimensions

Fig. 5.24
Definition of the
Time dimension

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 88](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=88) nếu cần chi tiết trực quan.*

---

## Slide 89: 3.9.3 Dimensions

- Attributes in hierarchies must have a one-to-many relationship to their parents in order to ensure correct roll-up operations.
- For example, a quarter must roll up to its semester. In Analysis Services, this is stated by defining a key for each attribute composing a hierarchy.
- By default, this key is set to the attribute itself, which implies that, for example, years are unique.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 89](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=89) nếu cần chi tiết trực quan.*

---

## Slide 90: 3.9.3 Dimensions

Fig. 5.25 Definition of the key for attribute MonthNumber in the
Calendar hierarchy

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 90](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=90) nếu cần chi tiết trực quan.*

---

## Slide 91: 3.9.3 Dimensions

Fig. 5.26 Definition of the relationships in the Calendar hierarchy

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 91](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=91) nếu cần chi tiết trực quan.*

---

## Slide 92: 3.9.3 Dimensions

- When creating a user-defined hierarchy, it is necessary to establish the relationships between the attributes composing such hierarchy. These relationships correspond to functional dependencies.
- The relationships for the Time dimension are given in Fig. 5.26.
- In Analysis Services, there are two types of relationships, flexible and rigid. Flexible relationships can evolve across time (e.g., a product can be assigned to a new category), while rigid ones cannot (e.g., a month is always related to its year). The relationships shown in Fig. 5.26 are rigid, as indicated by the solid arrowhead.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 92](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=92) nếu cần chi tiết trực quan.*

---

## Slide 93: 3.9.3 Dimensions

Fig. 5.27 Browsing the hierarchy in
the Time dimension

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 93](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=93) nếu cần chi tiết trực quan.*

---

## Slide 94: 3.9.3 Dimensions

- The definition of the fact dimension Order follows similar steps than for the other dimensions, except that the source table for the dimension is the fact table. The key of the dimension will be composed of the combination of the order number and the line number.
- Finally, in many-to-many dimensions, like in the case of City and Employee, we also need to indicate that the bridge table Territories is actually defined as a fact table, so Analysis Services can take care of the doublecounting problem. This is also done when defining the cube.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 94](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=94) nếu cần chi tiết trực quan.*

---

## Slide 95: 3.9.4

Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 95](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=95) nếu cần chi tiết trực quan.*

---

## Slide 96: 3.9.4 Hierarchies

Fig. 5.28 Browsing the Supervision
hierarchy in the Employee dimension

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 96](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=96) nếu cần chi tiết trực quan.*

---

## Slide 97: 3.9.4 Hierarchies

- Balanced hierarchies are supported by Analysis Services. Examples of these hierarchies in the Northwind cube are the Time and the Product dimensions studied above.
- Analysis Services does not support unbalanced hierarchies. We have seen in Sect. 5.5.2 several solutions to cope with them. On the other hand, Analysis Services supports parent-child hierarchies, which are a special case of unbalanced hierarchies. We have seen that such hierarchies define a hierarchical relationship between the members of a dimension.
- In parent-child hierarchies, the hierarchical structure between members is taken into account when measures are aggregated.
- Analysis Services does not support generalized hierarchies.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 97](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=97) nếu cần chi tiết trực quan.*

---

## Slide 98: 3.9.4 Hierarchies

- Never: Level members are never hidden.
- OnlyChildWithNoName: A level member is hidden when it is the only child of its parent and its name is null or an empty string.
- OnlyChildWithParentName: A level member is hidden when it is the only child of its parent and its name is the same as the name of its parent.
- NoName: A level member is hidden when its name is empty.
- ParentName: A level member is hidden when its name is identical to that of its parent.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 98](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=98) nếu cần chi tiết trực quan.*

---

## Slide 99: 3.9.5

Cubes

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 99](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=99) nếu cần chi tiết trực quan.*

---

## Slide 100: 3.9.5 Cubes

- In Analysis Services, a cube is built from one or several DSVs. A cube consists of one or more dimensions from dimension tables and one or more measure groups from fact tables. A measure group is composed by a set of measures.
- The facts in a fact table are mapped as measures in a cube. Analysis Services allows multiple fact tables in a single cube.
- In this case, the cube typically contains multiple measure groups, one from each fact table.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 100](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=100) nếu cần chi tiết trực quan.*

---

## Slide 101: 3.9.5 Cubes

Fig. 5.29 Definition of the Northwind
cube in Analysis Services.
(a) Measure groups.
(b) Dimensions.
(c) Schema of the cube.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 101](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=101) nếu cần chi tiết trực quan.*

---

## Slide 102: 3.9.5 Cubes

Fig. 5.30 Definition of the
dimensions of the
Northwind cube

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 102](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=102) nếu cần chi tiết trực quan.*

---

## Slide 103: 3.9.5 Cubes

Fig. 5.31 Definition of the Net Amount derived measure

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 103](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=103) nếu cần chi tiết trực quan.*

---

## Slide 104: 3.9.5 Cubes

Fig. 5.32 Browsing the
Northwind cube in
Excel

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 104](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=104) nếu cần chi tiết trực quan.*

---

## Slide 105: 3.10

Definition of the Northwind Cube in
Mondrian

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 105](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=105) nếu cần chi tiết trực quan.*

---

## Slide 106: 3.10 Definition of the Northwind Cube in Mondrian

- Mondrian is an open-source relational online analytical processing (ROLAP) server. It is also known as Pentaho Analysis Services and is a component of the Pentaho Business Analytics suite.
- In Mondrian, a cube schema written in an XML syntax defines a mapping between the physical structure of the relational data warehouse and the multidimensional cube.
- A cube schema contains the declaration of cubes, dimensions, hierarchies, levels, measures, and calculated members.
- A cube schema does not define the data source; this is done using a JDBC connection string.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 106](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=106) nếu cần chi tiết trực quan.*

---

## Slide 107: 3.10 Definition of the Northwind Cube in Mondrian

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 107](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=107) nếu cần chi tiết trực quan.*

---

## Slide 108: 3.10 Definition of the Northwind Cube in Mondrian

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 108](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=108) nếu cần chi tiết trực quan.*

---

## Slide 109: 3.10.1

Schemas and Physical Schemas

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 109](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=109) nếu cần chi tiết trực quan.*

---

## Slide 110: 3.10.1 Schemas and Physical Schemas

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 110](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=110) nếu cần chi tiết trực quan.*

---

## Slide 111: 3.10.1 Schemas and Physical Schemas

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 111](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=111) nếu cần chi tiết trực quan.*

---

## Slide 112: 3.10.2

Cubes, Dimensions, Attributes, and
Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 112](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=112) nếu cần chi tiết trực quan.*

---

## Slide 113: 3.10.2 Cubes, Dimensions, Attributes, and Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 113](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=113) nếu cần chi tiết trực quan.*

---

## Slide 114: 3.10.2 Cubes, Dimensions, Attributes, and Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 114](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=114) nếu cần chi tiết trực quan.*

---

## Slide 115: 3.10.2 Cubes, Dimensions, Attributes, and Hierarchies

- Mondrian implicitly creates attribute hierarchies, even if a hierarchy is not defined explicitly for the attribute
- When a schema has more than one cube, these cubes may have several dimensions in common. If these dimensions have the same definitions, they are declared once and can be used in as many cubes as needed. In Mondrian, these are called shared dimensions.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 115](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=115) nếu cần chi tiết trực quan.*

---

## Slide 116: 3.10.2 Cubes, Dimensions, Attributes, and Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 116](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=116) nếu cần chi tiết trực quan.*

---

## Slide 117: 3.10.2 Cubes, Dimensions, Attributes, and Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 117](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=117) nếu cần chi tiết trực quan.*

---

## Slide 118: 3.10.3

Measures

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 118](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=118) nếu cần chi tiết trực quan.*

---

## Slide 119: 3.10.3 Measures

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 119](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=119) nếu cần chi tiết trực quan.*

---

## Slide 120: 3.10.3 Measures

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 120](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=120) nếu cần chi tiết trực quan.*

---

## Slide 121: 3.10.3 Measures

- A measure is defined within a measure group using a Measure element
- Mondrian supports calculated measures, which are calculated from other measures using an MDX formula.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 121](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=121) nếu cần chi tiết trực quan.*

---

## Slide 122: 3.9.5 Cubes

Fig. 5.33 Browsing the
Northwind cube in Saiku

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 122](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=122) nếu cần chi tiết trực quan.*

---

## Slide 123: Summary

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 123](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=123) nếu cần chi tiết trực quan.*

---

## Slide 124: Summary

- We have studied the problem of logical design of data warehouses, specifically relational data warehouse design.
- Several alternatives were discussed: the star, snowflake, starflake, and constellation schemas. Like in the case of operational databases, we provided rules for translating conceptual multidimensional schemas to logical schemas.
- Particular importance was given to the representation of the various kinds of hierarchies that can occur in practice.
- The problem of slowly changing dimensions was also addressed in detail.
- …

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 124](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=124) nếu cần chi tiết trực quan.*

---

## Slide 125: Review Questions

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 125](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=125) nếu cần chi tiết trực quan.*

---

## Slide 126: Review Questions

- 5.1 Describe the differences between the following concepts:

(a) Relational OLAP (ROLAP), multidimensional OLAP (MOLAP), and
hybrid OLAP (HOLAP).
(b)
Star
schema,
snowflake
schema,
starflake
schema,
and
constellation schema.
- 5.2 Discuss the mapping rules for translating a MultiDim schema into a relational schema. Are these rules similar to those used for translating an ER schema into a relational schema?
- 5.3 Explain how a balanced hierarchy can be mapped into either normalized or denormalized tables. Discuss the advantages and disadvantages of these alternative mappings.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 126](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=126) nếu cần chi tiết trực quan.*

---

## Slide 127: Review Questions

- 5.4 How do you transform at the logical level an unbalanced hierarchy into a balanced one?
- 5.5 Describe different approaches for representing generalized hierarchies at the logical level.
- 5.6 Is it possible to distinguish between generalized, alternative, and parallel dependent hierarchies at the logical level?
- 5.7 Explain how a nonstrict hierarchy can be represented in the relational model.
- 5.8 Analyze and discuss the pros and cons of the alternatives for representing slowly changing dimensions.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 127](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=127) nếu cần chi tiết trực quan.*

---

## Slide 128: Review Questions

- 5.9 Define the kinds of SQL/OLAP window functions: partitioning, window ordering, and window framing. Write, in English, queries of each class over the Northwind data warehouse.
- 5.10 Identify the kind of hierarchies that can be directly represented in Analysis Services.
- 5.11 Identify the kind of hierarchies that can be directly represented in Mondrian.
- 5.12 Discuss how snowflake schemas are represented in Analysis Services and in Mondrian.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 128](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=128) nếu cần chi tiết trực quan.*

---

## Slide 129: Exercises

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 129](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=129) nếu cần chi tiết trực quan.*

---

## Slide 130: Exercises

- 5.1 Consider the data warehouse of a telephone provider given in Ex. 3.1. Draw a star schema diagram for the data warehouse.
- 5.2 For the star schema obtained in the previous exercise, write in SQL the queries given in Ex. 3.1.
- 5.3 Consider the data warehouse of the train application given in Ex. 3.2. Draw a snowflake schema diagram for the data warehouse with hierarchies for the train and station dimensions.
- 5.4 For the snowflake schema obtained in the previous exercise, write in SQL the queries given in Ex. 3.2.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 130](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=130) nếu cần chi tiết trực quan.*

---

## Slide 131: Exercises

- 5.5 Consider the university data warehouse described in Ex. 3.3. Draw a constellation schema for the data warehouse taking into account the different granularities of the time dimension.
- 5.6 For the constellation schema obtained in the previous exercise, write in SQL the queries given in Ex. 3.3.
- 5.7 Translate the MultiDim schema obtained for the French horse race application in Ex. 4.5 into the relational model.
- 5.8 Translate the MultiDim schema obtained for the Formula One application in Ex. 4.7 into the relational model.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 131](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=131) nếu cần chi tiết trực quan.*

---

## Slide 132: Exercises

- 5.9 The Research and Innovative Technology Administration (RITA) coordinates the US Department of Transportation’s (DOT) research programs. It collects several statistics about many kinds of transportation means, including the information about flight segments between airports summarized by month. There is a set of tables T T100I Segment All Carrier XXXX, one by year, ranging from 1990 up until now. These tables include information about the scheduled and actually departured flights, the number of seats sold, the freight transported, and the distance traveled, among other ones. The schema and description of these tables is given in Table 5.1. A set of lookup tables given in Table 5.2 include information about airports, carriers, and time. The schemas of these lookup tables are composed of just two columns called Code and Description. The mentioned web site describes all tables in detail.

From the information above, construct an appropriate data warehouse schema.
Analyze the input data and motivate the choice of your schema.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 132](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=132) nếu cần chi tiết trực quan.*

---

## Slide 133: Exercises

- 5.10 Implement in Analysis Services the MultiDim schema obtained for the French horse race application in Ex. 4.5 and the relational data warehouse obtained in Ex. 5.7.
- 5.11 Implement in Mondrian the MultiDim schema obtained for the Formula One application in Ex. 4.7 and the relational data warehouse obtained in Ex. 5.8.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 133](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=133) nếu cần chi tiết trực quan.*

---

## Slide 134: Exercises

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 134](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=134) nếu cần chi tiết trực quan.*

---

## Slide 135: Exercises

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 135](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=135) nếu cần chi tiết trực quan.*

---

## Slide 136: Exercises

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 136](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=136) nếu cần chi tiết trực quan.*

---

## Slide 137: Exercises

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 137](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=137) nếu cần chi tiết trực quan.*

---

## Slide 138: Exercises

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 138](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=138) nếu cần chi tiết trực quan.*

---

## Slide 139: Enjoy the Course…!

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 139](../pdf/DW%203-%20Logical%20Data%20WareHouse%20Design.pdf#page=139) nếu cần chi tiết trực quan.*
