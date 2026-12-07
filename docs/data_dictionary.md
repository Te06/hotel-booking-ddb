# Hotel Booking Distributed Database

# Data Dictionary

## 1. Dataset Overview

| Table        | Records | Attributes | Primary Key |
| ------------ | ------: | ---------: | ----------- |
| HOTEL        |       2 |          2 | hotel_id    |
| BOOKING      |  119390 |          9 | booking_id  |
| STAY_DETAILS |  119390 |         10 | booking_id  |

## 2. CSV File Specifications

- Encoding: UTF-8
- BOM: No
- Delimiter: Comma (,)
- Line ending: CRLF
- Header: Yes
- Invalid column count rows: 0

| File             | Size (bytes) | Records | Columns |
| ---------------- | -----------: | ------: | ------: |
| HOTEL.csv        |           51 |       2 |       2 |
| BOOKING.csv      |      5841818 |  119390 |       9 |
| STAY_DETAILS.csv |      3791841 |  119390 |      10 |

## 3. Global Schema

### 3.1. HOTEL

Stores hotel identification information.

| Attribute  | Oracle Data Type  | Nullable | Constraint | Description             |
| ---------- | ----------------- | -------- | ---------- | ----------------------- |
| hotel_id   | NUMBER(5)         | No       | PK         | Unique hotel identifier |
| hotel_name | VARCHAR2(50 CHAR) | No       | NOT NULL   | Hotel name              |

### 3.2. BOOKING

Stores general hotel booking information.

| Attribute      | Oracle Data Type  | Nullable | Constraint                   | Description                      |
| -------------- | ----------------- | -------- | ---------------------------- | -------------------------------- |
| booking_id     | NUMBER(10)        | No       | PK                           | Unique booking identifier        |
| hotel_id       | NUMBER(5)         | No       | FK, NOT NULL                 | References HOTEL.hotel_id        |
| arrival_year   | NUMBER(4)         | No       | NOT NULL                     | Arrival year                     |
| country        | VARCHAR2(3 CHAR)  | Yes      | None                         | Customer country code            |
| customer_type  | VARCHAR2(20 CHAR) | No       | NOT NULL                     | Customer category                |
| market_segment | VARCHAR2(30 CHAR) | No       | NOT NULL                     | Market segment                   |
| lead_time      | NUMBER(5)         | No       | CHECK (lead_time >= 0)       | Days between booking and arrival |
| adr            | NUMBER(10,2)      | No       | NOT NULL                     | Average daily rate               |
| is_canceled    | NUMBER(1)         | No       | CHECK (is_canceled IN (0,1)) | Booking cancellation status      |

### 3.3. STAY_DETAILS

Stores detailed accommodation information.

| Attribute          | Oracle Data Type  | Nullable | Constraint                           | Description                   |
| ------------------ | ----------------- | -------- | ------------------------------------ | ----------------------------- |
| booking_id         | NUMBER(10)        | No       | PK, FK                               | References BOOKING.booking_id |
| arrival_month      | VARCHAR2(10 CHAR) | No       | NOT NULL                             | Arrival month                 |
| arrival_day        | NUMBER(2)         | No       | CHECK (arrival_day BETWEEN 1 AND 31) | Arrival day of month          |
| adults             | NUMBER(3)         | No       | CHECK (adults >= 0)                  | Number of adults              |
| children           | NUMBER(3)         | Yes      | CHECK (children >= 0)                | Number of children            |
| babies             | NUMBER(3)         | No       | CHECK (babies >= 0)                  | Number of babies              |
| weekend_nights     | NUMBER(3)         | No       | CHECK (weekend_nights >= 0)          | Number of weekend nights      |
| week_nights        | NUMBER(3)         | No       | CHECK (week_nights >= 0)             | Number of weekday nights      |
| reserved_room_type | CHAR(1)           | No       | NOT NULL                             | Reserved room type code       |
| meal               | VARCHAR2(15 CHAR) | No       | NOT NULL                             | Meal package                  |

## 4. Global Relationships

| Parent Table | Child Table  | Relationship       | Reference                                     |
| ------------ | ------------ | ------------------ | --------------------------------------------- |
| HOTEL        | BOOKING      | 1:N                | BOOKING.hotel_id -> HOTEL.hotel_id            |
| BOOKING      | STAY_DETAILS | 1:1 in the dataset | STAY_DETAILS.booking_id -> BOOKING.booking_id |

