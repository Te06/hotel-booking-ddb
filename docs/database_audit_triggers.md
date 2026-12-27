# Booking audit triggers

## Scope and objects

The booking tables have four local row triggers. Every INSERT, UPDATE (including
an update that assigns the existing value), or DELETE creates one history row per
affected physical row. No trigger accesses a remote site.

| Site | Physical table | Trigger |
| --- | --- | --- |
| 1 | BOOKING_1 | TRG_BOOKING_1_AUDIT |
| 2 | BOOKING_2 | TRG_BOOKING_2_AUDIT |
| 3 | BOOKING_3A | TRG_BOOKING_3A_AUDIT |
| 3 | BOOKING_3B | TRG_BOOKING_3B_AUDIT |

Each site has its own `BOOKING_AUDIT` table. It records an identity key, site,
fragment, operation, `SYSTIMESTAMP`, Oracle `SESSION_USER`, and typed old/new
values for all nine logical BOOKING attributes, including booking_id. INSERT
has no OLD image; DELETE has no NEW image. Site 3 snapshots contain only the
columns physically present in the triggering fragment; other fields are NULL.
A normal Site 3 InsertBooking/UpdateBooking/DeleteBooking call affects both
fragments and therefore produces two audit rows, not one logical booking event.
The timestamp and identity are not a distributed ordering or transaction ID.

Audit inserts participate in the caller's transaction. COMMIT persists both data
and history; full or savepoint ROLLBACK undoes both. There is no internal COMMIT,
autonomous transaction, or swallowed audit error. A failed audit insert fails the
associated DML statement. The existing Site 3 procedures roll back both fragments
and their audit rows if the second fragment fails. No foreign key links history
to a booking, so history survives a committed booking deletion.

This adds three audit tables to the ten business tables. The existing 24
procedures and six functions remain unchanged. HOTEL and STAY_DETAILS are not
audited. The audit table is application history, not tamper-proof security
logging: the schema owner can modify it. Identity values can have gaps after
rollback. Existing records are not backfilled. Audit storage grows with writes.

## Deployment

Use a dedicated deployment session with no pending work: Oracle DDL implicitly
commits. New schemas receive CREATE TRIGGER through
`database/sql/common/00_create_schema.sql`. For an existing schema, an
administrator grants the missing privilege inside the correct PDB:

```sql
GRANT CREATE TRIGGER TO HOTEL_DDB;
```

Connect as HOTEL_DDB at each site's local Oracle database and run that site's
`database/sql/siteN/12_create_audit_triggers.sql` once, after business tables
exist (and after initial import for a fresh installation). Existing databases
need only this new script; do not recreate the user, tables, or dataset. It
creates BOOKING_AUDIT, creates the local triggers, and asserts valid compilation.
Existing BOOKING_AUDIT causes an error rather than deleting history. If a
deployment fails partway through, inspect USER_ERRORS and the existing objects
before resuming the necessary statements; DDL cannot be rolled back as a unit.
The matching `report_sql/siteN.sql` contains the same definitions for reporting
and fresh installations.

## Verification and classroom demo

In a fresh SQL Developer session, run the matching
`database/sql/siteN/13_verify_audit_triggers.sql` with F5 (or SQL*Plus). These are
manual integration scripts that write temporary fixtures; they are not run by
the offline test suite. They assert:

- Enabled/valid triggers and unused fixture IDs in business tables and history.
- Insert metadata, absent OLD image, and initial price.
- Update before/after price, cancellation, and arrival year.
- Failed constraint updates leave neither changed data nor audit rows, including
  rollback of Site 3's first fragment when its second fragment fails.
- Deletion retains old values, and rollback restores data and removes delete logs.
- Final rollback removes all fixture data and restores the audit baseline.
- Site 3 preserves NULL country, audits transitions to/from NULL, and does not
  invent values for columns absent from a vertical fragment.

The scripts expect HOTEL.hotel_id = 1 and the existing local CRUD procedures.
Fixture IDs are 900002001, 900002002, and 900002003 at Sites 1, 2, and 3. If any
fixture ID already exists, verification stops without adopting or deleting it.
Successful and failed test transactions roll back; identity sequences may advance.

For a step-by-step Site 2 classroom demonstration, use a fresh session, check that
900002002 is unused, set a savepoint, and call InsertBooking, UpdateBooking, then
DeleteBooking. Between calls, inspect:

```sql
SELECT audit_id, fragment_name, operation, changed_at, changed_by,
       old_booking_id, new_booking_id, old_adr, new_adr,
       old_is_canceled, new_is_canceled
FROM BOOKING_AUDIT
WHERE old_booking_id = 900002002 OR new_booking_id = 900002002
ORDER BY audit_id;
```

Finish with ROLLBACK TO the initial savepoint. Use the supplied verification
script for complete calls and collision checks. Inspect audit rows before its
final rollback if demonstrating interactively.

## UI compatibility and validation status

The current UI deliberately refuses demo writes when a business table has an
enabled trigger (`ui/procedures.py`, `verify_write_tables`). This guard remains
in place. After deploying these triggers, use SQL Developer for write demos;
read-only inspection and queries can still be used. Supporting these triggers
in web write demos requires a separately reviewed trigger-verification change.

No live Oracle deployment, compilation, fixture writes, or commit verification
was performed while adding these scripts. Offline regression tests do not prove
Oracle trigger compilation or runtime behavior. Run the manual integration
scripts on each site's Oracle instance before claiming live acceptance.
