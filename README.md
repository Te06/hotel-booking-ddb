
# Distributed Database Query Engine Service for Hotel Booking

## Project Overview

A peer-to-peer distributed database query engine for hotel booking data,
implemented using Python and Oracle Database.

The system supports distributed query decomposition, localization,
optimization, fragmentation reduction, and query execution across
three physical database sites.

## Technology Stack

- Python 3.11.9
- Oracle Database 21c
- python-oracledb
- SQLGlot
- Rich
- Pytest
- TCP/IP peer-to-peer communication
- Git and GitHub

## Team Responsibilities

| Member | Site | Responsibility |
|---|---|---|
| Thach | Site 1 | Query Engine and Query Optimization |
| Quan | Site 2 | Oracle Database and Data Fragmentation |
| Nguyen | Site 3 | Networking, Distributed Execution, and CLI |

## Project Structure

    hotel-booking-ddb/
    ├── src/
    │   ├── query_engine/
    │   ├── network/
    │   ├── execution/
    │   ├── db_connector/
    │   └── cli/
    ├── database/
    ├── config/
    ├── tests/
    ├── docs/
    ├── requirements.txt
    └── README.md

## Development Setup

Create a virtual environment:

    py -3.11 -m venv .venv

Activate the virtual environment:

    .\.venv\Scripts\Activate.ps1

Install dependencies:

    python -m pip install -r requirements.txt

Run unit tests:

    python -m pytest tests/ -q

## Technical Contracts

- docs/query_tree_contract.md
- docs/execution_plan_contract.md

## Development Rules

- Do not commit database passwords or credentials.
- Do not commit virtual environments.
- Do not modify another member's module without coordination.
- Keep shared technical contracts consistent.
- Use separate development branches.
- Merge changes only after successful testing and review.

## Project Status

Under active development.

The initial query engine metadata, query tree structures,
and execution plan structures have been implemented.

Local Oracle connection and query execution are implemented. Live project
database integration and distributed execution remain pending.

## Peer Communication (N3.4 / N3.5)

Copy `config/sites.example.json` to `config/sites.local.json` on each site.
Set `current_site` to 1, 2 or 3 and configure all three VPN IPv4 addresses
and listening ports. The local configuration is ignored by Git. Keep the
connection timeout, read timeout and maximum message size appropriate for
the network (example defaults: 10 seconds, 120 seconds and 64 MiB).
Use the repository root as the working directory.

Start the server (Ctrl+C shuts it down and closes active connections):

```powershell
.\.venv\Scripts\python.exe -m src.network.peer_server --config config/sites.local.json
```

From Site 3, send PING to Site 1 and Site 2:

```powershell
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 1
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 2
```

Run a server on every site; each site can also initiate requests. Outgoing
connections bind to the configured local IP. Incoming connections must have
a configured peer IP, and each request's sender must match that IP.
This is IP allowlisting for the controlled private network, not cryptographic
peer authentication. No database credentials are needed for PING.

The server supports multiple framed requests per connection and concurrent
connections. Invalid framing, invalid envelopes, sender/IP mismatches and
read timeouts close that connection; malformed requests cannot be used to
construct a validated error response. Valid EXECUTE_SQL requests return
ERROR with `payload.error_code = NOT_IMPLEMENTED`; SQL is never executed.

`PeerClient.ping(target_site)` and `PeerClient.request(envelope)` return
`{"response": ..., "metrics": ...}`. Metrics include actual bytes sent and
received (including the four-byte header), total bytes and elapsed request
time in milliseconds. `PeerCommunicationError.metrics` preserves partial
traffic on network/protocol failure. Connect timeouts and read/write socket
timeouts are separate; socket timeouts apply to individual socket operations.
Server `metrics` retains the most recent 1000 request observations for
diagnostics. Use client metrics for coordinator totals; adding server totals
would double-count traffic. `PeerServer.start()` / `close()` or its context
manager provide managed startup and graceful shutdown.

Automated integration tests use loopback and dynamically allocated ports:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_peer_communication.py -v
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

Physical three-site PING/PONG over Radmin VPN (N3.6) is deferred to Phase N8.
Live Oracle integration and distributed SQL execution remain pending.

## N3.6: Physical Three-site Test Guide

Status: PREPARED, physical PING/PONG results PENDING. Loopback tests are not
evidence of physical VPN integration. This guide does not require Oracle.

### Isolated checkout for Thach and Quan

Run in your existing repository. This creates a detached worktree without
switching your development branch or changing its uncommitted files. Use an
unused destination directory. Both teammates run the same commands on their
own computer:

```powershell
Set-Location E:\project\hotel-booking-ddb
git fetch origin
git worktree add --detach ..\hotel-booking-ddb-n36 origin/feat/execution
Set-Location ..\hotel-booking-ddb-n36
git rev-parse HEAD
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

The current local verification uses Python 3.13.15. `py -3` selects your
installed Python 3; record its version and resolve any installation failure
before physical testing. The new worktree has its own ignored `.venv` and
local configuration; those files are not shared with your development tree.
Do not copy credentials or database configuration for this test.

### Configure each computer

In the test worktree set `$siteId = 1` for Thach, `2` for Quan, or `3` for
Nguyen, then run the common configuration block below. Nguyen may instead
use the existing Site 3 configuration in the original checkout.

| Computer | current_site | Local bind address |
|---|---|---|
| Thach | 1 | 26.190.201.25:9001 |
| Quan | 2 | 26.171.222.139:9002 |
| Nguyen | 3 | 26.52.9.107:9003 |

```powershell
$siteId = 1 # Thach: 1; Quan: 2; Nguyen: 3
$peerSettings = Get-Content config/sites.example.json -Raw | ConvertFrom-Json
$peerSettings.current_site = $siteId
$peerSettings.sites.'1'.host = '26.190.201.25'
$peerSettings.sites.'1'.port = 9001
$peerSettings.sites.'2'.host = '26.171.222.139'
$peerSettings.sites.'2'.port = 9002
$peerSettings.sites.'3'.host = '26.52.9.107'
$peerSettings.sites.'3'.port = 9003
$peerSettings | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 config/sites.local.json
git check-ignore .venv/Scripts/python.exe config/sites.local.json
```

Keep `protocol_version = "1.0"`, connection timeout 10 s, read timeout 120 s,
and `max_message_bytes = 67108864` from the example. Radmin must be connected,
the local configured IP must be assigned to this computer, and the existing
VPN-scoped inbound firewall rule must allow its configured port. Stop any
older Peer Server on that port before starting this version. On Windows the
server now binds exclusively; it deliberately refuses a second listener.

### Start all three servers and test all six directions

Each computer runs this in one PowerShell terminal in its configured checkout:

```powershell
.\.venv\Scripts\python.exe -m src.network.peer_server --config config/sites.local.json
```

Keep the server running. In a second terminal in the **same checkout**, run
the two commands assigned to your site. `.log` files are ignored by Git.

```powershell
# Thach / Site 1
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 2 | Tee-Object n36-1-to-2.log
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 3 | Tee-Object n36-1-to-3.log

# Quan / Site 2
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 1 | Tee-Object n36-2-to-1.log
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 3 | Tee-Object n36-2-to-3.log