## 5. Data Integrity Rules

- All primary keys must be unique and non-null.
- All foreign keys must reference existing parent records.
- All attributes marked Nullable = No must enforce NOT NULL, either explicitly or through a primary key.
- Every booking in the current dataset has exactly one stay details record.
- The cancellation status must be either 0 or 1.
- Missing country values must be preserved as NULL.
- Missing children values must be preserved as NULL.
- Original country codes must be preserved.
- Negative ADR values must be preserved.
- No original dataset records are removed or modified.

## 6. Data Quality Observations

| Observation                   | Result |
| ----------------------------- | ------ |
| Missing country values        | 488    |
| Missing children values       | 4      |
| Negative ADR values           | 1      |
| Duplicate primary keys        | 0      |
| NULL primary keys             | 0      |
| Invalid foreign keys          | 0      |
| Duplicate full records        | 0      |
| Bookings without stay details | 0      |
| Stay details without bookings | 0      |

## 7. Validation Summary

| Validation                         | Status |
| ---------------------------------- | ------ |
| CSV Format Validation              | PASS   |
| Primary Key Validation             | PASS   |
| Foreign Key Validation             | PASS   |
| One-to-One Relationship Validation | PASS   |

## 8. Fragmentation Strategy

The Hotel Booking Distributed Database consists of three
physical database sites.

The fragmentation strategy combines:

- Full Replication.
- Primary Horizontal Fragmentation.
- Derived Horizontal Fragmentation.
- Vertical Fragmentation.
- Hybrid Fragmentation.

### 8.1. HOTEL - Full Replication

The HOTEL relation is fully replicated across all three sites.

| Site   | Physical Table | Expected Records |
| ------ | -------------- | ---------------: |
| Site 1 | HOTEL          |                2 |
| Site 2 | HOTEL          |                2 |
| Site 3 | HOTEL          |                2 |

All HOTEL replicas have the same structure and data.

Purpose:

- Provide local hotel information at each site.
- Maintain local foreign key constraints.
- Reduce remote joins.
- Reduce network communication.
- Improve local query performance.

### 8.2. BOOKING - Primary Horizontal Fragmentation

The BOOKING relation is horizontally fragmented based
on the country attribute.

#### Fragmentation Predicates

| Predicate | Condition                                                             |
| --------- | --------------------------------------------------------------------- |
| P1        | country = 'PRT'                                                       |
| P2        | country IN ('GBR', 'FRA', 'ESP', 'DEU')                               |
| P3        | country NOT IN ('PRT', 'GBR', 'FRA', 'ESP', 'DEU') OR country IS NULL |

#### Horizontal Fragments

| Fragment  | Predicate | Expected Records | Percentage |
| --------- | --------- | ---------------: | ---------: |
| BOOKING_1 | P1        |            48590 |     40.70% |
| BOOKING_2 | P2        |            38399 |     32.16% |
| BOOKING_3 | P3        |            32401 |     27.14% |
| Total     |           |           119390 |       100% |

BOOKING_1 and BOOKING_2 retain all attributes of
the global BOOKING relation.

BOOKING_3 is a logical intermediate fragment.
It is not created as a separate physical table.

All 488 records with NULL country values are
allocated to BOOKING_3.

#### Site 2 Country Distribution

| Country | Records |
| ------- | ------: |
| GBR     |   12129 |
| FRA     |   10415 |
| ESP     |    8568 |
| DEU     |    7287 |
| Total   |   38399 |

### 8.3. BOOKING_3 - Vertical Fragmentation

The BOOKING_3 horizontal fragment is further divided
into two vertical fragments.

This combination of horizontal and vertical fragmentation
is called hybrid fragmentation.

The booking_id attribute is retained in both vertical
fragments to support reconstruction.

#### BOOKING_3A - General Booking Information

| Attribute     | Oracle Data Type  | Nullable | Key |
| ------------- | ----------------- | -------- | --- |
| booking_id    | NUMBER(10)        | No       | PK  |
| hotel_id      | NUMBER(5)         | No       | FK  |
| arrival_year  | NUMBER(4)         | No       |     |
| country       | VARCHAR2(3 CHAR)  | Yes      |     |
| customer_type | VARCHAR2(20 CHAR) | No       |     |

