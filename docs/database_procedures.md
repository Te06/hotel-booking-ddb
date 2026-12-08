# PL/SQL Procedures and Global Views

## 1. Overview

This document describes the implementation of local stored
procedures, Oracle Database Links, and global views in the
Hotel Booking Distributed Database project.

The objectives are:

- Provide a consistent stored procedure interface.
- Support local data insertion and retrieval.
- Preserve fragmentation rules and data integrity.
- Support distributed data access through Oracle Database Links.
- Reconstruct global relations from distributed fragments.
- Provide simple SQL commands for system demonstration.

The Oracle Database Link implementation is supplementary
to the Python Distributed Query Engine.

## 2. System Architecture

The system consists of three Oracle 21c database sites.

| Site   | Owner  | Physical Tables                               |
| ------ | ------ | --------------------------------------------- |
| Site 1 | Thach  | HOTEL, BOOKING_1, STAY_DETAILS_1              |
| Site 2 | Quan   | HOTEL, BOOKING_2, STAY_DETAILS_2              |
| Site 3 | Nguyen | HOTEL, BOOKING_3A, BOOKING_3B, STAY_DETAILS_3 |

All sites use the HOTEL_DDB schema.

### 2.1. Horizontal Fragmentation

- Site 1: country = 'PRT'.
- Site 2: country IN ('GBR', 'FRA', 'ESP', 'DEU').
- Site 3: remaining countries and NULL country values.

### 2.2. Vertical Fragmentation

Site 3 divides BOOKING into two vertical fragments:

BOOKING_3A:

- booking_id
- hotel_id
- arrival_year
- country
- customer_type

BOOKING_3B:

- booking_id
- market_segment
- lead_time
- adr
- is_canceled

Both fragments share booking_id as the reconstruction key.

### 2.3. Derived Fragmentation

STAY_DETAILS is horizontally fragmented based on the
booking_id of the corresponding BOOKING fragment.

### 2.4. Replication

The HOTEL relation is fully replicated at all three sites.

## 3. Stored Procedures

Each site implements four standalone stored procedures.

| Procedure         | Purpose                                 |
| ----------------- | --------------------------------------- |
| InsertBooking     | Insert a new local booking              |
| GetBooking        | Retrieve a booking by booking_id        |
| InsertStayDetails | Insert local stay information           |
| GetStayDetails    | Retrieve stay information by booking_id |

There are 12 physical stored procedures across three sites.

### 3.1. InsertBooking

Input parameters:

| Parameter        | Data Type |
| ---------------- | --------- |
| p_booking_id     | NUMBER    |
| p_hotel_id       | NUMBER    |
| p_arrival_year   | NUMBER    |
| p_country        | VARCHAR2  |
| p_customer_type  | VARCHAR2  |
| p_market_segment | VARCHAR2  |
| p_lead_time      | NUMBER    |
| p_adr            | NUMBER    |
| p_is_canceled    | NUMBER    |

Implementation:

- Site 1 inserts into BOOKING_1.
- Site 2 inserts into BOOKING_2.
- Site 3 inserts into BOOKING_3A and BOOKING_3B.
- Each site validates its country fragmentation predicate.
- Site 3 uses SAVEPOINT and exception handling to prevent
  partial insertion into its vertical fragments.
- The caller is responsible for transaction completion.

Example at Site 2:

```sql
BEGIN
    InsertBooking(
        900000001,
        1,
        2017,
        'GBR',
        'Transient',
        'Online TA',
        10,
        125.50,
        0
    );
END;
/
```

### 3.2. GetBooking

Parameters:

| Parameter    | Mode | Data Type     |
| ------------ | ---- | ------------- |
| p_booking_id | IN   | NUMBER        |
| p_result     | OUT  | SYS_REFCURSOR |

The procedure retrieves booking information using booking_id.

Site 3 reconstructs the complete booking by joining
BOOKING_3A and BOOKING_3B on booking_id.

Example:

```sql
VARIABLE booking_result REFCURSOR

BEGIN
    GetBooking(900000001, :booking_result);
END;
/

PRINT booking_result
```

### 3.3. InsertStayDetails

Input parameters:

| Parameter            | Data Type |
| -------------------- | --------- |
| p_booking_id         | NUMBER    |
| p_arrival_month      | VARCHAR2  |
| p_arrival_day        | NUMBER    |
| p_adults             | NUMBER    |
| p_children           | NUMBER    |
| p_babies             | NUMBER    |
| p_weekend_nights     | NUMBER    |
| p_week_nights        | NUMBER    |
| p_reserved_room_type | VARCHAR2  |
| p_meal               | VARCHAR2  |

The procedure inserts stay information into the local
STAY_DETAILS fragment.

The foreign key ensures that the corresponding booking
exists at the same site.

Example:

```sql
BEGIN
    InsertStayDetails(
        900000001,
        'July',
        15,
        2,
        1,
        0,
        2,
        3,
        'A',
        'BB'
    );
END;
/
```

### 3.4. GetStayDetails

Parameters:

