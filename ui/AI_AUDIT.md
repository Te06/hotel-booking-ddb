# Implementation audit

## Integration boundaries

- The core planner produces the logical trees, physical tasks and result trees.
  The UI renders their nodes, properties and child order. Each physical task
  passes the core allowlist validator. The receiving executor validates again.
- Connection checks use the validated configured endpoints. The UI reports
  site IDs and sanitized failure categories. Endpoint details and Oracle
  credentials stay private. Physical plans show values only for bundled
  sample queries. Custom query binds appear by name.
- Only explicit button actions initiate Oracle or peer traffic. Oracle
  catalog and verification actions use fixed statements in read-only
  transactions. Object names come from reviewed metadata and fixed allowlists.
- The revenue gate requires either official function with one
  `P_HOTEL_ID IN NUMBER` argument and a NUMBER return. Both function
  definitions and the global views must match hashes pinned from reviewed PR #20
  scripts. Repository and catalog SQL use the same token normalization.
  The gate also checks local view dependencies and base tables through
  the expected links. It repeats all checks inside the read-only invocation
  transaction and binds only hotel ID 1 or 2.
  Oracle documents the catalog fields in [ALL_ARGUMENTS](https://docs.oracle.com/en/database/oracle/oracle-database/21/refrn/ALL_ARGUMENTS.html)
  and [ALL_VIEWS](https://docs.oracle.com/en/database/oracle/oracle-database/21/refrn/ALL_VIEWS.html).
- Both upstream functions use static SELECT, join booking and stay
  details, and exclude cancellations. Reviewed view definitions select
  physical tables and use UNION ALL, including the Site 3 booking
  reconstruction join. The function and those views contain no DML,
  dynamic SQL, or autonomous transactions. The two reviewed views are
  site-specific. CRUD verification includes DML even when rolled back.
  It was inspected without execution. The global verification script
  compares the same aggregate for each hotel and ends with a rollback.
- Procedure calls use fixed named binds and verify catalog signature,
  source and validity. Read calls consume the reference cursor inside
  their read-only session. Writes use a Streamlit-session-owned connection,
  a local site-wide writer lease, disabled autocommit and a 120-second deadline.
  Commit uses the original connection. The driver exposes the transaction
  and timeout properties through its connection API. [python-oracledb connection reference](https://python-oracledb.readthedocs.io/en/v26.2.0/api_manual/connection.html)
- The local SQLite journal stores intent before procedure execution and
  persists expected row fingerprints before Oracle commit. Row locks,
  pinned source, a generated booking marker and actual Oracle identity
  protect targeted records. ID allocations are disjoint and insertion
  checks all physical booking and stay tables using approved private links.
  Uncertainty remains blocked unless a read-only observation can safely
  reconcile the expected state. Cleanup has explicit target confirmation
  and verifies absence after committing the reviewed deletion procedure.
- The uniqueness check assumes operators and other UI hosts respect the
  documented site reservations. The accepted schema has no global uniqueness
  constraint that can prevent an independent external writer from racing the
  check. The UI blocks unavailable link checks and assumes no manual edits to
  its private journal. Automated write tests use mock Oracle sessions.
- Site 3 key verification and physical execution cannot share an Oracle
  snapshot via the accepted coordinator and peer task contract. The UI
  leaves key-dependent vertical elimination disabled.
- Preview limits apply only after execution. Live comparisons use the
  core's complete bag-equivalence check before reporting a successful pair.
- The accepted regression suite uses mocks, temporary fixtures and disposable
  loopback servers. Oracle integration tests were inspected separately.
- FT08 and the database handover are read in place. Private evidence, local
  configuration, caches, Python environments and test output are excluded.