Expected records: 32401.

Number of attributes: 5.

Foreign key reference:

- BOOKING_3A.hotel_id references HOTEL.hotel_id.

Fragmentation constraint:

    country NOT IN ('PRT', 'GBR', 'FRA', 'ESP', 'DEU')
    OR country IS NULL

#### BOOKING_3B - Commercial Booking Information

| Attribute      | Oracle Data Type  | Nullable | Key    |
| -------------- | ----------------- | -------- | ------ |
| booking_id     | NUMBER(10)        | No       | PK, FK |
| market_segment | VARCHAR2(30 CHAR) | No       |        |
| lead_time      | NUMBER(5)         | No       |        |
| adr            | NUMBER(10,2)      | No       |        |
| is_canceled    | NUMBER(1)         | No       |        |

Expected records: 32401.

Number of attributes: 5.

Foreign key reference:

- BOOKING_3B.booking_id references BOOKING_3A.booking_id.

#### Vertical Fragmentation Rules

- Both fragments retain booking_id.
- All non-key attributes are separated without duplication.
- All original BOOKING_3 attributes are preserved.
- Both fragments must contain the same set of booking IDs.
- Both fragments must be reconstructed using booking_id.
- Insert operations involving both fragments must be
  performed within the same local transaction.

### 8.4. STAY_DETAILS - Derived Horizontal Fragmentation

The STAY_DETAILS relation is horizontally fragmented
according to the booking_id attribute of the corresponding
BOOKING fragments.

| Fragment       | Derived From | Expected Records |
| -------------- | ------------ | ---------------: |
| STAY_DETAILS_1 | BOOKING_1    |            48590 |
| STAY_DETAILS_2 | BOOKING_2    |            38399 |
| STAY_DETAILS_3 | BOOKING_3A   |            32401 |
| Total          |              |           119390 |

All STAY_DETAILS fragments retain the original
STAY_DETAILS schema.

Foreign key references:

- STAY_DETAILS_1.booking_id references BOOKING_1.booking_id.
- STAY_DETAILS_2.booking_id references BOOKING_2.booking_id.
- STAY_DETAILS_3.booking_id references BOOKING_3A.booking_id.

Purpose:

- Maintain related records at the same physical site.
- Support local joins.
- Maintain referential integrity.
- Reduce distributed join operations.
- Reduce network communication.

## 9. Fragmentation Correctness

### 9.1. Completeness

Every record in the original BOOKING relation must
belong to exactly one horizontal fragment.

| Validation                | Result |
| ------------------------- | -----: |
| Original BOOKING records  | 119390 |
| Allocated BOOKING records | 119390 |
| Difference                |      0 |
| Unallocated records       |      0 |

For vertical fragmentation, all original attributes
must be preserved across BOOKING_3A and BOOKING_3B.

For derived fragmentation, all STAY_DETAILS records
must be allocated according to their booking IDs.

### 9.2. Disjointness

Horizontal fragments must not contain overlapping
booking IDs.

| Validation                  | Result |
| --------------------------- | -----: |
| Overlapping BOOKING records |      0 |
| Horizontal Disjointness     |   PASS |

For vertical fragmentation, the booking_id attribute
is intentionally shared between BOOKING_3A and BOOKING_3B.

All other attributes are separated without duplication.

Full HOTEL replication intentionally duplicates
the complete HOTEL relation across the three sites.

### 9.3. Reconstructability

#### BOOKING Reconstruction

First reconstruct the logical BOOKING_3 fragment:

    BOOKING_3 =
        BOOKING_3A JOIN BOOKING_3B
        ON BOOKING_3A.booking_id = BOOKING_3B.booking_id

Then reconstruct the global BOOKING relation:

    BOOKING =
        BOOKING_1
        UNION ALL BOOKING_2
        UNION ALL BOOKING_3

The reconstructed BOOKING relation must contain:

- 119390 records.
- 9 attributes.
- Unique booking IDs.
- All original BOOKING values.

The repeated booking_id attribute must appear only once
in the reconstructed BOOKING_3 relation.