# Nguyen / Site 3
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 1 | Tee-Object n36-3-to-1.log
.\.venv\Scripts\python.exe -m src.network.peer_client --config config/sites.local.json --target 2 | Tee-Object n36-3-to-2.log
```

After each command record `$LASTEXITCODE` (0 for successful PONG, 1 on failure).
Do not mark a failed or missing response as a successful empty result. Network
failures emit JSON with `status = ERROR`, an error and measured partial metrics.
Configuration errors exit nonzero with a diagnostic and may have no metrics.

### Evidence checklist

- Record commit (`git rev-parse HEAD`), Python version, computer, local site,
  local IP, peer IP/port and test timestamp with timezone on all three machines.
- Check `response.message_type = PONG`, protocol 1.0, nonempty request ID,
  `response.sender_site = destination`, `response.target_site = source`,
  and exit code 0. The client validates request ID correlation internally.
- Copy `metrics.network_bytes_sent`, `network_bytes_received`,
  `total_network_bytes` and `execution_time_ms` from the actual client JSON.
  Time is application round-trip time including connect, send, read and validation.
  Bytes include framing and exclude TCP/VPN overhead. Do not add server metrics.
- Retain the six logs and record errors verbatim. Use distinct filenames for
  retries; record successful retries as new attempts rather than replacing failures.
- Once all six directions have physical evidence on the same reviewed revision,
  stop each server with Ctrl+C and check that it exits cleanly before restart.

| Physical direction | Actual status | Sent bytes | Received bytes | Total bytes | Time ms | Evidence / timestamp |
|---|---|---|---|---|---|---|
| 1 -> 2 | PENDING | - | - | - | - | - |
| 1 -> 3 | PENDING | - | - | - | - | - |
| 2 -> 1 | PENDING | - | - | - | - | - |
| 2 -> 3 | PENDING | - | - | - | - | - |
| 3 -> 1 | PENDING | - | - | - | - | - |
| 3 -> 2 | PENDING | - | - | - | - | - |

Limits: peer identity relies on private-network source IP, without encryption
or cryptographic authentication. At most 64 active connections are admitted;
excess connections are closed, and socket timeouts apply per operation.
Duplicate JSON keys and nonfinite numbers are rejected. No SQL is executed.
Only mark N3.6 PASS after the actual three-computer checklist is completed.

## N4: Oracle Connection and Local SELECT Execution

The connector, local executor, SQL validator and candidate result codec have
automated tests independent of Oracle. Live project integration is PENDING:
Site 3's listener accepts TCP on localhost:1521, but no project credentials
or official Hotel Booking schema have been supplied. The existing laboratory
schema NGUYEN is not assumed to be the project schema and is not accessed.
Physical P2P integration is deferred to N8; N4 does not depend on other peers.

### Configuration and safe connection smoke test

`config/sites.example.json` adds an optional `oracle` object **inside each
site**. Existing Network Module settings and interfaces are unchanged; PING
does not need Oracle settings or credentials. Copy only the relevant optional
object to an existing local file rather than overwriting your network settings.
The local Site 3 object has been prepared with localhost, 1521 and xepdb1;
no database username or password has been written to disk.

| Setting | Meaning |
|---|---|
| `host`, `port`, `service_name` | Oracle host, listener port, PDB service |
| `username_env` | Name of the environment variable containing the project user |
| `password_env` | Name of the environment variable containing the password |
| `connection_timeout_seconds` | TCP connect timeout; default 10 seconds, no retries |
| `call_timeout_ms` | Timeout per database round trip; default 120000 ms |

The example uses `DDB_ORACLE_SITE_1_USER` / `DDB_ORACLE_SITE_1_PASSWORD`, and
equivalent Site 2 and Site 3 variable names. Only variables named in the
**current site's** configuration are read. `username` may replace
`username_env` in ignored local configuration; configuring both is rejected.
Plaintext `password` in JSON, SYS/SYSTEM and privileged login syntax are
rejected. Unknown Oracle configuration fields are rejected to catch typos.
The xepdb1 example is based on Site 3; other sites must use their actual service.

After Quan confirms the official local project account and physical tables,
set the appropriate variables in the same terminal. For Site 3, this prompts
without putting the password in command history:

```powershell
$env:DDB_ORACLE_SITE_3_USER = Read-Host 'Confirmed project database username'
$projectSecret = Read-Host 'Project database password' -AsSecureString
$env:DDB_ORACLE_SITE_3_PASSWORD = [System.Net.NetworkCredential]::new('', $projectSecret).Password
.\.venv\Scripts\python.exe -m src.db_connector.oracle_connector --config config/sites.local.json
Remove-Item Env:DDB_ORACLE_SITE_3_PASSWORD
Remove-Variable projectSecret
```

Use the Site 1 or 2 environment names on those computers. Environment values
must be available to each process that needs them; `.env` is not auto-loaded.
The smoke command runs only `SELECT 1 FROM dual` and closes all resources.
It outputs sanitized JSON and exits 0 on success, 1 on configuration or
connection failure. Without credentials it reports `DB_CONFIG_ERROR` without
attempting a login. Do not log config objects, environment variables, DSNs
with credentials, or raw driver exceptions.

`OracleConnector(config).connection()` owns a fresh connection for a `with`
block. The driver builds the service DSN from `ConnectParams`, uses Thin Mode
by default (no Oracle Client initialization), disables autocommit and applies
the call timeout. `health_check()` returns True on success or raises a sanitized
`OracleError`. No pooling, users, grants, schema DDL or data writes are added.

### Local executor and SQL safety

`LocalQueryExecutor(connector, batch_size=1000).execute(task)` consumes the
existing task dictionary from `create_sql_task`. Alternatively,
`execute_local_task(task, config_path)` loads configuration and credentials.
Invalid configuration raises `OracleConfigError`. If a task lacks a nonempty
task ID, execution raises `TaskValidationError`; it does not invent a request
identity. Other task failures return the agreed failed-task envelope with
`task_id`, local `site_id`, `status=ERROR`, `error_code`, `error_message`.

Validation runs before opening a database connection. Physical allocations
are read from the existing Query Engine metadata without changing that module:

- Site 1: HOTEL, BOOKING_1, STAY_DETAILS_1.
- Site 2: HOTEL, BOOKING_2, STAY_DETAILS_2.
- Site 3: HOTEL, BOOKING_3A, BOOKING_3B, STAY_DETAILS_3.

SQLGlot parses Oracle SQL with errors enabled. A fail-closed AST allowlist
permits one SELECT with projection/aliases, predicates with comparisons,
AND/OR/NOT, parentheses, IS NULL, literal/bind IN lists and INNER equijoins.
JOIN equality conditions may be parenthesized or combined with AND. The task's
declared fragments must equal the set of referenced physical tables. Table
references are qualified to the authenticated project schema in canonical SQL;
only that validated canonical SQL is executed. Bind values are passed separately
to Oracle, with placeholder names required to match parameter dictionary keys.

The validator rejects DML/DDL/PLSQL, multiple statements, SELECT INTO/FOR UPDATE,
database links, other schemas, logical BOOKING_3, sequences, hints, functions,
scalar/predicate subqueries, CTEs, set operations, aggregates, sorting and unsupported joins.
Derived SELECTs in FROM/JOIN are supported for the official planner's nested
projections, selections and joins. The same AST and physical-table checks
apply recursively; this does not permit arbitrary subquery constructs.
This intentionally matches a limited project SELECT scope, not all Oracle SQL.
Comments are parsed and removed from executable SQL; quoted strings remain data.

Each task uses a new connection and `SET TRANSACTION READ ONLY` as its first
statement. `fetch_decimals=True` avoids fetching Oracle NUMBER through binary
float. Column names/order are checked against `output_columns`; unquoted Oracle
uppercase names may match task spelling case-insensitively, while mixed-case
quoted aliases must match exactly. Returned names preserve task spelling.
All rows are fetched in batches until EOF; duplicates and NULL are preserved,
including empty results with known columns. `row_count` uses actual fetched
rows, not cursor rowcount. Success timing includes validation, connect, execute,
fetch, conversion and cleanup; local work adds no P2P network traffic metrics.

Every owned cursor and connection receives a close attempt on all exit paths.
Cleanup failure converts an otherwise successful task into ERROR; if execution
and cleanup both fail, the original execution error takes precedence. Driver
messages, SQL text and connection details are not included in task errors.

### Result codec and contract gap before N5

The shared result contract specifies lossless serialization but does **not**
yet define its encoding, and does not enumerate error codes. No shared contract
has been edited. The following are local implementation choices requiring team
agreement before remote SQL or result aggregation is enabled:

- Successful result envelope remains exactly: task_id, site_id, status, columns,
  rows, row_count, execution_time_ms. Failed results use the agreed error fields.
- `result_serialization.encode_result` converts Decimal/date/datetime cells
  into `{"$ddb_type":"decimal/v1","value":"123.4500"}` or corresponding
  `date/v1` / `datetime/v1` objects. `decode_result` restores Python values.
  Decimal sign, digits and exponent are preserved without float conversion.
  Native JSON null, integers, finite floats, booleans and Unicode stay native.
  Arbitrary dictionary/list cells, LOBs, bytes and nonfinite numbers are rejected.
- The local executor returns this JSON-safe representation. The codec is tested
  through existing framing and protocol helpers; it is **not connected to the
  Peer Server**. EXECUTE_SQL still returns NOT_IMPLEMENTED until N5.
- Local error strings: INVALID_TASK, TASK_SITE_MISMATCH, SQL_NOT_AUTHORIZED,
  SQL_SYNTAX_ERROR, COLUMN_MISMATCH, SERIALIZATION_ERROR, DB_CONFIG_ERROR,
  DB_CONNECTION_ERROR, DB_AUTHENTICATION_ERROR, DB_SERVICE_ERROR, DB_TIMEOUT,
  DB_TABLE_NOT_FOUND, DB_BIND_ERROR, DB_EXECUTION_ERROR, RESOURCE_CLEANUP_ERROR.
  DB_CONFIG_ERROR belongs to the smoke CLI; programmatic config errors raise
  OracleConfigError. These are implementation vocabulary, not an agreed new enum.

DATE and plain TIMESTAMP values are supported through Python datetime/date.
To avoid silently losing precision, TIMESTAMP metadata must identify precision
and scale no greater than six; unknown precision, nanosecond timestamps and
Oracle timezone/local-timezone timestamps fail with SERIALIZATION_ERROR.
Their full Oracle semantics require a separately agreed conversion strategy.

Remaining security boundaries: the parser is not a complete Oracle security
sandbox. Quan must supply a dedicated least-privilege account and confirm the
allowlisted names are local base tables, not synonyms/views redirecting access.
No grants are created or verified by mocked tests. In-memory results may exhaust
memory for very large data; there is no silent row cap, disk spill or streaming
protocol in N4. Socket/call timeouts are per operation, not a total task deadline.

Driver references: [cursor execution and fetch_decimals](https://python-oracledb.readthedocs.io/en/stable/api_manual/cursor.html),
[connection parameters](https://python-oracledb.readthedocs.io/en/stable/api_manual/connect_params.html).

### Automated versus live verification

Default suite (fake Oracle driver; no live Oracle credentials required):

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
git diff --check
```

