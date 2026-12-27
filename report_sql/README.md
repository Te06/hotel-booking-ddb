# Consolidated SQL for the final report

These files collect the deployed SQL definitions relevant to the database design and Oracle demonstration. They are for source review and report preparation; they have not been executed against Oracle as part of this task.

## Contents and object counts

| Site | Stored procedures | Functions | Views | Triggers | Private Database Links | Physical tables |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Site 1 | 8 | 2 | 5 | 1 | 2 | 4 |
| Site 2 | 8 | 2 | 5 | 1 | 2 | 4 |
| Site 3 | 8 | 2 | 5 | 2 | 2 | 5 |
| **Total** | **24** | **6** | **15** | **4** | **6** | **13** |

Each site's five views are `HOTEL_GLOBAL`, `BOOKING_GLOBAL`, `STAY_DETAILS_GLOBAL`, `BOOKING_VERTICAL_VIEW`, and `BOOKING_HORIZONTAL_VIEW`. The two functions are `CalculateTotalRevenue` and `CalculateGlobalRevenue`.

Four booking audit triggers are included: one at Sites 1 and 2, two at Site 3. Each site also has a local `BOOKING_AUDIT` table; physical table counts include these three new tables (10 business tables + 3 audit tables). See [audit deployment and verification](../docs/database_audit_triggers.md). These new definitions have not been deployed or verified against live Oracle as part of this change.

## Files and source provenance

- [`site1.sql`](site1.sql): tables and the original eight procedures plus `CalculateTotalRevenue` from `database/sql/site1/01_create_tables.sql` and `04_create_procedures.sql`; links from `06_create_database_links.sql`; three global views from `07_create_global_views.sql`; global revenue function from `09_create_global_function.sql`.
- [`site2.sql`](site2.sql): corresponding definitions from `database/sql/site2/01_create_tables.sql`, `04_create_procedures.sql`, `06_create_database_links.sql`, `07_create_global_views.sql`, and `09_create_global_function.sql`.
- [`site3.sql`](site3.sql): corresponding definitions from `database/sql/site3/01_create_tables.sql`, `04_create_procedures.sql`, `06_create_database_links.sql`, `07_create_global_views.sql`, and `09_create_global_function.sql`.

The existing `BOOKING_VERTICAL_VIEW` and `BOOKING_HORIZONTAL_VIEW` definitions were not present in the current deployment files, documentation, or reachable Git history. They were restored from the definitions in the user-provided task. At Sites 1 and 2, the vertical view reads Site 3 fragments through `SITE3_LINK`; at Site 3 it joins local fragments. The horizontal view uses `SITE_NAME` output column `site_name` and includes all three sites with `UNION ALL`.

The Site 3 `InsertBooking` already inserts both vertical fragments under a savepoint and rolls back both inserts on failure, so its existing implementation was retained. Existing Site 3 update/delete procedures also maintain both fragments and use a savepoint for their multi-table operation.

## Dependencies and execution order

Connect as the existing `HOTEL_DDB` user at the corresponding site. The schema/user setup in `database/sql/common/00_create_schema.sql` is a prerequisite and is intentionally not copied here because it requires administrative setup and a schema password.

Each consolidated file is ordered as follows:

1. Create the site's physical tables (skip this section when the tables already exist).
2. Create the two private Database Links. SQL*Plus prompts for host, port, service name, and password; password input uses `HIDE`. No real credentials are included in these files.
3. Create the eight stored procedures and local `CalculateTotalRevenue` function.
4. Create `BOOKING_VERTICAL_VIEW`.
5. Create `HOTEL_GLOBAL`, `BOOKING_GLOBAL`, and `STAY_DETAILS_GLOBAL`.
6. Create `BOOKING_HORIZONTAL_VIEW`.
7. Create `CalculateGlobalRevenue`, which depends on the global views.
8. Create the local `BOOKING_AUDIT` table and booking triggers from `database/sql/siteN/12_create_audit_triggers.sql`. The schema needs `CREATE TRIGGER`; see the audit guide for upgrading an existing user. Run this section once, after data import for a new installation.

For an existing database, deploy only `12_create_audit_triggers.sql`; do not rerun the consolidated file. Each consolidated audit section is an exact copy of that site's deployment script.

The link definitions require `CREATE DATABASE LINK` and reachable remote Oracle services. The link account is `HOTEL_DDB`, matching the existing project scripts. Configure the six links across the three sites before expecting cross-site views to return data.

## Verification and limitations

The SQL was checked statically against the source DDL, procedure/function definitions, database-link names, view dependencies, columns, and task references. Demo-only anonymous blocks, sample booking IDs, standalone calls, and test DML were not copied. DML inside procedure definitions remains because it is the implementation of those procedures.

Oracle compilation and runtime behavior were not verified here. The historical dataset row counts in the task and project docs are reference figures, not results from this consolidation.