#### STAY_DETAILS Reconstruction

    STAY_DETAILS =
        STAY_DETAILS_1
        UNION ALL STAY_DETAILS_2
        UNION ALL STAY_DETAILS_3

The reconstructed STAY_DETAILS relation must contain:

- 119390 records.
- 10 attributes.
- Unique booking IDs.
- All original STAY_DETAILS values.

#### HOTEL Reconstruction

The global HOTEL relation can be obtained from any
consistent full replica.

All three HOTEL replicas must contain the same
two hotel records.

The reconstruction expressions above describe conceptual
relational operations. Actual distributed SQL execution
will be implemented and validated in later phases.

### 9.4. Fragmentation Validation Status

| Validation                            | Status  |
| ------------------------------------- | ------- |
| Dataset-level horizontal completeness | PASS    |
| Dataset-level horizontal disjointness | PASS    |
| NULL country allocation               | PASS    |
| Physical horizontal fragmentation     | PENDING |
| Physical derived fragmentation        | PENDING |
| Physical vertical fragmentation       | PENDING |
| Lossless vertical reconstruction      | PENDING |
| Distributed global reconstruction     | PENDING |
| HOTEL replica consistency             | PENDING |

Physical validation will be performed after Oracle
schema implementation and data import.

## 10. Allocation Dictionary

### 10.1. Physical Site Information

| Site   | Member | Main Responsibility                        |
| ------ | ------ | ------------------------------------------ |
| Site 1 | Thach  | Query Engine and Query Optimization        |
| Site 2 | Quan   | Oracle Database and Data Fragmentation     |
| Site 3 | Nguyen | Networking, Distributed Execution, and CLI |

Each site uses:

- Oracle Database.
- A local database schema.
- Local physical tables.
- Peer-to-peer communication.
- Distributed query execution.

### 10.2. Site 1 Allocation

Fragmentation predicate:

    country = 'PRT'

| Physical Table | Expected Records | Attributes |
| -------------- | ---------------: | ---------: |
| HOTEL          |                2 |          2 |
| BOOKING_1      |            48590 |          9 |
| STAY_DETAILS_1 |            48590 |         10 |
| Total          |            97182 |            |

Primary keys:

- HOTEL.hotel_id.
- BOOKING_1.booking_id.
- STAY_DETAILS_1.booking_id.

Foreign keys:

- BOOKING_1.hotel_id references HOTEL.hotel_id.
- STAY_DETAILS_1.booking_id references BOOKING_1.booking_id.

Local constraints:

- BOOKING_1.country must not be NULL.
- BOOKING_1.country must be equal to 'PRT'.
- All common global schema constraints must be preserved.

Total physical tables: 3.

### 10.3. Site 2 Allocation

Fragmentation predicate:

    country IN ('GBR', 'FRA', 'ESP', 'DEU')

| Physical Table | Expected Records | Attributes |
| -------------- | ---------------: | ---------: |
| HOTEL          |                2 |          2 |
| BOOKING_2      |            38399 |          9 |
| STAY_DETAILS_2 |            38399 |         10 |
| Total          |            76800 |            |

Primary keys:

- HOTEL.hotel_id.
- BOOKING_2.booking_id.
- STAY_DETAILS_2.booking_id.

Foreign keys:

- BOOKING_2.hotel_id references HOTEL.hotel_id.
- STAY_DETAILS_2.booking_id references BOOKING_2.booking_id.

Local constraints:

- BOOKING_2.country must not be NULL.
- BOOKING_2.country must belong to the Site 2 country group.
- All common global schema constraints must be preserved.

Total physical tables: 3.

### 10.4. Site 3 Allocation

Fragmentation predicate:

    country NOT IN ('PRT', 'GBR', 'FRA', 'ESP', 'DEU')
    OR country IS NULL

| Physical Table | Expected Records | Attributes |
| -------------- | ---------------: | ---------: |
| HOTEL          |                2 |          2 |
| BOOKING_3A     |            32401 |          5 |
| BOOKING_3B     |            32401 |          5 |
| STAY_DETAILS_3 |            32401 |         10 |
| Total          |            97205 |            |

Primary keys:

- HOTEL.hotel_id.
- BOOKING_3A.booking_id.
- BOOKING_3B.booking_id.
- STAY_DETAILS_3.booking_id.

Foreign keys:

