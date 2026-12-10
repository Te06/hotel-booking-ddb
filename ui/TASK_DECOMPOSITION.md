# Task decomposition

| Phase | Implementation |
| --- | --- |
| UI.1 | Audit protected paths and isolate runtime configuration |
| UI.2 | Topology, roles, coordinator and metadata |
| UI.3 | Core planning adapter and sample SQL |
| UI.4 | Interactive ordered tree views |
| UI.5 | Physical tasks and assembly views |
| UI.6 | Schema, fragments, Oracle inspection and revenue gate |
| UI.7 | PING/PONG and real coordinator runs |
| UI.8 | Live bag comparisons and FT08 evidence |
| UI.9 | UI and core regressions, integrity and safety checks |
| UI.10 | Demo instructions and Git handover |

The final report records actual verification and delivery status.

| Refinement | Implementation |
| --- | --- |
| FIX.01 and FIX.10 | Separate analysis and execution, synchronize SQL samples and clear stale state |
| FIX.02 and FIX.03 | Compare planner structures and runtime metrics, with complete result-bag checks |
| FIX.04 | Show each fragmentation strategy, ERD, allocation and count provenance |
| FIX.05 and FIX.06 | Diagnose Oracle availability and gate both reviewed functions |
| FIX.07 | Bind reviewed read procedures and isolate rollback-only CRUD demonstrations |
| FIX.08 and FIX.09 | Format timing units and report progress per execution step |

Vertical reconstruction remains active. The accepted execution interfaces
have no way to pass an authoritative Site 3 key-verification snapshot.

| Persistent CRUD refinement | Implementation |
| --- | --- |
| Procedure lifecycle | Keep Run Procedure and Commit on one session-owned Oracle connection with expiry and rollback |
| Demo ownership | Partition the reserved range by site, check all fragments for collisions and verify a record's provenance |
| Durable tracking | Journal pending and committing states in ignored local SQLite with a site writer lock |
| Recovery and cleanup | Reconcile interrupted commits by observation and remove only exact verified targets |
| Cross-site reads | Distinguish source browsing, local procedure scope, global relations and Oracle global views |
| Acceptance | Exercise writes with mocks, run core regressions and audit the protected baseline |