| Parameter    | Mode | Data Type     |
| ------------ | ---- | ------------- |
| p_booking_id | IN   | NUMBER        |
| p_result     | OUT  | SYS_REFCURSOR |

The procedure retrieves stay information from the local
STAY_DETAILS fragment.

Example:

```sql
VARIABLE stay_result REFCURSOR

BEGIN
    GetStayDetails(900000001, :stay_result);
END;
/

PRINT stay_result
```

## 4. Transaction Management

The stored procedures do not execute COMMIT internally.

The caller controls transaction completion using:

```sql
COMMIT;
```

or:

```sql
ROLLBACK;
```

This allows booking and stay information to be inserted
within the same local transaction.

Site 3 uses SAVEPOINT and ROLLBACK TO to prevent partial
booking insertion when an exception occurs.

The verification scripts use temporary booking records
and rollback to preserve the original dataset.

Run insertion examples only in a dedicated test session,
with autocommit disabled and an unused booking_id.

Global booking_id uniqueness across independent sites
must be managed by the caller.

## 5. Oracle Database Links

Oracle Database Links provide access to remote Oracle
databases through SQL statements.

Each site is designed to create two private Database Links.

| Source Site | Database Links         |
| ----------- | ---------------------- |
| Site 1      | SITE2_LINK, SITE3_LINK |
| Site 2      | SITE1_LINK, SITE3_LINK |
| Site 3      | SITE1_LINK, SITE2_LINK |

The complete system requires six Database Links.

### 5.1. Required Privilege

Execute as SYSTEM in the corresponding PDB:

```sql
GRANT CREATE DATABASE LINK TO HOTEL_DDB;
```

### 5.2. Connection Requirements

- Remote Oracle Listener must be reachable.
- Correct remote IP address and Listener port.
- Correct Oracle Service Name.
- Valid remote database credentials.
- CREATE DATABASE LINK privilege.
- Compatible GLOBAL_NAMES configuration.

Passwords must not be committed to GitHub.

The Database Link scripts accept connection information
at runtime through SQL\*Plus substitution variables.

The current design uses the HOTEL_DDB account on the
remote database.

Although global views are read-only, the Database Link
account itself may have write privileges.

### 5.3. Connection Verification

Example at Site 2:

```sql
SELECT 1 FROM dual@SITE1_LINK;

SELECT 1 FROM dual@SITE3_LINK;
```

Expected result:

Both queries return the value 1.

### 5.4. Remote Data Access

Example at Site 2:

```sql
SELECT *
FROM BOOKING_1@SITE1_LINK;
```

Oracle retrieves records from Site 1 without requiring
a local copy of BOOKING_1.

## 6. Global Views

Each site provides three read-only global views.

| View                | Expected Rows |
| ------------------- | ------------: |
| HOTEL_GLOBAL        |             2 |
| BOOKING_GLOBAL      |        119390 |
| STAY_DETAILS_GLOBAL |        119390 |

There are nine global views across three sites.

### 6.1. HOTEL_GLOBAL

The HOTEL relation is fully replicated.

Therefore, the global view uses the local HOTEL table
instead of combining all three replicas.

Example:

```sql
CREATE OR REPLACE VIEW HOTEL_GLOBAL AS
SELECT hotel_id, hotel_name
FROM HOTEL
WITH READ ONLY;
```

### 6.2. BOOKING_GLOBAL

The global BOOKING relation is reconstructed using:

- BOOKING_1 from Site 1.
- BOOKING_2 from Site 2.
- BOOKING_3A JOIN BOOKING_3B from Site 3.

The vertical fragments are reconstructed using JOIN.

The horizontal fragments are reconstructed using UNION ALL.

Expected reconstruction:

48590 + 38399 + 32401 = 119390 rows.

### 6.3. STAY_DETAILS_GLOBAL

The global STAY_DETAILS relation is reconstructed using
UNION ALL across the three derived fragments.

Expected reconstruction:

48590 + 38399 + 32401 = 119390 rows.

### 6.4. Global Query Examples

The following queries use the same syntax at every site:

```sql
SELECT * FROM HOTEL_GLOBAL;

SELECT * FROM BOOKING_GLOBAL;

SELECT * FROM STAY_DETAILS_GLOBAL;
```

Example with selection conditions:

```sql
SELECT booking_id, country, adr
FROM BOOKING_GLOBAL
WHERE country = 'PRT'
AND adr > 100;
```

Example of a global join:

```sql
SELECT b.booking_id,
       b.country,
       h.hotel_name,
       s.arrival_month
FROM BOOKING_GLOBAL b
JOIN HOTEL_GLOBAL h
    ON b.hotel_id = h.hotel_id
JOIN STAY_DETAILS_GLOBAL s
    ON b.booking_id = s.booking_id
WHERE b.country = 'GBR';
```

These views demonstrate fragmentation transparency
and location transparency.

## 7. SQL Script Organization

Each site contains the following SQL scripts.

