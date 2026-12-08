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

| Member | Site   | Responsibility                             |
| ------ | ------ | ------------------------------------------ |
| Thach  | Site 1 | Query Engine and Query Optimization        |
| Quan   | Site 2 | Oracle Database and Data Fragmentation     |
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

Local Oracle and distributed execution are implemented. Site 3 Oracle live
acceptance passed in N4; distributed fixture verification uses real TCP loopback.
Physical three-site acceptance remains pending N8.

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

| Computer | current_site | Local bind address  |
| -------- | ------------ | ------------------- |
| Thach    | 1            | SITE_1_VPN_IP:9001  |
| Quan     | 2            | SITE_2_VPN_IP:9002 |
| Nguyen   | 3            | SITE_3_VPN_IP:9003    |

```powershell
$siteId = 1 # Thach: 1; Quan: 2; Nguyen: 3
$peerSettings = Get-Content config/sites.example.json -Raw | ConvertFrom-Json
$peerSettings.current_site = $siteId
$peerSettings.sites.'1'.host = 'SITE_1_VPN_IP'
$peerSettings.sites.'1'.port = 9001
$peerSettings.sites.'2'.host = 'SITE_2_VPN_IP'
$peerSettings.sites.'2'.port = 9002
$peerSettings.sites.'3'.host = 'SITE_3_VPN_IP'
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
| ------------------ | ------------- | ---------- | -------------- | ----------- | ------- | -------------------- |
| 1 -> 2             | PENDING       | -          | -              | -           | -       | -                    |
| 1 -> 3             | PENDING       | -          | -              | -           | -       | -                    |
| 2 -> 1             | PENDING       | -          | -              | -           | -       | -                    |
| 2 -> 3             | PENDING       | -          | -              | -           | -       | -                    |
| 3 -> 1             | PENDING       | -          | -              | -           | -       | -                    |
| 3 -> 2             | PENDING       | -          | -              | -           | -       | -                    |

Limits: peer identity relies on private-network source IP, without encryption
or cryptographic authentication. At most 64 active connections are admitted;
excess connections are closed, and socket timeouts apply per operation.
Duplicate JSON keys and nonfinite numbers are rejected. No SQL is executed.
Only mark N3.6 PASS after the actual three-computer checklist is completed.

<<<<<<< Updated upstream
## N4: Oracle Connection and Local SELECT Execution

The connector, local executor, SQL validator and candidate result codec have
automated tests independent of Oracle. Live project integration is PENDING:
Site 3's listener accepts TCP on localhost:1521, but no project credentials
or official Hotel Booking schema have been supplied. The existing laboratory
schema NGUYEN is not assumed to be the project schema and is not accessed.
Physical P2P integration is deferred to N8; N4 does not depend on other peers.

### Configuration and safe connection smoke test
=======
## Query Engine Documentation
>>>>>>> Stashed changes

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

<<<<<<< Updated upstream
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

### Official Contract 1.1

Query Result and Communication contracts are approved. Protocol remains 1.0.
LocalQueryExecutor returns native Python values, including Decimal and datetime.
Use encode_result/decode_result and encode_parameters/decode_parameters only at
network data boundaries. The literal key is "*type*", including both asterisks:
`{"*type*":"decimal","value":"125.7500"}`. Legacy codecs are unsupported.
Lists and ordinary string-key dictionaries are supported recursively in data
positions; protocol envelopes are not passed through the data decoder.
SerializationError and DeserializationError carry distinct standard error codes.
error_codes.py centralizes the fourteen public codes and local diagnostic aliases;
encode_result maps failed task codes for wire transmission. Remote EXECUTE_SQL
remains NOT_IMPLEMENTED until N5. All three peers must upgrade together.

The project database is still pending: fetched main supplies CSV analysis and
a data dictionary, but no Oracle DDL/import scripts or deployed schema evidence.
HOTEL_DDB is the requested project schema; credentials must be explicitly supplied
through the configured environment variables. Never use the laboratory NGUYEN.
Site 3 expected counts: HOTEL 2; BOOKING_3A, BOOKING_3B, STAY_DETAILS_3 each 32401;
country NULL 488. These are CSV-derived counts, not live Oracle results.
Quan must supply reviewed schema/grant/import scripts, runtime permissions and
project credentials. Deployment requires explicit authorization. Parent-first
order: HOTEL, BOOKING_3A, BOOKING_3B, STAY_DETAILS_3. No DDL/import has been run.

Read-only verification commands after project deployment and credential setup:

```powershell
.\.venv\Scripts\python.exe -m src.db_connector.oracle_connector --config config/sites.local.json
.\.venv\Scripts\python.exe -m pytest integration_tests/test_oracle_live.py -v
```

Automated verification uses injected Oracle drivers and actual planner output;
physical PING/PONG remains deferred to N8. Live Oracle acceptance is separate.

## Site 3 live deployment evidence (2026-12-07)

Database scripts: f48270a, integrated from main 7799984 by merge 41ad32f.
Official schema creation, Site 3 DDL and importer were executed on localhost:1521/XEPDB1.
HOTEL_DDB did not previously exist; no existing data was overwritten.
Schema verification: 4 tables, 4 primary keys, 3 foreign keys, 32 constraints,
0 invalid constraints. Committed row counts: HOTEL 2; BOOKING_3A 32401;
BOOKING_3B 32401; STAY_DETAILS_3 32401. Country NULL 488; children NULL 0.
Quan's 03_verify_data.sql: 22 PASS, 0 FAIL, 1 INFO; overall PASS.
Connector smoke: SUCCESS, Thin Mode. Live integration: 9 passed.
A live test exposed default datetime binding as DATE, losing microseconds;
explicit TIMESTAMP bind sizing now preserves them in local execution and tests.
Automated regression: 879 passed. Temporary DPAPI credential file was removed;
future sessions must supply the configured Oracle environment variables securely.
No credentials are included in this evidence. N4 live acceptance passed on Site 3;
remote EXECUTE_SQL stays disabled and physical peer integration remains N8.

Reproduction after secure credential setup: run the connector smoke and live
pytest commands above. Official schema/data reports can be rerun as HOTEL_DDB
using SQLPlus @database/sql/site3/02_verify_schema.sql and
@database/sql/site3/03_verify_data.sql. Do not rerun creation/import on populated tables.

## N5 distributed execution

`src.execution.distributed` provides RemoteExecutor, SQLHandler, Coordinator and
assembly for TASK_RESULT, EMPTY, UNION_ALL, INNER JOIN, SELECTION and PROJECTION.
Coordinator uses bounded workers, native results, SQL three-valued predicates
and coordinator-side actual TCP metrics. Failed tasks never produce partial success.
PeerServer accepts an injected execution_handler; without it SQL stays NOT_IMPLEMENTED.
Explicit Oracle-backed startup (only when intentionally deploying to N8):
`python -m src.network.peer_server --config config/sites.local.json --oracle`.
Development tests use loopback, not Radmin. No Oracle credentials are presently
available; previous N4 9/9 live verification is historical and was not repeated.
Run `python -m pytest tests/test_distributed_execution.py -q` for the isolated
three-peer TCP tests, using actual planner outputs and SQLite fixture executors.

## N6 comparison

comparison.compare uses both actual planner outputs, executes them sequentially,
checks ordered columns and bag-equivalent native rows, then calculates reductions.
Zero baselines are None (display N/A); negative reductions remain negative.
Repeated runs report median time. Caller must ensure unchanged data throughout;
no distributed snapshot isolation is claimed. Run pytest tests/test_comparison.py.

## N7 terminal and N8 checklist

Demo uses four deterministic booking records and three TCP loopback peers:
`python -m src.cli --mode demo --site 1 --sql "SELECT booking_id,adr FROM BOOKING" --compare --stages`.
Use `--limit 50` for display-only limits; complete underlying results remain intact.
Use `--json` for machine-readable output. Omit --sql for interactive SELECT input.
No automatic mock fallback exists. Planner trees/tasks are actual API outputs;
no separate decomposition stage is fabricated beyond the exposed initial_tree.

N8: upgrade each computer to the reviewed final feat/execution commit, install
requirements.txt and database/requirements.txt, configure its ignored sites.local.json
with current_site 1 (Thach), 2 (Quan), 3 (Nguyen), the Radmin IPs/ports listed above,
and its own localhost Oracle HOTEL_DDB credentials using DDB_ORACLE_SITE_N_USER/
DDB_ORACLE_SITE_N_PASSWORD environment variables. Confirm DB scripts and row counts.
Start on EACH site: `python -m src.network.peer_server --config config/sites.local.json --oracle`.
Start coordinator on EACH site: `python -m src.cli --mode oracle --config config/sites.local.json`.
The config current_site controls Oracle mode; --site controls demo mode only.
Site 1 PING --target 2 and 3; Site 2 PING --target 1 and 3; Site 3 PING --target 1 and 2
using `python -m src.network.peer_client --config config/sites.local.json --target N`.
Verify remote `SELECT booking_id FROM BOOKING WHERE country='USA'` from Site 1/2;
verify three-site `SELECT booking_id,adr FROM BOOKING`, vertical reconstruction,
then --compare with unchanged data. Expected global booking rows: 119390;
USA subset is 2097 and PRT subset is 48590 in the current CSV; physical counts still require N8 verification.
Record commit, mode, site, timestamp, status, row count, actual byte counters and time.
Stop one required peer and confirm ERROR with no partial-success rows. Restart it.
Do not perform N8 until peers are ready; physical measurements are still pending.

Loopback benchmark evidence (small SQLite fixtures): country USA query 2935 ->
1342 bytes (54.28% reduction); booking_id/adr scan 2935 -> 2482 bytes (15.43%).
HOTEL local replica 0 -> 0 bytes, N/A reduction. These are not VPN measurements.

## Final N5-N7 verification

Quality gates: N5 32 new tests / 911 total (962eecd); N6 8 new / 919 total
(55a8243); N7 16 new / 935 total (23fa493). Final integration adds ten checks
including hash equijoin bags/NULLs, invalid remote payloads, accurate coordinator
bytes against peer observations, explicit oversized-response errors and failed
comparisons. Final regression: 945 passed. No physical distributed claims are made.
Saved benchmark evidence: benchmarks/loopback.json, 21 equivalent baseline/optimized
comparisons across three coordinator sites. Reproduce with
`python -m scripts.benchmark_loopback > benchmark-output.json` (UTF-8 redirection
recommended when saving JSON in Windows PowerShell).

For N8, use the final reviewed integration commit after it has been pushed by
explicit request. Each teammate can use the isolated worktree setup documented
above. Site 1 uses current_site=1 / SITE_1_VPN_IP:9001; Site 2 uses 2 /
SITE_2_VPN_IP:9002; Site 3 uses 3 / SITE_3_VPN_IP:9003. In each terminal, set
DDB_ORACLE_SITE_1_USER/PASSWORD (or SITE_2 / SITE_3) securely for that local
HOTEL_DDB database. Passwords are never passed as CLI arguments. Only --oracle
explicitly configures SQL handling on a peer; default peers remain PING-only.
All sites must have matching Contract 1.1 codecs and Protocol 1.0 before N8.

Limits: no distributed snapshot isolation; unchanged-data comparisons are an
operator responsibility. Results and intermediate joins remain in memory.
Only supported SELECT/INNER equijoin operations are implemented; unsupported
assembly expressions fail explicitly. IP allowlisting is not cryptographic
authentication; use the controlled private network and least-privilege Oracle
accounts. Current Oracle listener is reachable, but credentials were unavailable
for this batch, so historical N4 9/9 live acceptance was not repeated. N8 must
verify physical faults, cross-site SQL, actual data equivalence and benchmarks.
=======
Recorded regression result on 2026-12-07:
570 passing tests across the combined repository.

## Documentation

- [Data Dictionary](docs/data_dictionary.md)
- [Database Deployment](docs/database_deployment.md)
- [PL/SQL Procedures and Global Views](docs/database_procedures.md)
>>>>>>> Stashed changes

## Final Execution Layer audit and handoff (2026-12-08)

This section supersedes earlier physical-integration-pending planning notes for
FT08 status, but does not replace or reinterpret historical evidence. FT09 has
not started. No physical peer or Oracle data was changed during this audit.

### Requirement coverage and implementation boundaries

| Original responsibility | Implemented interface and verification |
|---|---|
| N1 contracts | docs/communication_contract.md and docs/query_result_contract.md revision 1.1; protocol 1.0; fourteen shared error codes |
| N2/N3 network | PeerConfig, PeerClient, PeerServer, framing and MeasuredSocket; loopback protocol/concurrency/cleanup/failure tests |
| N4 local Oracle | OracleConnector, LocalQueryExecutor, sql_safety; historical Site 3 9/9 live tests and Q3-Q6 evidence |
| N5 remote/coordinator | RemoteExecutor, SQLHandler, Coordinator; actual planner tasks, bounded workers, strict task/result correlation, required-task failure |
| N5 assembly | TASK_RESULT, EMPTY, UNION_ALL, INNER column equijoin, SELECTION, PROJECTION; SQL three-valued logic, Decimal and bag duplicates |
| N6 comparison | Actual baseline/optimized plans; per-run bag-equivalence; median elapsed time; real coordinator TCP byte counters |
| N7 CLI | src.cli interactive/non-interactive, demo/oracle, stages, JSON, comparison and display limits |
| N8 FT08 | 24 transcribed terminal outputs supplied by Thach: [FT08 evidence](docs/evidence/FT08_PHYSICAL_TEST_EVIDENCE.md); original machine-generated logs remain unavailable |
| N9/handoff | Architecture, startup, troubleshooting, limitations and provenance documented here; coordinated FT09 final acceptance remains pending |

Task dependencies are result-tree dependencies: SQL tasks are independent inputs;
assembly starts after required results succeed. There is no invented inter-task
DAG beyond the agreed plan. Query Engine owns optimization, fragment pruning,
replica selection and SQL generation. Network peers execute only their local
Oracle task; Python dispatch does not use Database Links or Global Views.

### Network and failure recovery audit

- Four-byte unsigned big-endian length is UTF-8 JSON payload bytes only; actual
  traffic counters include header plus payload. Max payload is configurable,
  default 64 MiB. Duplicate JSON fields and NaN/Infinity/overflow floats are rejected.
- Envelope version/request_id/type/sender/target are checked. RemoteExecutor also
  checks SQL result task_id, site_id, columns, row width/count and typed values.
  Typed JSON uses exactly `{"*type*":"decimal","value":"125.7500"}`.
- Source IP must belong to a configured peer and match claimed sender_site.
  PeerServer admits at most 64 active connections; coordinator workers default 4
  and are bounded to 1..32. Connect/read timeouts default 10/120 seconds.
- Each request uses an owned socket. Server close shuts down active sockets and
  joins its worker resources. Truncated/invalid framing or unverifiable requests
  close the connection; do not fabricate correlation for untrusted identifiers.
- Oversized/unencodable valid responses attempt a small SERIALIZATION_ERROR
  envelope; if even the error cannot be transmitted, the client reports failure.
- Required-task failures suppress final successful rows and retain available
  coordinator byte/time metrics. Oracle failures are sanitized and local codes
  mapped to the fourteen shared codes at the network boundary.
- Recovery means a subsequent explicit query creates fresh connections after
  the cause is resolved. There is no automatic retry, failover, durable task
  replay, distributed transaction or replica promotion. New targeted tests cover
  refused-peer failure followed by successful reuse and incompatible UNION schema.
- Oracle uses fresh owned connections, autocommit off, read-only transactions,
  separately bound parameters, NUMBER Decimal fetching and explicit TIMESTAMP
  bind sizing. Existing Oracle tests already cover cursor/connection failures.

### Installation and operational commands

Use the root virtual environment and install requirements.txt; dataset analysis
also uses database/requirements.txt. Copy/adjust the existing site configuration
as documented above, keeping Peer VPN addresses separate from localhost Oracle.
N=1/2/3 selects DDB_ORACLE_SITE_N_USER/PASSWORD in that site's config. Load secrets
in each actual startup terminal with Get-Credential; never put passwords in args.

```powershell
# Same-terminal secure Site 3 credential loading
$c = Get-Credential -UserName HOTEL_DDB
$env:DDB_ORACLE_SITE_3_USER = $c.UserName
$env:DDB_ORACLE_SITE_3_PASSWORD = $c.GetNetworkCredential().Password
Remove-Variable c
.\.venv\Scripts\python.exe -m src.network.peer_server --config config/sites.local.json --oracle

