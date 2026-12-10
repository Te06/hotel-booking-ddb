# Implementation audit

## Integration boundaries

- The core planner produces the logical trees, physical tasks and result trees.
  The UI renders their nodes, properties and child order. Each physical task
  passes the core allowlist validator. The receiving executor validates again.
- Connection checks use the validated configured endpoints. The UI reports
  site IDs and sanitized failure categories. It does not log or display
  endpoint details, Oracle credentials or bound values.
- Only explicit button actions initiate Oracle or peer traffic. Oracle
  catalog and verification actions use fixed statements in read-only
  transactions. Object names come from reviewed metadata and fixed allowlists.
- The revenue gate requires valid `CalculateGlobalRevenue` with one
  `P_HOTEL_ID IN NUMBER` argument and a NUMBER return. The function and
  two view definitions must match hashes pinned from the reviewed PR #20
  scripts. Repository and catalog SQL use the same token normalization.
  The gate also checks local view dependencies and base tables through
  the expected links. It repeats all checks inside the read-only invocation
  transaction and binds only hotel ID 1 or 2.
  Oracle documents the catalog fields in [ALL_ARGUMENTS](https://docs.oracle.com/en/database/oracle/oracle-database/21/refrn/ALL_ARGUMENTS.html)
  and [ALL_VIEWS](https://docs.oracle.com/en/database/oracle/oracle-database/21/refrn/ALL_VIEWS.html).
- The upstream function uses static SELECT, joins booking and stay
  details, and excludes cancellations. Reviewed view definitions select
  physical tables and use UNION ALL, including the Site 3 booking
  reconstruction join. The function and those views contain no DML,
  dynamic SQL, or autonomous transactions. The two reviewed views are
  site-specific. CRUD verification includes DML even when rolled back.
  It was inspected without execution. The global verification script
  compares the same aggregate for each hotel and ends with a rollback.
- Preview limits apply only after execution. Live comparisons use the
  core's complete bag-equivalence check before reporting a successful pair.
- The accepted regression suite uses mocks, temporary fixtures and disposable
  loopback servers. Oracle integration tests were inspected separately.
- FT08 and the database handover are read in place. Private evidence, local
  configuration, caches, Python environments and test output are excluded.
