# Chapter 2: Conceptual Data Warehouse Design

- **File PDF trong dự án:** [DW 2- Conceptual Data WareHouse Design.pdf](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf)
- **Nguồn gốc:** `C:\Users\chipt\OneDrive\Máy tính\data-warehouse\DW 2- Conceptual Data WareHouse Design.pdf`
- **Tổng số slide:** 19

---

## Slide 1: Nhân bản – Phụng sự – Khai phóng

Chapter 2: Conceptual Data Warehouse
Design
Data Warehouse

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 1](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=1) nếu cần chi tiết trực quan.*

---

## Slide 2: Conceptual Modeling of Data Warehouses

- Conceptual modeling DW performs a transformation of the semi-formal business

requirements specification into a formalized conceptual multidimensional
schema with the highest-level relationships between the different entities.
- Characteristics of the conceptual data model in the DW:
- It contains the essential entities and the relationships among them.
- No attribute is specified.
- No primary key is specified.
- The formalization results in a graphical multidimensional diagram, which

comprises fact schemata with their related measures and dimension hierarchies.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 2](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=2) nếu cần chi tiết trực quan.*

---

## Slide 3: Example

Conceptual schema of the
Northwind data warehouse

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 3](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=3) nếu cần chi tiết trực quan.*

---

## Slide 4: Conceptual Modeling of Data Warehouses: Terminologies

- A schema is composed of a set of dimensions and a set of facts (measures).
- A fact consists of quantifying values stored in measures and a qualifying context which is determined through dimension levels.
- A dimension is composed of either one level or one or more hierarchies.
- A hierarchy is in turn composed of a set of levels.
- A level is analogous to an entity type in the ER model.
- Instances of a level are called members.
- A level has a set of attributes that describe the characteristics of their members (additional information related to a dimension level).

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 4](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=4) nếu cần chi tiết trực quan.*

---

## Slide 5: Example

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 5](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=5) nếu cần chi tiết trực quan.*

---

## Slide 6: Hierarchies

- are key elements in analytical applications, since they provide the means to

represent the data under analysis at diﬀerent abstraction levels.
- There exist many kinds of hierarchies.
- Balanced Hierarchies
- Unbalanced Hierarchies
- Generalized Hierarchies
- Alternative Hierarchies
- Parallel Hierarchies
- Nonstrict Hierarchies

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 6](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=6) nếu cần chi tiết trực quan.*

---

## Slide 7: Balanced Hierarchies

A balanced hierarchy has only one path at the schema level, where all
levels are mandatory.
Example: balanced hierarchy in which there is the same number of levels
from each individual product to the root of the hierarchy.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 7](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=7) nếu cần chi tiết trực quan.*

---

## Slide 8: Unbalanced Hierarchies

- An unbalanced hierarchy has only one path at the schema level, where

at least one level is not mandatory.
- At the instance level, there can be parent members without associated

child members.
- Unbalanced hierarchies include a special case that is recursive hierarchies, also called parent-child hierarchies where the same level is linked by the two roles of a parent-child relationship.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 8](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=8) nếu cần chi tiết trực quan.*

---

## Slide 9: Example

a. A hierarchy schema
in which a bank is composed
of several branches,
where a branch may have
agencies; further, an agency
may have ATMs.
b. A branch with no agency
and several agencies with
no ATM.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 9](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=9) nếu cần chi tiết trực quan.*

---

## Slide 10: Example

An unbalanced hierarchy where employees with no subordinate will
not have descendants in the instance tree.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 10](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=10) nếu cần chi tiết trực quan.*

---

## Slide 11: Generalized Hierarchies

Hierarchies are called generalized hierarchies when the members of a level
are of different types.
Example:
Customers can be either companies or persons. measures pertaining
to customers must be aggregated differently according to the customer type,
e.g. for companies the aggregation path is Customer → Sector → Branch,
while for persons it is Customer → Profession → Branch

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 11](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=11) nếu cần chi tiết trực quan.*

---

## Slide 12: Alternative Hierarchies

- Alternative hierarchies represent the situation where at the schema level,

there are several nonexclusive hierarchies that share at least the leaf level.
- A child member is associated with more than one parent member and

these parent members belong to different levels.
- Alternative hierarchies are needed when we want to analyze measures from

a unique perspective (e.g., time) using alternative aggregations.
- In a generalized hierarchy, a child member is related to only one of the

paths, whereas in an alternative hierarchy, a child member is related to all
paths, and the user must choose one of them for analysis

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 12](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=12) nếu cần chi tiết trực quan.*

---

## Slide 13: Example

a. The Time dimension includes
two hierarchies corresponding to
different groupings of months into
calendar years and fiscal years.
b. an instance of the dimension
where it is supposed that fiscal
years begin in February.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 13](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=13) nếu cần chi tiết trực quan.*

---

## Slide 14: Parallel Hierarchies

- Parallel hierarchies arise when a dimension has several hierarchies

associated with it, accounting for different analysis criteria.
- The component hierarchies may be of different kinds.
- Parallel hierarchies can be dependent or independent depending on

whether the component hierarchies share levels.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 14](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=14) nếu cần chi tiết trực quan.*

---

## Slide 15: Example

An example of a dimension that has two parallel independent hierarchies.
The hierarchy ProductGroups is used for grouping products according to
categories or departments, while the hierarchy DistributorLocation groups
them according to distributors’ divisions or regions.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 15](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=15) nếu cần chi tiết trực quan.*

---

## Slide 16: Nonstrict Hierarchy

- A hierarchy that has at least one many-to-many relationship is called nonstrict; otherwise, it is called strict.
- The fact that a hierarchy is strict or not is orthogonal to its kind

Example:
a nonstrict hierarchy where
an employee may be
assigned to several cities.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 16](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=16) nếu cần chi tiết trực quan.*

---

## Slide 17: Facts with Multiple Granularities

- measures are captured at multiple granularities.

Example: sales for the USA might be
reported per state, while European
sales might be reported percity
Example: consider a medical data
warehouse for analyzing patients, where
there is a diagnosis dimension with levels
diagnosis, diagnosis family, and diagnosis
group.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 17](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=17) nếu cần chi tiết trực quan.*

---

## Slide 18: Many-to-Many Dimensions

- In a many-to-many dimension, several members of the dimension

participate in the same fact member.

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 18](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=18) nếu cần chi tiết trực quan.*

---

## Slide 19: Enjoy the Course…!

> *Lưu ý: Slide này có hình ảnh / sơ đồ minh họa. Xem file PDF gốc tại [PDF trang 19](../pdf/DW%202-%20Conceptual%20Data%20WareHouse%20Design.pdf#page=19) nếu cần chi tiết trực quan.*