# A different terminal must load credentials independently before Oracle CLI
.\.venv\Scripts\python.exe -m src.cli --mode oracle --config config/sites.local.json
.\.venv\Scripts\python.exe -m src.cli --mode oracle --sql "SELECT booking_id,adr FROM BOOKING WHERE country='USA'" --stages --limit 20
.\.venv\Scripts\python.exe -m src.cli --mode oracle --sql "SELECT booking_id,adr FROM BOOKING WHERE country='USA'" --compare --repeats 5 --json
```

Interactive commands are :site, :config and :exit; --help lists actual options.
Demo mode is explicit and isolated: `python -m src.cli --mode demo --site 3`.
It never substitutes fixture data after an Oracle failure. --limit affects only
rendered rows, not query results or row_count. --json exports complete output;
--stages shows actual exposed planner outputs, not fabricated internal stages.

Troubleshooting: DB_CONFIG_ERROR requires loading the configured env variables
in the process that launches the app. DB_CONNECTION_ERROR requires checking the
local listener/service/user. NETWORK_ERROR/TIMEOUT requires checking the required
peer endpoint and agreed server startup, without modifying firewall automatically.
PROTOCOL_ERROR requires matching commits/contracts and inspecting correlation.
NOT_IMPLEMENTED means that peer was started without its explicit Oracle handler.
Do not retry destructive operations or recreate/import tables to fix query errors.

### Evaluation methodology and physical evidence provenance

comparison.compare checks every repeated baseline/optimized pair for ordered
columns, native row counts and bag equality including duplicates before reporting
benefits. Reported execution-time reductions use medians; other metrics describe
the final measured pair and all runs are retained. Reduction is (B-O)/B*100;
B=0 is N/A and increases remain negative. Speedup, if reported externally, is
median(B)/median(O), undefined when median(O)=0; no separate speedup field is
currently emitted by the comparison API. No distributed snapshot is enforced:
the team must keep data unchanged during both plans and all repeated runs.

Thach's FT08 report (team-reported, not independently reconstructed here):

| Physical category | Team-reported outcome |
|---|---|
| Radmin and TCP/PING/PONG | 6/6 PASS each |
| Remote SQL / distributed execution / coordinator rotation | 3/3 PASS each |
| Six optimization cases | 6/6 Equivalent=True; network reduction 79.30-100% |
| Repeated benchmarks | 3/3 PASS; five runs; median time reduction 71.18-91.88%; speedup 3.47-12.32x |
| Full BOOKING reconstruction / distributed JOIN | 119390 logical bookings / successful |

The detailed [FT08 physical evidence](docs/evidence/FT08_PHYSICAL_TEST_EVIDENCE.md)
is now available: 24 transcribed terminal outputs provided by Thach, not original
machine-generated raw logs. The public file differs from the internal original only by three VPN address substitutions and a privacy note. Public SHA-256:
`5f549d00b973b0ce6645a067c5879feb05d6c2a2c5cd9eea4578989cccd49802`.
The adjacent .gitattributes disables text normalization for this evidence only.
Actual VPN addresses are replaced by SITE_1_VPN_IP / SITE_2_VPN_IP / SITE_3_VPN_IP for public sharing. The original internal copy is excluded from Git.

Recorded groups: PING/PONG 6/6; remote SQL 3/3; distributed queries 3/3;
coordinator rotation 3/3 execution and row-count checks; single-run equivalence
6/6; repeated benchmark summaries 3/3. Total: 24 outputs, not 24 repetitions.
BOOKING reconstruction returned 119390 rows; distributed JOIN returned 1311.
Across six selected comparison cases: baseline 137808651 bytes, optimized
7493442 bytes, saved 130315209 bytes, aggregate reduction 94.56%. Per-case traffic
reduction is 79.30-100%; repeated median time reduction 71.18-91.88%, speedup
3.47-12.32x. These selected cases are not universal performance guarantees.

Qualifications retained from the original evidence:
- Application P2P bytes exclude total VPN/OS traffic. Display limits do not
  limit execution or transferred rows.
- Rotation proves execution/equal counts, not independent full bag equivalence
  across coordinators. Baseline/optimized equivalence does not prove source-data
  correctness independently.
- Repeated times use medians; other repeated metrics come from the final run.
  Fixed baseline-first order may introduce cache bias.
- B01's invocation, per-repetition metrics, original ICMP/TCP logs, exact physical
  commit and full result datasets are unavailable.
- Join-aware STAY_DETAILS pruning and single vertical fragment elimination were
  not demonstrated. FT09 final acceptance has not started.

Existing benchmarks/loopback.json remains small-fixture loopback evidence,
separate from these physical outputs. Prior Site 3 Oracle 9/9 live validation and
947-test regression evidence are preserved, not rerun for this documentation edit.

### Limitations and reserved FT09 acceptance

Accepted project limits: in-memory rows/intermediate relations, configured maximum
message size, no distributed snapshot isolation, limited SELECT/INNER equijoin
scope, IP-only peer trust with no application TLS or cryptographic authentication.
A failed required peer fails the query; no silent partial success or automatic
failover is provided. Per-operation socket/call timeouts are not a query-wide SLA.
These are not claims of production-grade fault tolerance.

FT09 must be coordinated, not run by this audit: physical required-peer offline,
mid-frame disconnect and timeout; explicit recovery after restart; oversized
result/error behavior; invalid correlation/cross-site authorization; no partial
success; credential/Oracle-unavailable failures; final CLI/error/empty/large-result
acceptance and multi-query stability. Preserve physical metrics on failures.
Do not interrupt currently running peers to collect these tests unilaterally.

Final audit verification: baseline 945 passed; two additional deterministic recovery/
schema tests bring the suite to 947 passed, no failures or skips. pip check and
Git whitespace checks pass. No Oracle behavior changed, so historical 9/9 live
acceptance was preserved rather than unnecessarily repeated. No physical tests,
peer restarts or FT09 actions were performed. Open Execution PR lookup returned
none; a ready-to-use PR title/body is provided with the local audit evidence.
