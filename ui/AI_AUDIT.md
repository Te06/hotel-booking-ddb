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
- The revenue gate requires a valid standalone zero-argument NUMBER function
  and a source hash from a reviewed official implementation. Invocation
  checks the source, argument metadata and status again. The approved
  source hash is unset pending handover.
- Preview limits apply only after execution. Live comparisons use the
  core's complete bag-equivalence check before reporting a successful pair.
- The accepted regression suite uses mocks, temporary fixtures and disposable
  loopback servers. Oracle integration tests were inspected separately.
- FT08 and the database handover are read in place. Private evidence, local
  configuration, caches, Python environments and test output are excluded.