- BOOKING_3A.hotel_id references HOTEL.hotel_id.
- BOOKING_3B.booking_id references BOOKING_3A.booking_id.
- STAY_DETAILS_3.booking_id references BOOKING_3A.booking_id.

Local constraints:

- BOOKING_3A.country may contain NULL.
- BOOKING_3A.country must satisfy the Site 3 predicate.
- BOOKING_3A and BOOKING_3B must contain matching booking IDs.
- All common global schema constraints must be preserved.

Total physical tables: 4.

### 10.5. Global Allocation Matrix

| Physical Table        | Site 1 | Site 2 | Site 3 |
| --------------------- | ------ | ------ | ------ |
| HOTEL                 | Yes    | Yes    | Yes    |
| BOOKING_1             | Yes    | No     | No     |
| BOOKING_2             | No     | Yes    | No     |
| BOOKING_3A            | No     | No     | Yes    |
| BOOKING_3B            | No     | No     | Yes    |
| STAY_DETAILS_1        | Yes    | No     | No     |
| STAY_DETAILS_2        | No     | Yes    | No     |
| STAY_DETAILS_3        | No     | No     | Yes    |
| Total Physical Tables | 3      | 3      | 4      |

### 10.6. Physical Storage Summary

| Site   | Physical Tables | Expected Stored Rows |
| ------ | --------------: | -------------------: |
| Site 1 |               3 |                97182 |
| Site 2 |               3 |                76800 |
| Site 3 |               4 |                97205 |
| Total  |              10 |               271187 |

#### Global Logical Records

| Global Relation | Records |
| --------------- | ------: |
| HOTEL           |       2 |
| BOOKING         |  119390 |
| STAY_DETAILS    |  119390 |
| Total           |  238782 |

The total number of stored physical rows is greater
than the total number of logical records because of:

- Full replication of HOTEL across three sites.
- Vertical fragmentation of BOOKING_3.
- Repetition of booking_id in both vertical fragments.

The additional physical rows do not represent
additional original booking records.

The physical row totals are not measurements of
storage size in bytes.

### 10.7. Reference Dictionary

| Site   | Child Table    | Foreign Key | Parent Table | Referenced Key |
| ------ | -------------- | ----------- | ------------ | -------------- |
| Site 1 | BOOKING_1      | hotel_id    | HOTEL        | hotel_id       |
| Site 1 | STAY_DETAILS_1 | booking_id  | BOOKING_1    | booking_id     |
| Site 2 | BOOKING_2      | hotel_id    | HOTEL        | hotel_id       |
| Site 2 | STAY_DETAILS_2 | booking_id  | BOOKING_2    | booking_id     |
| Site 3 | BOOKING_3A     | hotel_id    | HOTEL        | hotel_id       |
| Site 3 | BOOKING_3B     | booking_id  | BOOKING_3A   | booking_id     |
| Site 3 | STAY_DETAILS_3 | booking_id  | BOOKING_3A   | booking_id     |

Total primary key constraints: 10.

Total foreign key constraints: 7.

All foreign key references are local to their
corresponding physical database sites.

### 10.8. Table Creation Order

Tables must be created in dependency order
to avoid foreign key constraint errors.

#### Site 1

1. HOTEL.
2. BOOKING_1.
3. STAY_DETAILS_1.

#### Site 2

1. HOTEL.
2. BOOKING_2.
3. STAY_DETAILS_2.

#### Site 3

1. HOTEL.
2. BOOKING_3A.
3. BOOKING_3B.
4. STAY_DETAILS_3.

BOOKING_3B and STAY_DETAILS_3 both depend
on BOOKING_3A.

### 10.9. Data Import Order

The data import process must follow the same
parent-before-child dependency order.

- Import HOTEL replicas first.
- Import the corresponding BOOKING fragments.
- Import BOOKING_3A before BOOKING_3B.
- Import STAY_DETAILS fragments after their parent
  BOOKING fragments.
- Preserve the original booking IDs and hotel IDs.
- Preserve all original NULL values.
- Validate row counts after each import.
- Validate primary key and foreign key integrity.

## 11. Dataset Analysis Implementation

