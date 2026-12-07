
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

Distributed execution and Oracle integration are pending.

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

Physical three-site PING/PONG over Radmin VPN must be verified separately in
N3.6. Oracle and distributed SQL execution remain pending.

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
570 passing tests across the combined repository.