Real integration tests are separate in `integration_tests/test_oracle_live.py`.
Only run after the official project schema and its environment credentials are
configured. They check DUAL health, local base-table presence, empty SELECTs
with binds, a small ADR sample and local JOINs (vertical reconstruction on Site 3).
They do not create tables or alter data. Missing configuration is an error,
not a skipped/pass result. Optionally set `DDB_ORACLE_CONFIG` to an explicit
project site configuration path before this command:

```powershell
.\.venv\Scripts\python.exe -m pytest integration_tests/test_oracle_live.py -v
```

Live Oracle tests are pending, not represented by the mocked test results.
N5 may build on the local interfaces after codec/error vocabulary agreement;
end-to-end database integration still depends on Quan's official schema,
initialization scripts, physical tables and least-privilege project credentials.


## Query Engine Documentation

- [Query Engine Design](docs/query_engine_design.md)
- [Query Engine Integration Guide](docs/query_engine_integration.md)
- [Query Processing Pipeline](docs/query_processing_pipeline.mmd)
- [Demonstration Queries](docs/demo_queries.sql)

## Query Planning Demonstration

Run the planning demonstration:

    python -m scripts.run_demo --site 1

Run from alternative coordinating sites:

    python -m scripts.run_demo --site 2
    python -m scripts.run_demo --site 3