### 11.1. Analysis Module Structure

    database/
    ├── analysis/
    │   ├── __init__.py
    │   ├── data_loader.py
    │   ├── schema_analysis.py
    │   ├── missing_values.py
    │   ├── string_analysis.py
    │   ├── numeric_analysis.py
    │   ├── country_distribution.py
    │   ├── primary_key_validation.py
    │   ├── foreign_key_validation.py
    │   └── csv_validation.py
    ├── data/
    │   ├── HOTEL.csv
    │   ├── BOOKING.csv
    │   └── STAY_DETAILS.csv
    ├── tests/
    │   ├── output_old.txt
    │   └── output_new.txt
    ├── requirements.txt
    └── analyze_dataset.py

### 11.2. Module Responsibilities

| Module                    | Responsibility                              |
| ------------------------- | ------------------------------------------- |
| data_loader.py            | Load original CSV datasets                  |
| schema_analysis.py        | Analyze dataset structure                   |
| missing_values.py         | Detect missing and empty values             |
| string_analysis.py        | Analyze string lengths and distinct values  |
| numeric_analysis.py       | Analyze numeric ranges and precision        |
| country_distribution.py   | Analyze horizontal fragmentation predicates |
| primary_key_validation.py | Validate primary key integrity              |
| foreign_key_validation.py | Validate foreign keys and relationships     |
| csv_validation.py         | Validate physical CSV format                |
| analyze_dataset.py        | Coordinate all analysis modules             |

### 11.3. Execution Instructions

From the repository root:

    python -m pip install -r database/requirements.txt

Run the complete dataset analysis:

    python database/analyze_dataset.py

Run CSV validation independently:

    cd database
    python -m analysis.csv_validation

### 11.4. Regression Testing

The original monolithic analysis program was
refactored into independent Python modules.

The original and refactored outputs were compared
using the Windows File Compare utility.

    fc /b tests\output_old.txt tests\output_new.txt

Result:

    FC: no differences encountered

Regression testing status: PASS.

This regression test was performed before the addition
of the CSV format validation module.

The extended main program was subsequently executed
with CSV validation enabled and completed successfully.

## 12. Final Dataset Validation Summary

| Validation                | Result                     | Status   |
| ------------------------- | -------------------------- | -------- |
| HOTEL record count        | 2                          | PASS     |
| BOOKING record count      | 119390                     | PASS     |
| STAY_DETAILS record count | 119390                     | PASS     |
| CSV format validation     | Valid                      | PASS     |
| CSV header validation     | Valid                      | PASS     |
| CSV column count errors   | 0                          | PASS     |
| Schema analysis           | Completed                  | PASS     |
| Missing value analysis    | Completed                  | PASS     |
| String length analysis    | Completed                  | PASS     |
| Numeric range analysis    | Completed                  | PASS     |
| Primary key validation    | Valid                      | PASS     |
| NULL primary keys         | 0                          | PASS     |
| Duplicate primary keys    | 0                          | PASS     |
| Duplicate full records    | 0                          | PASS     |
| Invalid foreign keys      | 0                          | PASS     |
| One-to-one relationship   | Valid in current dataset   | PASS     |
| Horizontal completeness   | 119390 allocated           | PASS     |
| Horizontal disjointness   | 0 overlapping records      | PASS     |
| NULL country allocation   | 488 records at Site 3      | PASS     |
| Oracle data type design   | Defined                    | COMPLETE |
| Global schema design      | Defined                    | COMPLETE |
| Fragmentation design      | Defined                    | COMPLETE |
| Allocation design         | Defined                    | COMPLETE |
| Code refactoring          | Completed                  | PASS     |
| Regression testing        | Identical original outputs | PASS     |

## 13. Design Decisions and Data Preservation

### 13.1. Missing Values

The original dataset contains:

- 488 missing country values.
- 4 missing children values.

These missing values must be preserved as Oracle NULL.

Missing country values must be allocated to Site 3.

### 13.2. Numeric Data

The adr attribute contains one negative value: -6.38.

This value must be preserved.

No non-negative CHECK constraint is applied to adr.

The children attribute contains missing values,
but all non-null values are integers.

Therefore, NUMBER(3) is used instead of a floating-point
Oracle data type.

### 13.3. Country Codes

The dataset contains both CN and CHN.

These original values must not be standardized,
merged, or modified during data import.

### 13.4. Arrival Year

