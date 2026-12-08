# Database Deployment Guide

## 1. Requirements

- Python 3.11.9
- Oracle Database 21c
- Oracle SQL Developer
- pandas
- python-oracledb

## 2. Oracle Schema

- Username: HOTEL_DDB
- Password: Individually configured
- Default tablespace: USERS
- Temporary tablespace: TEMP
- Quota: 500M

Run the following script as SYSTEM inside the local PDB
if the schema has not been created:

    database/sql/common/00_create_schema.sql

## 3. Install Dependencies

From the repository root:

    python -m pip install -r requirements.txt
    python -m pip install -r database/requirements.txt

## 4. Original Datasets

Ensure the following files exist:

    database/data/HOTEL.csv
    database/data/BOOKING.csv
    database/data/STAY_DETAILS.csv

Do not modify the original datasets.

## 5. Create Physical Tables

Connect to Oracle using HOTEL_DDB.

Site 1:

    database/sql/site1/01_create_tables.sql
    database/sql/site1/02_verify_schema.sql

Site 2:

    database/sql/site2/01_create_tables.sql
    database/sql/site2/02_verify_schema.sql

Site 3:

    database/sql/site3/01_create_tables.sql
    database/sql/site3/02_verify_schema.sql

Do not recreate tables that already exist.

## 6. Automated Data Import

Navigate to the database directory:

    cd database

### Site 1

Dry run:

    python import_data.py --site 1 --dry-run

Actual import:

    python import_data.py --site 1

### Site 2

Dry run:

    python import_data.py --site 2 --dry-run

Actual import:

    python import_data.py --site 2

### Site 3

Dry run:

    python import_data.py --site 3 --dry-run

Actual import:

    python import_data.py --site 3

Enter the local Oracle host, port, service name,
and HOTEL_DDB password when prompted.

Confirm the import by entering yes.

The import tool requires empty target tables.

Data is committed only after row count validation passes.

Do not delete existing records automatically if
the import fails.

## 7. Post-import Verification

Execute the corresponding verification script:

    database/sql/site1/03_verify_data.sql
    database/sql/site2/03_verify_data.sql
    database/sql/site3/03_verify_data.sql

Each script produces a single Query Result containing
expected values, actual values, and validation status.

Run the entire query using Ctrl + Enter.

## 8. Expected Row Counts

| Site | Table          | Expected Rows |
| ---- | -------------- | ------------: |
| 1    | HOTEL          |             2 |
| 1    | BOOKING_1      |         48590 |
| 1    | STAY_DETAILS_1 |         48590 |
| 2    | HOTEL          |             2 |
| 2    | BOOKING_2      |         38399 |
| 2    | STAY_DETAILS_2 |         38399 |
| 3    | HOTEL          |             2 |
| 3    | BOOKING_3A     |         32401 |
| 3    | BOOKING_3B     |         32401 |
| 3    | STAY_DETAILS_3 |         32401 |

Total physical rows: 271187.

## 9. Expected Verification Results

| Site   | Passed Tests | Failed Tests | Information |
| ------ | -----------: | -----------: | ----------: |
| Site 1 |           19 |            0 |           0 |
| Site 2 |           23 |            0 |           0 |
| Site 3 |           23 |            0 |           0 |

NULL children values are preserved according to
the original source fragments:

- Site 1: 4 NULL values.
- Site 2: 0 NULL values.
- Site 3: 0 NULL values.

## 10. Security Rules

- Never commit Oracle passwords.
- Never commit local credentials.
- Never import application data using SYSTEM.
- Never modify another site's physical tables.
- Preserve original identifiers and NULL values.

## 11. Validation Scope

The post-import scripts verify local row counts,
primary keys, foreign keys, fragmentation predicates,
local joins, and constraint status.

Complete distributed reconstruction and comparison
against all original dataset values will be performed
during Phase Q5.

## Stored Procedures and Distributed Data Access

After completing schema creation and data import,
each site can deploy the local stored procedures.

Additional SQL scripts:

- 04_create_procedures.sql
- 05_verify_procedures.sql
- 06_create_database_links.sql
- 07_create_global_views.sql
- 08_verify_global_views.sql

Local procedure deployment does not require other
sites to be online.

Database Link and Global View verification requires
the corresponding remote Oracle databases to be
available.

The expected distributed verification result is
16/16 PASS per site.

For procedure interfaces, transaction management,
Database Link configuration, Global View reconstruction,
and verification instructions, see:

[PL/SQL Procedures and Global Views](database_procedures.md)