Simulate verified vertical fragmentation integrity:

    python -m scripts.run_demo --site 1 --verified-vertical-keys

The demonstration evaluates execution plan structures.
It does not execute Oracle queries or measure network
traffic.

## Regression Testing

    python -m pytest tests/ -q

Recorded regression result on 2026-12-07:
570 passing tests on upstream main before the N4 implementation.

## N4 Main Integration and Proposed Contract 1.1 Review

Review target: fetched `origin/main` at `90054315b3abdecc0a791c1dca6832802fde56b1`.
The existing N4 checkpoint is `2cdf907`; main was merged as `d13c052`.
README was the only conflict: both the N4 material and upstream Query Engine
documentation/demo instructions were retained. No Query Engine or Database
source was edited for this integration. Official shared contracts were not changed.

Revision 1.1 is still **PROPOSED**. The main-branch result contract still has
six sections and leaves lossless encoding and error vocabulary unspecified.
This review is not approval of the proposal or evidence of live Oracle success.

### Verified Oracle handling and independent fixes

- Installed driver: python-oracledb 26.2.0, Thin Mode. The installed execute
  signature supports statement-scoped `fetch_decimals=True`; LocalQueryExecutor
  supplies it. The versioned driver's `_create_fetch_var` selects Decimal for
  **all NUMBER columns**, including integral NUMBER, when this flag is true.
  No output handler or application float conversion is installed. Ints supplied
  by tests remain ints; that does not prove Oracle integer columns return int.
- NUMBER(10,2) is Quan's ADR design. Decimal strings use `str(value)`, retaining
  precision, exponent, sign and trailing zeros present in the fetched Decimal.
  Oracle NUMBER does not store original textual leading/trailing zeros; the
  codec cannot recreate zeros already lost by storage/driver conversion.
  Do not promise that inserting 125.7500 yields Decimal('125.7500').
- DATE is fetched as datetime with hours/minutes/seconds retained. Plain
  TIMESTAMP is accepted only with supported metadata precision/scale <= 6.
  Unknown precision, >6 digits and Oracle TZ/LTZ types are rejected. Python
  aware datetime codec values retain UTC offsets; naive values stay naive.
  This codec property is separate from unverified Oracle TZ driver behavior.
- Fixed a confirmed planner integration bug: single-site planner SQL uses
  nested derived SELECTs; the previous N4 validator rejected them. It now
  accepts only FROM/JOIN derived SELECTs and checks every nested AST/base table.
- Fixed decoder acceptance of Decimal underscores/whitespace and silent
  truncation of datetime fractions beyond six digits. Calendar and time text
  now use bounded ISO forms before the standard constructors. Existing wire
  tags, public return types and application error vocabulary remain unchanged.
- Added an Oracle metadata type allowlist before fetching result rows so that
  unsupported database types cannot pass merely because their Python values
  happen to be strings, numbers or NULL. NUMBER, BINARY_FLOAT/BINARY_DOUBLE,
  VARCHAR/NVARCHAR/CHAR/NCHAR, DATE and supported plain TIMESTAMP are admitted.