| Script                       | Description                    |
| ---------------------------- | ------------------------------ |
| 01_create_tables.sql         | Create physical tables         |
| 02_verify_schema.sql         | Verify schema structure        |
| 03_verify_data.sql           | Verify imported data           |
| 04_create_procedures.sql     | Create four stored procedures  |
| 05_verify_procedures.sql     | Verify local stored procedures |
| 06_create_database_links.sql | Create private Database Links  |
| 07_create_global_views.sql   | Create three global views      |
| 08_verify_global_views.sql   | Verify distributed data access |

The scripts are located in:

- database/sql/site1/
- database/sql/site2/
- database/sql/site3/

The common schema creation script is located in:

- database/sql/common/00_create_schema.sql

## 8. Deployment Instructions

### 8.1. Local Procedure Deployment

Connect to HOTEL_DDB and execute:

1. 04_create_procedures.sql
2. 05_verify_procedures.sql

Verify procedure compilation:

```sql
SELECT object_name,
       object_type,
       status
FROM user_objects
WHERE object_type = 'PROCEDURE'
AND object_name IN (
    'INSERTBOOKING',
    'GETBOOKING',
    'INSERTSTAYDETAILS',
    'GETSTAYDETAILS'
)
ORDER BY object_name;
```

Expected result:

Four procedures with VALID status.

### 8.2. Distributed Deployment

Ensure all three Oracle databases are online
and reachable before distributed verification.

Execute the following steps at each site:

1. Grant CREATE DATABASE LINK if required.
2. Execute 06_create_database_links.sql.
3. Verify both remote Database Links.
4. Execute 07_create_global_views.sql.
5. Execute 08_verify_global_views.sql.

Use SQL\*Plus for the Database Link scripts.

Do not recreate an existing Database Link without
checking its current configuration.

## 9. Verification

### 9.1. Expected Physical Row Counts

| Site   | Physical Rows |
| ------ | ------------: |
| Site 1 |         97182 |
| Site 2 |         76800 |
| Site 3 |         97205 |
| Total  |        271187 |

### 9.2. Local Procedure Verification

The local verification scripts test:

- Booking insertion.
- Stay information insertion.
- Booking retrieval.
- Stay information retrieval.
- Test data rollback.
- Original dataset row counts.

Returned cursor values must be inspected to confirm
that the inserted sample records are retrieved correctly.

### 9.3. Global View Verification

Each site performs 16 verification checks.

| Test                     | Expected |
| ------------------------ | -------: |
| First Database Link      |        1 |
| Second Database Link     |        1 |
| HOTEL_GLOBAL rows        |        2 |
| BOOKING_GLOBAL rows      |   119390 |
| STAY_DETAILS_GLOBAL rows |   119390 |
| BOOKING unique IDs       |   119390 |
| STAY_DETAILS unique IDs  |   119390 |
| Site 1 country rows      |    48590 |
| Site 2 country rows      |    38399 |
| Site 3 country rows      |    32401 |
| NULL country             |      488 |
| NULL children            |        4 |
| Booking without hotel    |        0 |
| Stay without booking     |        0 |
| Booking without stay     |        0 |
| Valid global views       |        3 |

Expected result: 16/16 PASS per site.

Expected total: 48/48 PASS across three sites.

These checks complement the exact-value comparison
performed by the Python fragmentation validation module.

### 9.4. Current Verification Status

| Component                    | Site 1  | Site 2  | Site 3  |
| ---------------------------- | ------- | ------- | ------- |
| Procedure compilation        | PASS    | PASS    | Pending |
| Local procedure verification | Pending | PASS    | Pending |
| Database Link verification   | Pending | Pending | Pending |
| Global View verification     | Pending | Pending | Pending |

The current status is based on reported deployment
and verification results.

Distributed verification remains pending until all
required Oracle database connections are available.

## 10. Network Architecture

The project uses two separate communication mechanisms.

### 10.1. Python Peer Network

The Python network supports communication between
the distributed application components.

| Site   | Peer Port |
| ------ | --------: |
| Site 1 |      9001 |
| Site 2 |      9002 |
| Site 3 |      9003 |

### 10.2. Oracle Database Network

Oracle Database Links use the Oracle Listener port
of each destination database.

The Oracle Listener ports are independent of the
Python Peer Server ports.

Successful Radmin VPN ping tests do not automatically
confirm Oracle authentication or Database Link connectivity.

## 11. Security Considerations

- Use private Database Links.
- Avoid committing database credentials.
- Use local configuration files for machine-specific settings.
- Keep global views read-only.
- Grant only the required database privileges.
- Avoid running verification scripts with pending transactions.
- Preserve the original dataset through rollback.

## 12. Limitations

- Stored procedures operate on local fragments.
- Global booking_id allocation is managed externally.
- Global views are read-only.
- Distributed queries depend on remote site availability.
- Replica synchronization is not implemented.
- Advanced negative-case procedure testing is outside
  the current verification scope.
- Global Views do not replace the Python Distributed
  Query Engine or its optimization mechanisms.

## 13. Conclusion

The implementation provides a consistent local PL/SQL
interface across all three Oracle database sites.

Oracle Database Links and global views are designed
to support transparent distributed data access.

Final distributed correctness and connectivity must
be confirmed through the verification scripts during
system integration.