The current dataset contains arrival years from
2015 to 2017.

The Oracle schema does not restrict arrival_year
to these three years.

### 13.5. Referential Integrity

All original identifiers must be preserved.

Local primary key and foreign key constraints
must be implemented at each physical site.

The BOOKING and STAY_DETAILS relations have a
one-to-one relationship in the current dataset.

Primary key and foreign key constraints enforce
at most one stay details record per booking.

The requirement for every booking to have exactly
one stay details record must also be maintained
through application logic and data validation.

### 13.6. Distributed Integrity

Global booking ID uniqueness must be preserved
across all horizontal fragments.

Local primary key constraints alone cannot enforce
uniqueness across independent database sites.

BOOKING_3A and BOOKING_3B must be maintained
consistently through local transaction handling.

HOTEL replicas must remain consistent across
all physical sites.

## 14. Phase Q1 Completion Review

### 14.1. Completed Tasks

- [x] Q1.1 - Dataset Structure Analysis.
- [x] Q1.2 - Data Quality and Distribution Analysis.
- [x] Q1.3 - Primary Key and Foreign Key Validation.
- [x] Q1.4 - Oracle Data Type and Constraint Design.
- [x] Q1.5.1 - Data Dictionary Initialization.
- [x] Q1.5.2 - CSV Format Validation.
- [x] Q1.5.2.1 - CSV Validation Integration.
- [x] Q1.5.3 - Global Schema Data Dictionary.
- [x] Q1.5.4 - Fragmentation Dictionary.
- [x] Q1.5.5 - Allocation Dictionary.
- [x] Q1.5.6 - Summary and Review.
- [x] Q1.R - Code Refactoring.
- [x] Q1.R - Regression Testing.

### 14.2. Deliverables

| Deliverable                         | Status    |
| ----------------------------------- | --------- |
| Original CSV datasets               | Preserved |
| Dataset analysis modules            | Completed |
| CSV format validation               | Completed |
| Global schema design                | Completed |
| Oracle data type definitions        | Completed |
| Primary and foreign key definitions | Completed |
| Fragmentation predicates            | Completed |
| Vertical fragment definitions       | Completed |
| Allocation matrix                   | Completed |
| Reference dictionary                | Completed |
| Data Dictionary                     | Completed |
| Regression testing evidence         | Completed |

### 14.3. Current Project Status

| Phase | Description                             | Status   |
| ----- | --------------------------------------- | -------- |
| Q1    | Dataset Analysis and Schema Design      | COMPLETE |
| Q2    | Oracle Environment Setup - Site 2       | COMPLETE |
| Q3    | Fragmentation and Schema Implementation | PENDING  |
| Q4    | Data Import                             | PENDING  |
| Q5    | Fragmentation Correctness Validation    | PENDING  |
| Q6    | PL/SQL Procedures                       | PENDING  |
| Q7    | System Integration                      | PENDING  |
| Q8    | Documentation and Handover              | PENDING  |

Oracle environment readiness at Site 1 and Site 3
must be confirmed separately.

### 14.4. Next Phase

The next phase is Q3 - Fragmentation and
Schema Implementation.

Planned activities:

1. Prepare SQL script directories.
2. Implement the Site 1 physical schema.
3. Implement the Site 2 physical schema.
4. Implement the Site 3 physical schema.
5. Implement primary key constraints.
6. Implement foreign key constraints.
7. Implement fragmentation CHECK constraints.
8. Verify Oracle table structures.
9. Verify constraint definitions.
10. Prepare schema scripts for team integration.

No physical fragmentation or Oracle data import
is claimed to be completed during Phase Q1.

## 15. Conclusion

The dataset analysis and distributed database design
phase establishes the foundation for implementing
the Hotel Booking Distributed Database.

The global database consists of three logical relations:

- HOTEL.
- BOOKING.
- STAY_DETAILS.

The distributed database design consists of ten
physical tables allocated across three database sites.

The fragmentation strategy combines full replication,
primary horizontal fragmentation, derived horizontal
fragmentation, and hybrid fragmentation.

All original dataset records and attributes are preserved.

Dataset-level integrity validation, CSV format validation,
and horizontal allocation validation have been completed
successfully.

The database design is ready for Oracle physical schema
implementation in Phase Q3.