Sources: [driver 26.2.0 fetch-variable implementation](https://raw.githubusercontent.com/oracle/python-oracledb/v26.2.0/src/oracledb/impl/base/cursor.pyx),
[driver type mapping](https://python-oracledb.readthedocs.io/en/stable/user_guide/sql_execution.html),
[Oracle NUMBER storage](https://docs.oracle.com/en/database/oracle/oracle-database/21/cncpt/database-concepts.pdf).

### Actual error vocabulary versus proposal

`oracle_connector.database_error`, `local_executor.execute`,
`sql_safety.validate_local_task` and the smoke CLI currently define the local
codes below. Only NOT_IMPLEMENTED is currently emitted by PeerServer as an
application error. ProtocolError and PeerCommunicationError are exception
classes, not existing PROTOCOL_ERROR or NETWORK_ERROR wire codes.

| Existing code/behavior | Proposed counterpart | Meaning and compatibility | Recommended action after agreement |
|---|---|---|---|
| INVALID_TASK | INVALID_TASK | Same task-structure failure | Retain |
| TASK_SITE_MISMATCH | INVALID_TASK | Task belongs to another site; narrower local code | Keep locally; map at wire boundary |
| DB_CONFIG_ERROR | Missing | Smoke CLI config/credential failure; programmatic config raises OracleConfigError | Add canonical code |
| DB_CONNECTION_ERROR | DB_CONNECTION_ERROR | Same connection failure | Retain |
| DB_AUTHENTICATION_ERROR | DB_CONNECTION_ERROR | Authentication-specific local failure | Keep locally; map at wire boundary |
| DB_SERVICE_ERROR | DB_CONNECTION_ERROR | Service-specific local failure | Keep locally; map at wire boundary |
| DB_TIMEOUT | TIMEOUT | Database round-trip timeout | Keep local alias; wire TIMEOUT |
| DB_TABLE_NOT_FOUND | SQL_EXECUTION_ERROR | Required table absent | Keep locally; map at wire boundary |
| DB_BIND_ERROR | SQL_EXECUTION_ERROR or INVALID_TASK | Driver bind failure vs preflight parameter mismatch | Driver failure -> SQL_EXECUTION_ERROR; malformed task -> INVALID_TASK |
| SQL_SYNTAX_ERROR | SQL_EXECUTION_ERROR or INVALID_TASK | Oracle rejects syntax vs parser rejects task SQL | Classify by failing layer; keep local diagnostic |
| SQL_NOT_AUTHORIZED | UNSUPPORTED_SQL | Currently combines unsupported AST and forbidden schema/fragment access | Retain authorization code; split unsupported syntax to UNSUPPORTED_SQL after approval |
| DB_EXECUTION_ERROR | SQL_EXECUTION_ERROR | Oracle execution failure; currently also fallback for unexpected exceptions | Map Oracle errors; use INTERNAL_ERROR for internal faults after approval |
| COLUMN_MISMATCH | SQL_EXECUTION_ERROR | Actual result columns differ from output_columns | Keep locally; map result-shape failure |
| RESOURCE_CLEANUP_ERROR | INTERNAL_ERROR | Close attempt failed | Keep locally; map; never report success |
| SERIALIZATION_ERROR | SERIALIZATION_ERROR | Unsupported/lossy value encoding from executor | Retain |
| NOT_IMPLEMENTED | Missing | Existing network EXECUTE_SQL placeholder | Retain canonical code until N5 |
| Decoder raises SerializationError without code | DESERIALIZATION_ERROR | Distinct decoding exception/code not implemented | Add after agreement; do not label current behavior as compliant |
| Invalid request raises ProtocolError | INVALID_REQUEST / PROTOCOL_ERROR | Request/task content vs envelope/version/correlation | Define boundary distinction; do not invent an ID for untrusted malformed messages |
| PeerCommunicationError without code | NETWORK_ERROR / TIMEOUT / PROTOCOL_ERROR | Wraps OSError, timeout, framing and response-validation causes | Classify by original cause at future boundary |
| No separate unsupported code | UNSUPPORTED_SQL | Rejected supported-language scope | Split from authorization failure after agreement |
| No separate internal code | INTERNAL_ERROR | Unexpected implementation failure | Add boundary classification after agreement |

Recommendation: use the proposal's eleven canonical wire codes plus
DB_CONFIG_ERROR, SQL_NOT_AUTHORIZED and NOT_IMPLEMENTED. Preserve detailed
existing local codes as aliases mapped at the future wire boundary. Add no
unagreed payload fields. This mapping is a recommendation, not implemented N5.

### Compatibility matrix against all ten proposed sections

Labels: COMPATIBLE (C), IMPLEMENTATION CHANGE REQUIRED (I), CONTRACT CLARIFICATION
REQUIRED (Q), LIVE ORACLE VERIFICATION REQUIRED (L), DEFERRED TO N5/N6 (D).

| Requirement | Status | Actual evidence / boundary |
|---|---|---|
| 1: successful envelope fields, row width/count, ordered columns, duplicates, NULL, empty rows | C / L | LocalQueryExecutor.execute; result_serialization._validate_result; mocked metadata and framing tests. Actual Oracle values still L |
| 2: failed envelope; no empty success on error | C | local_executor._failure; connector cleanup/error tests |
| 2: Section 8 code vocabulary | Q / I | Detailed mapping above; official result contract has no enum |
| 3: final columns/rows/count, bag semantics, NULL three-valued logic, all-task failure, remote decode, duplicate final projection columns | D | No coordinator or Result Aggregator implemented. Codec preserves duplicate column names; that is not final assembly verification |
| 4: bytes actually sent/received including four-byte header; coordinator perspective | C / D | MeasuredSocket.metrics and PeerClient.request already count transport bytes. Plan-level aggregation not implemented |
| 4: local work excluded from P2P; total/local/remote tasks, sites/fragments, remote rows, execution time | C / D | LocalQueryExecutor has no P2P metrics. engine.get_plan_summary supplies structural metadata; measured plan metrics await coordinator |
| 5: same unchanged dataset; task/site/fragment/row/byte/time comparisons; reduction/N/A; bag-equivalent results | D | engine.compare_execution_plans is structural only. Measured optimization comparison/equivalence belongs to N6 |
| 6.1: UTF-8 JSON, supported type fidelity, no default=str, no nonfinite values, no mutation | C | encode_value/encode_result, message_framing.send_message/receive_message, compatibility tests |
| 6.2: null/bool/int/finite float/str and integer precision | C | Python JSON round trip with 2**100+1; no intermediate float |
| 6.2: list as native type | Q | Row/column containers are lists; nested list-valued cells and list bind values are rejected/not supported. Define structural arrays vs scalar cells |
| 6.3: exact two tag fields and supported identifiers | Q / I | Current literal key $ddb_type with decimal/v1, date/v1, datetime/v1; proposal literal spelling is not yet agreed |
| 6.4: Decimal string, finite, no float, precision/trailing zeros | C / L | str(Decimal), as_tuple assertions and actual framing. Original Oracle scale remains L and is not promised |
| 6.5: date ISO round trip | C | encode_value/decode_value; strict YYYY-MM-DD input |
| 6.6: datetime ISO, microseconds, naive, offset, no inferred zone | C / L | Python codec tests include +07:00 and -05:30. Oracle metadata/driver behavior remains L |
| 6.6: unsupported Oracle precision/timezone excluded | C / L | LocalQueryExecutor metadata checks; no actual timestamp query yet |
| 6.7: unsupported values rejected without string/null replacement | C | SerializationError and executor SERIALIZATION_ERROR |
| 6.7: malformed/unknown typed values produce DESERIALIZATION_ERROR | I / Q | Rejected, but same SerializationError class; code mapping not agreed |
| 7.1: exact supported reconstruction and strict scalar shape, no arbitrary objects | C | decode_value checks exactly two fields; no pickle/import/eval/object_hook |
| 7.1: decode only row/parameter positions | C / I | decode_result visits row cells only. No parameter encoder/decoder entry point exists; framing does not decode typed objects anywhere |
| 7.2: NUMBER/int-or-Decimal, VARCHAR2/CHAR/str, DATE/datetime, TIMESTAMP/datetime, NULL | C / L | fetch_decimals=True and scalar codec align. NUMBER is deliberately Decimal, including integers. Actual project DB unverified |
| 7.2: unsupported Oracle types rejected explicitly | C / L | LocalQueryExecutor checks the metadata type allowlist before fetch; mock tests cover JSON/LOB/RAW/ROWID/object/interval/cursor types. Actual metadata still requires L |
| 7.3: local and remote native values, decode before assembly, consistent comparison/no float | I / D | Local executor currently returns JSON-safe tagged rows. Native return-type change needs agreement; remote executor/assembly deferred |
| 8: vocabulary and secret-free messages | Q / I / C | See mapping; Oracle errors sanitized. No official new enum adopted |
| 9: request/task/result checks, SQL, encode, response, decode, assembly workflow | D | Protocol validates envelopes and request task structure, not SQL_RESULT payload shape or task_id correlation. EXECUTE_SQL remains NOT_IMPLEMENTED |
| 9: identities, explicit failures, no partial-query success | C / D | request_id and envelope sites validated; task-result correlation and whole-plan failure remain N5/N6 |
| 10: NULL/int/Decimal/zeros/date/datetime/microseconds/offset/naive/Unicode/duplicates | C / L | Existing serialization tests plus test_n4_compatibility framing/immutability checks; Oracle mapping requires L |
| 10: malformed IDs/values, NaN/Infinity, unsupported values, task-result validation | C / I | Rejections covered; required DESERIALIZATION_ERROR distinction awaits agreement |
| 10: error propagation and local/remote native consistency | D | Generic protocol ERROR/NOT_IMPLEMENTED tests pass; actual remote SQL error flow/native consistency not implemented |

### Proposed final decisions for Thach (not applied)

1. Explicitly write the literal JSON key in a code block: `"_type_"` (the two
   underscores are real characters), with `"value"`, and identifiers
   `"decimal"`, `"date"`, `"datetime"`. Examples:
   `{"_type_":"decimal","value":"125.7500"}` and
   `{"_type_":"datetime","value":"2026-12-07T14:30:00.123456+07:00"}`.
   This follows the proposal's illustrative format, not an assumption that
   Markdown emphasis defines a key. Existing $ddb_type/v1 encoding must be
   migrated only after explicit agreement; it is not wire-compatible with this.
2. Use `str(Decimal)` without float conversion or implicit quantization; preserve
   available Decimal scale, not the original text formerly inserted into Oracle.
   Permit NUMBER as Decimal even when its value is integral. DATE retains time.
3. Return native task results from both local and remote execution interfaces;
   encode only at the network boundary and decode row/parameter scalar positions
   before Oracle binding or Result Assembly. Do not use a global JSON object hook.
   Define whether arrays are structural only; do not silently allow Oracle JSON,
   arbitrary dictionaries or nested collection bind values.
4. Adopt the canonical wire vocabulary and local alias mapping above, retaining
   DB_CONFIG_ERROR, SQL_NOT_AUTHORIZED and existing NOT_IMPLEMENTED behavior.
   Distinguish malformed requests, protocol errors, unsupported SQL and forbidden
   access. Define SQL_RESULT ERROR-task envelope vs protocol ERROR-envelope use.
5. Keep network protocol_version `1.0` if all three sites upgrade to the agreed
   codec before N5. Contract document revision 1.1 is a separate number. Framing,
   envelopes and message types need no change. Existing peers support PING and
   only NOT_IMPLEMENTED for SQL; they are not typed-SQL compatible merely because
   the envelope is accepted. If mixed-version typed SQL must run, negotiate a
   capability or agree a protocol bump first. Actual rollout is not yet verified.

### Oracle setup evidence and remaining prerequisites

Main contains CSVs, analysis modules and a schema **design** in data_dictionary.md.
It contains no official Oracle user/schema name, credential handover, CREATE USER/
CREATE TABLE/grant scripts, import scripts or PL/SQL procedure implementation.
Quan's dictionary explicitly marks Q3/Q4/Q5 (schema/import/fragment verification)
as pending. No nonexistent setup script or official username is assumed.

Read-only CSV validation was run with `database/analyze_dataset.py`; CSV format,
PK/FK and one-to-one validations passed. Observed input sizes: HOTEL 2, BOOKING
119390, STAY_DETAILS 119390. Site allocation counts are 48590 / 38399 / 32401;
all 488 missing countries belong to Site 3. This is dataset evidence, not DB data.
Site 3 should ultimately have HOTEL=2 and BOOKING_3A/BOOKING_3B/STAY_DETAILS_3=
32401 each. ADR design is NUMBER(10,2); negative ADR is valid. Country and
children are nullable. The CSV-backed project design has no DATE/TIMESTAMP columns.

Before live tests, Quan must provide the actual PDB project user, least-privilege
runtime permissions, reviewed Site 3 schema/import scripts and credentials via
the configured environment variables. An administrator must be explicitly
authorized before any database creation/import. The required order is:

1. Confirm the target XEPDB1 service and new project schema; never NGUYEN.
2. With authorization, run Quan's supplied user/grant and Site 3 DDL scripts.
3. Create/import HOTEL -> BOOKING_3A -> BOOKING_3B -> STAY_DETAILS_3, preserving
   keys, country/children NULLs, negative ADR and numeric precision.
4. Confirm the four expected row counts, PK/FK constraints, equal vertical key
   sets and reconstruction correctness before enabling vertical_keys_verified.
5. Configure the project USER/PASSWORD environment variables, then run:

```powershell
.\.venv\Scripts\python.exe -m src.db_connector.oracle_connector --config config/sites.local.json
.\.venv\Scripts\python.exe -m pytest integration_tests/test_oracle_live.py -v
```

There are no executable DDL/import commands to provide until Quan supplies the
scripts and official user. None were executed. No credential values were read
from unrelated files or apps. At review time neither configured project user
nor password was present in the environment; localhost:1521 was TCP-reachable.
Smoke test returns DB_CONFIG_ERROR/exit 1 before authentication. Table existence,
database user/service/container and actual Oracle row counts remain unverified.

### Verification record

- Before synchronization: 434 tests passed.
- After main merge, before fixes/new tests: 776 passed (342 upstream additions).
- Added 77 compatibility tests; final default suite: 853 passed, no skips.
- Tests exercise all 12 upstream demos, three coordinating sites, both plans and
  both vertical-key settings using fake Oracle execution. They verify planner/
  executor compatibility, not query results against real data or aggregation.
- Nine read-only live tests collect successfully but have not run: health,
  base tables, empty bound queries, ADR sample, JOIN, identity/service/container,
  expected counts/NULLs, NUMBER/DATE/TIMESTAMP mapping and resource cleanup.
- `database/requirements.txt` dependencies were installed; `pip check` passed.
  Dataset analysis output is kept only in ignored `.pytest_cache/`.
- Physical PING/PONG remains deferred to N8. N5 has not started.

N4 status: PARTIAL, pending owner agreement on contract 1.1 and real project
Oracle verification. The checkpoint and integration work are reviewable; they
are not a declaration of agreed wire compatibility or completed live integration.
