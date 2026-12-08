# FT08 — Physical Three-Site Test Evidence

VPN IP addresses have been redacted for privacy and security purposes.

**Project:** Distributed Database Query Engine Service for Hotel Booking  
**Test date:** 2026-12-08 (conversation date)  
**Environment:** Three physical Windows computers, Oracle Database 21c, Python CLI in Oracle mode, private Radmin VPN.  
**Scope:** FT08 integration and optimization tests; not FT09 final acceptance.  
**Evidence source:** Terminal outputs pasted by Thach, Quan and Nguyen into the group testing conversation, as relayed by Thach. No new tests were run to prepare this file.

## Evidence handling

- This file contains 24 recorded executions: 6 PING/PONG, 3 remote SQL, 3 distributed queries, 3 coordinator rotation runs, 6 single-run comparisons and 3 repeated benchmark summaries.
- Terminal table borders, chat escape characters and shell prompts are normalized for readability. Result values, metrics, request IDs and reported precision are transcribed from the supplied outputs. The Python/JSON blocks below are transcriptions, not original machine-generated log files. Commands are the agreed test commands; not every invocation was included in the pasted output.
- Only ten displayed result rows per SQL test were supplied. The CLI's `--limit 10` limits presentation, not execution or transferred rows. No complete result datasets or independent row-by-row checks are attached here.
- All six ICMP directions were reported as 0% loss; separate raw ping and `Test-NetConnection` outputs were not supplied. The six PONG responses directly demonstrate successful TCP request/response communication.
- B01's command invocation was not pasted; `--repeats 5` was the instructed invocation. B02 and B03 explicitly show that option. Individual repetitions were not supplied.
- No credentials or passwords are included. The VPN addresses below are private project-network configuration; keep this evidence within the team or redact as appropriate before publication.

## Environment and configuration

| Site | Member | VPN address | Peer TCP port |
|---|---|---|---:|
| 1 | Thach | SITE_1_VPN_IP | 9001 |
| 2 | Quan | SITE_2_VPN_IP | 9002 |
| 3 | Nguyen | SITE_3_VPN_IP | 9003 |

Protocol 1.0; integration contract revision 1.1; connection timeout 10 s; read timeout 120 s; maximum message payload 67,108,864 bytes (64 MiB). Oracle connections are local to each peer. All three Oracle-enabled peer servers were reported listening before SQL testing. The exact shared Git commit used for the physical tests was not captured in these logs.

Server startup command:

```powershell
python -m src.network.peer_server --config config/sites.local.json --oracle
```

PING/PONG was tested before enabling Oracle execution. The prior server instances were stopped and restarted with `--oracle`. Credentials were set separately in each terminal after initial configuration failures; the successful outputs below are from subsequent runs.

## 1. PING/PONG protocol (6/6)

All responses used protocol version 1.0, a unique request ID, reversed sender/target sites and an empty payload. Each exchange reported 145 bytes sent and 145 received. Metrics are application-level peer communication, not all VPN or operating-system traffic.

### P01 — Site 1 → Site 2

```powershell
python -m src.network.peer_client --target 2
```

```json
{
  "response": {
    "protocol_version": "1.0",
    "request_id": "b988647e21e54050b53424c7f3d59147",
    "message_type": "PONG",
    "sender_site": 2,
    "target_site": 1,
    "payload": {}
  },
  "metrics": {
    "network_bytes_sent": 145,
    "network_bytes_received": 145,
    "total_network_bytes": 290,
    "execution_time_ms": 25.91759999995702
  }
}
```

### P02 — Site 1 → Site 3

```powershell
python -m src.network.peer_client --target 3
```

```json
{
  "response": {
    "protocol_version": "1.0",
    "request_id": "91b88ef304724b71ae0e1e570699e62b",
    "message_type": "PONG",
    "sender_site": 3,
    "target_site": 1,
    "payload": {}
  },
  "metrics": {
    "network_bytes_sent": 145,
    "network_bytes_received": 145,
    "total_network_bytes": 290,
    "execution_time_ms": 28.40950000063458
  }
}
```

### P03 — Site 2 → Site 1

```powershell
python -m src.network.peer_client --target 1
```

```json
{
  "response": {
    "protocol_version": "1.0",
    "request_id": "af3bc4c648d041cf9e6f99651a4a826c",
    "message_type": "PONG",
    "sender_site": 1,
    "target_site": 2,
    "payload": {}
  },
  "metrics": {
    "network_bytes_sent": 145,
    "network_bytes_received": 145,
    "total_network_bytes": 290,
    "execution_time_ms": 37.972799997078255
  }
}
```

### P04 — Site 2 → Site 3

```powershell
python -m src.network.peer_client --target 3
```

```json
{
  "response": {
    "protocol_version": "1.0",
    "request_id": "b772678ce15d43f8ac41f29c2a88098e",
    "message_type": "PONG",
    "sender_site": 3,
    "target_site": 2,
    "payload": {}
  },
  "metrics": {
    "network_bytes_sent": 145,
    "network_bytes_received": 145,
    "total_network_bytes": 290,
    "execution_time_ms": 45.97069999726955
  }
}
```

### P05 — Site 3 → Site 1

```powershell
python -m src.network.peer_client --target 1
```

```json
{
  "response": {
    "protocol_version": "1.0",
    "request_id": "028a71c55ac14488bb2bf069c2fb5a4e",
    "message_type": "PONG",
    "sender_site": 1,
    "target_site": 3,
    "payload": {}
  },
  "metrics": {
    "network_bytes_sent": 145,
    "network_bytes_received": 145,
    "total_network_bytes": 290,
    "execution_time_ms": 30.541599999196478
  }
}
```

### P06 — Site 3 → Site 2

```powershell
python -m src.network.peer_client --target 2
```

```json
{
  "response": {
    "protocol_version": "1.0",
    "request_id": "bd09ff2ee5ab432f8a0b2e77d9d1e91c",
    "message_type": "PONG",
    "sender_site": 2,
    "target_site": 3,
    "payload": {}
  },
  "metrics": {
    "network_bytes_sent": 145,
    "network_bytes_received": 145,
    "total_network_bytes": 290,
    "execution_time_ms": 36.05989999960002
  }
}
```

## 2. Remote SQL execution (3/3)

Successful remote-only optimized execution; each query used one remote task.

### R01 — Thach requests GBR from Site 2

Coordinator: Site 1. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'GBR'" --limit 10
```

```text
Mode: oracle; coordinator site 1
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 3                  │ GBR             │ 75          │
│ 4                  │ GBR             │ 75          │
│ 5                  │ GBR             │ 98          │
│ 6                  │ GBR             │ 98          │
│ 20                 │ GBR             │ 153         │
│ 21                 │ GBR             │ 97.29       │
│ 25                 │ GBR             │ 94.95       │
│ 32                 │ GBR             │ 63.86       │
│ 49                 │ GBR             │ 82.35       │
│ 83                 │ GBR             │ 55.68       │
Displayed 10 / 12129 rows
{
    'total_tasks': 1,
    'local_tasks': 0,
    'remote_tasks': 1,
    'involved_sites': [2],
    'accessed_fragments': ['BOOKING_2'],
    'remote_rows_received': 12129,
    'network_bytes_sent': 889,
    'network_bytes_received': 983219,
    'total_network_bytes': 984108,
    'execution_time_ms': 1346.4036000004853
}
```

### R02 — Quan requests USA from Site 3

Coordinator: Site 2. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'USA'" --limit 10
```

```text
Mode: oracle; coordinator site 2
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 13                 │ USA             │ 97          │
│ 60                 │ USA             │ 98          │
│ 66                 │ USA             │ 153         │
│ 93                 │ USA             │ 94.71       │
│ 163                │ USA             │ 117.81      │
│ 167                │ USA             │ 117.81      │
│ 172                │ USA             │ 117.81      │
│ 204                │ USA             │ 150         │
│ 249                │ USA             │ 131         │
│ 359                │ USA             │ 110         │
Displayed 10 / 2097 rows
{
    'total_tasks': 1,
    'local_tasks': 0,
    'remote_tasks': 1,
    'involved_sites': [3],
    'accessed_fragments': ['BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 2097,
    'network_bytes_sent': 1155,
    'network_bytes_received': 170521,
    'total_network_bytes': 171676,
    'execution_time_ms': 278.25299999676645
}
```

### R03 — Nguyen requests PRT from Site 1

Coordinator: Site 3. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT'" --limit 10
```

```text
Mode: oracle; coordinator site 3
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 48590 rows
{
    'total_tasks': 1,
    'local_tasks': 0,
    'remote_tasks': 1,
    'involved_sites': [1],
    'accessed_fragments': ['BOOKING_1'],
    'remote_rows_received': 48590,
    'network_bytes_sent': 889,
    'network_bytes_received': 3879115,
    'total_network_bytes': 3880004,
    'execution_time_ms': 3980.4655000007187
}
```

## 3. Distributed query execution (3/3)

### D01 — Two-site horizontal reconstruction

Coordinator: Site 1. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT' OR country = 'GBR'" --limit 10
```

```text
Mode: oracle; coordinator site 1
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 60719 rows
{
    'total_tasks': 2,
    'local_tasks': 1,
    'remote_tasks': 1,
    'involved_sites': [1, 2],
    'accessed_fragments': ['BOOKING_1', 'BOOKING_2'],
    'remote_rows_received': 12129,
    'network_bytes_sent': 931,
    'network_bytes_received': 983219,
    'total_network_bytes': 984150,
    'execution_time_ms': 899.641399999382
}
```

### D02 — Full BOOKING reconstruction

Coordinator: Site 2. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING" --limit 10
```

```text
Mode: oracle; coordinator site 2
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 119390 rows
{
    'total_tasks': 3,
    'local_tasks': 1,
    'remote_tasks': 2,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'BOOKING_2', 'BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 80991,
    'network_bytes_sent': 1916,
    'network_bytes_received': 6504303,
    'total_network_bytes': 6506219,
    'execution_time_ms': 4213.94619999046
}
```

### D03 — Distributed JOIN

Coordinator: Site 3. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT b.booking_id, b.country, s.adults FROM BOOKING b INNER JOIN STAY_DETAILS s ON b.booking_id = s.booking_id WHERE b.country = 'PRT' AND s.adults > 2" --limit 10
```

```text
Mode: oracle; coordinator site 3
│ b.booking_id │ b.country │ s.adults │
├──────────────┼───────────┼──────────┤
│ 274          │ PRT       │ 3        │
│ 285          │ PRT       │ 3        │
│ 316          │ PRT       │ 3        │
│ 355          │ PRT       │ 4        │
│ 374          │ PRT       │ 3        │
│ 407          │ PRT       │ 3        │
│ 424          │ PRT       │ 3        │
│ 428          │ PRT       │ 3        │
│ 483          │ PRT       │ 3        │
│ 508          │ PRT       │ 3        │
Displayed 10 / 1311 rows
{
    'total_tasks': 4,
    'local_tasks': 1,
    'remote_tasks': 3,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'STAY_DETAILS_1', 'STAY_DETAILS_2', 'STAY_DETAILS_3'],
    'remote_rows_received': 52359,
    'network_bytes_sent': 2143,
    'network_bytes_received': 2455346,
    'total_network_bytes': 2457489,
    'execution_time_ms': 2407.7846000000136
}
```

## 4. Coordinator rotation (3/3 execution and row-count checks)

The same query returned 62,816 rows at every coordinator. Complete cross-coordinator bag equivalence has not been independently established from the pasted logs.

### CR01 — Site 1 coordinator

Coordinator: Site 1. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT' OR country = 'GBR' OR country = 'USA'" --limit 10
```

```text
Mode: oracle; coordinator site 1
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 62816 rows
{
    'total_tasks': 3,
    'local_tasks': 1,
    'remote_tasks': 2,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'BOOKING_2', 'BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 14226,
    'network_bytes_sent': 2212,
    'network_bytes_received': 1153740,
    'total_network_bytes': 1155952,
    'execution_time_ms': 1112.5913999994737
}
```

### CR02 — Site 2 coordinator

Coordinator: Site 2. The pasted metrics dictionary was missing its closing brace; formatting is restored here.

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT' OR country = 'GBR' OR country = 'USA'" --limit 10
```

```text
Mode: oracle; coordinator site 2
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 62816 rows
{
    'total_tasks': 3,
    'local_tasks': 1,
    'remote_tasks': 2,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'BOOKING_2', 'BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 50687,
    'network_bytes_sent': 2212,
    'network_bytes_received': 4049638,
    'total_network_bytes': 4051850,
    'execution_time_ms': 4217.903099997784
}
```

### CR03 — Site 3 coordinator

Coordinator: Site 3. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT' OR country = 'GBR' OR country = 'USA'" --limit 10
```

```text
Mode: oracle; coordinator site 3
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 62816 rows
{
    'total_tasks': 3,
    'local_tasks': 1,
    'remote_tasks': 2,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'BOOKING_2', 'BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 60719,
    'network_bytes_sent': 1946,
    'network_bytes_received': 4862334,
    'total_network_bytes': 4864280,
    'execution_time_ms': 3606.5082000004622
}
```

## 5. Single-run baseline versus optimized comparisons (6/6 equivalent)

All comparisons returned `Equivalent: True`. The comparison checks column names/order, row counts and complete row multisets (including duplicate frequencies) using `Counter`. This verifies equivalence of the two plans, not independent correctness against source data. Percentages below are exactly the reported values.

### C01 — Local PRT fragment reduction

Coordinator: Site 1. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT'" --compare --limit 10
```

```text
Mode: oracle; coordinator site 1
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 3 | 1 | 66.67 |
| local_tasks | 1 | 1 | 0.00 |
| remote_tasks | 2 | 0 | 100.00 |
| involved_sites | 3 | 1 | 66.67 |
| accessed_fragments | 4 | 1 | 75.00 |
| remote_rows_received | 70800 | 0 | 100.00 |
| network_bytes_sent | 1850 | 0 | 100.00 |
| network_bytes_received | 17165396 | 0 | 100.00 |
| total_network_bytes | 17167246 | 0 | 100.00 |
| execution_time_ms | 8887.75489999989 | 555.3737999998702 | 93.75 |

Final optimized result and metrics (displayed sample):

```text
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 48590 rows
{
    'total_tasks': 1,
    'local_tasks': 1,
    'remote_tasks': 0,
    'involved_sites': [1],
    'accessed_fragments': ['BOOKING_1'],
    'remote_rows_received': 0,
    'network_bytes_sent': 0,
    'network_bytes_received': 0,
    'total_network_bytes': 0,
    'execution_time_ms': 555.3737999998702
}
```

### C02 — GBR selection and projection

Coordinator: Site 2. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, adr FROM BOOKING WHERE country = 'GBR' AND adr > 100" --compare --limit 10
```

```text
Mode: oracle; coordinator site 2
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 3 | 1 | 66.67 |
| local_tasks | 1 | 1 | 0.00 |
| remote_tasks | 2 | 0 | 100.00 |
| involved_sites | 3 | 1 | 66.67 |
| accessed_fragments | 4 | 1 | 75.00 |
| remote_rows_received | 80991 | 0 | 100.00 |
| network_bytes_sent | 1850 | 0 | 100.00 |
| network_bytes_received | 19569249 | 0 | 100.00 |
| total_network_bytes | 19571099 | 0 | 100.00 |
| execution_time_ms | 13673.627899988787 | 118.7719999870751 | 99.13 |

Final optimized result and metrics (displayed sample):

```text
│ booking.booking_id │ booking.adr │
├────────────────────┼─────────────┤
│ 20                 │ 153         │
│ 85                 │ 111.15      │
│ 86                 │ 134.73      │
│ 158                │ 120.6       │
│ 160                │ 134.1       │
│ 186                │ 120.6       │
│ 199                │ 109.8       │
│ 201                │ 109.8       │
│ 211                │ 107         │
│ 225                │ 107         │
Displayed 10 / 4789 rows
{
    'total_tasks': 1,
    'local_tasks': 1,
    'remote_tasks': 0,
    'involved_sites': [2],
    'accessed_fragments': ['BOOKING_2'],
    'remote_rows_received': 0,
    'network_bytes_sent': 0,
    'network_bytes_received': 0,
    'total_network_bytes': 0,
    'execution_time_ms': 118.7719999870751
}
```

### C03 — USA mixed fragmentation

Coordinator: Site 3. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'USA'" --compare --limit 10
```

```text
Mode: oracle; coordinator site 3
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 3 | 1 | 66.67 |
| local_tasks | 1 | 1 | 0.00 |
| remote_tasks | 2 | 0 | 100.00 |
| involved_sites | 3 | 1 | 66.67 |
| accessed_fragments | 4 | 2 | 50.00 |
| remote_rows_received | 86989 | 0 | 100.00 |
| network_bytes_sent | 1584 | 0 | 100.00 |
| network_bytes_received | 21038057 | 0 | 100.00 |
| total_network_bytes | 21039641 | 0 | 100.00 |
| execution_time_ms | 12659.332400000494 | 119.71509999966656 | 99.05 |

Final optimized result and metrics (displayed sample):

```text
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 13                 │ USA             │ 97          │
│ 60                 │ USA             │ 98          │
│ 66                 │ USA             │ 153         │
│ 93                 │ USA             │ 94.71       │
│ 163                │ USA             │ 117.81      │
│ 167                │ USA             │ 117.81      │
│ 172                │ USA             │ 117.81      │
│ 204                │ USA             │ 150         │
│ 249                │ USA             │ 131         │
│ 359                │ USA             │ 110         │
Displayed 10 / 2097 rows
{
    'total_tasks': 1,
    'local_tasks': 1,
    'remote_tasks': 0,
    'involved_sites': [3],
    'accessed_fragments': ['BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 0,
    'network_bytes_sent': 0,
    'network_bytes_received': 0,
    'total_network_bytes': 0,
    'execution_time_ms': 119.71509999966656
}
```

### C04 — Remote GBR fragment reduction

Coordinator: Site 1. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'GBR'" --compare --limit 10
```

```text
Mode: oracle; coordinator site 1
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 3 | 1 | 66.67 |
| local_tasks | 1 | 0 | 100.00 |
| remote_tasks | 2 | 1 | 50.00 |
| involved_sites | 3 | 1 | 66.67 |
| accessed_fragments | 4 | 1 | 75.00 |
| remote_rows_received | 70800 | 12129 | 82.87 |
| network_bytes_sent | 1850 | 889 | 51.95 |
| network_bytes_received | 17165396 | 983218 | 94.27 |
| total_network_bytes | 17167246 | 984107 | 94.27 |
| execution_time_ms | 9827.261599999474 | 1297.336900001028 | 86.80 |

Final optimized result and metrics (displayed sample):

```text
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 3                  │ GBR             │ 75          │
│ 4                  │ GBR             │ 75          │
│ 5                  │ GBR             │ 98          │
│ 6                  │ GBR             │ 98          │
│ 20                 │ GBR             │ 153         │
│ 21                 │ GBR             │ 97.29       │
│ 25                 │ GBR             │ 94.95       │
│ 32                 │ GBR             │ 63.86       │
│ 49                 │ GBR             │ 82.35       │
│ 83                 │ GBR             │ 55.68       │
Displayed 10 / 12129 rows
{
    'total_tasks': 1,
    'local_tasks': 0,
    'remote_tasks': 1,
    'involved_sites': [2],
    'accessed_fragments': ['BOOKING_2'],
    'remote_rows_received': 12129,
    'network_bytes_sent': 889,
    'network_bytes_received': 983218,
    'total_network_bytes': 984107,
    'execution_time_ms': 1297.336900001028
}
```

### C05 — Multi-site selection and projection

Coordinator: Site 2. The pasted final dictionary was missing its closing brace; formatting is restored here.

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT' OR country = 'GBR' OR country = 'USA'" --compare --limit 10
```

```text
Mode: oracle; coordinator site 2
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 3 | 3 | 0.00 |
| local_tasks | 1 | 1 | 0.00 |
| remote_tasks | 2 | 2 | 0.00 |
| involved_sites | 3 | 3 | 0.00 |
| accessed_fragments | 4 | 4 | 0.00 |
| remote_rows_received | 80991 | 50687 | 37.42 |
| network_bytes_sent | 1850 | 2212 | -19.57 |
| network_bytes_received | 19569249 | 4049635 | 79.31 |
| total_network_bytes | 19571099 | 4051847 | 79.30 |
| execution_time_ms | 13610.63809999905 | 6672.044299994013 | 50.98 |

Final optimized result and metrics (displayed sample):

```text
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 62816 rows
{
    'total_tasks': 3,
    'local_tasks': 1,
    'remote_tasks': 2,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'BOOKING_2', 'BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 50687,
    'network_bytes_sent': 2212,
    'network_bytes_received': 4049635,
    'total_network_bytes': 4051847,
    'execution_time_ms': 6672.044299994013
}
```

### C06 — Distributed JOIN optimization

Coordinator: Site 3. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT b.booking_id, b.country, s.adults FROM BOOKING b INNER JOIN STAY_DETAILS s ON b.booking_id = s.booking_id WHERE b.country = 'PRT' AND s.adults > 2" --compare --limit 10
```

```text
Mode: oracle; coordinator site 3
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 6 | 4 | 33.33 |
| local_tasks | 2 | 1 | 50.00 |
| remote_tasks | 4 | 3 | 25.00 |
| involved_sites | 3 | 3 | 0.00 |
| accessed_fragments | 7 | 4 | 42.86 |
| remote_rows_received | 173978 | 52359 | 69.90 |
| network_bytes_sent | 2874 | 2143 | 25.43 |
| network_bytes_received | 43289446 | 2455345 | 94.33 |
| total_network_bytes | 43292320 | 2457488 | 94.32 |
| execution_time_ms | 25015.489699999307 | 2464.9758000014117 | 90.15 |

Final optimized result and metrics (displayed sample):

```text
│ b.booking_id │ b.country │ s.adults │
├──────────────┼───────────┼──────────┤
│ 274          │ PRT       │ 3        │
│ 285          │ PRT       │ 3        │
│ 316          │ PRT       │ 3        │
│ 355          │ PRT       │ 4        │
│ 374          │ PRT       │ 3        │
│ 407          │ PRT       │ 3        │
│ 424          │ PRT       │ 3        │
│ 428          │ PRT       │ 3        │
│ 483          │ PRT       │ 3        │
│ 508          │ PRT       │ 3        │
Displayed 10 / 1311 rows
{
    'total_tasks': 4,
    'local_tasks': 1,
    'remote_tasks': 3,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'STAY_DETAILS_1', 'STAY_DETAILS_2', 'STAY_DETAILS_3'],
    'remote_rows_received': 52359,
    'network_bytes_sent': 2143,
    'network_bytes_received': 2455345,
    'total_network_bytes': 2457488,
    'execution_time_ms': 2464.9758000014117
}
```

## 6. Repeated benchmark summaries (3/3 equivalent)

The reviewed `src/execution/comparison.py` executes baseline then optimized in each repetition and checks equivalence for every pair. The comparison table reports the median of each plan's execution times; other metrics come from the final repetition. The CLI displays the last optimized execution's result and metrics (`runs[-1][1]`), which explains the different execution time below each table. The reduction formula is `(baseline - optimized) / baseline * 100`; zero baseline yields N/A. The fixed execution order can introduce cache bias. No individual-repetition logs are available in this evidence file.

### B01 — Remote fragment reduction

Coordinator: Site 1. Command shown is the instructed invocation; the actual invocation was not pasted with B01. The five-repetition count is therefore not independently visible in this log.

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'GBR'" --compare --repeats 5 --limit 10
```

```text
Mode: oracle; coordinator site 1
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 3 | 1 | 66.67 |
| local_tasks | 1 | 0 | 100.00 |
| remote_tasks | 2 | 1 | 50.00 |
| involved_sites | 3 | 1 | 66.67 |
| accessed_fragments | 4 | 1 | 75.00 |
| remote_rows_received | 70800 | 12129 | 82.87 |
| network_bytes_sent | 1850 | 889 | 51.95 |
| network_bytes_received | 17165397 | 983218 | 94.27 |
| total_network_bytes | 17167247 | 984107 | 94.27 |
| execution_time_ms | 8250.724899999113 | 888.7162999999418 | 89.23 |

Final optimized result and metrics (displayed sample):

```text
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 3                  │ GBR             │ 75          │
│ 4                  │ GBR             │ 75          │
│ 5                  │ GBR             │ 98          │
│ 6                  │ GBR             │ 98          │
│ 20                 │ GBR             │ 153         │
│ 21                 │ GBR             │ 97.29       │
│ 25                 │ GBR             │ 94.95       │
│ 32                 │ GBR             │ 63.86       │
│ 49                 │ GBR             │ 82.35       │
│ 83                 │ GBR             │ 55.68       │
Displayed 10 / 12129 rows
{
    'total_tasks': 1,
    'local_tasks': 0,
    'remote_tasks': 1,
    'involved_sites': [2],
    'accessed_fragments': ['BOOKING_2'],
    'remote_rows_received': 12129,
    'network_bytes_sent': 889,
    'network_bytes_received': 983218,
    'total_network_bytes': 984107,
    'execution_time_ms': 1146.1125999994692
}
```

### B02 — Multi-site optimization

Coordinator: Site 2. The pasted final dictionary was missing its closing brace; formatting is restored here.

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'PRT' OR country = 'GBR' OR country = 'USA'" --compare --repeats 5 --limit 10
```

```text
Mode: oracle; coordinator site 2
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 3 | 3 | 0.00 |
| local_tasks | 1 | 1 | 0.00 |
| remote_tasks | 2 | 2 | 0.00 |
| involved_sites | 3 | 3 | 0.00 |
| accessed_fragments | 4 | 4 | 0.00 |
| remote_rows_received | 80991 | 50687 | 37.42 |
| network_bytes_sent | 1850 | 2212 | -19.57 |
| network_bytes_received | 19569250 | 4049635 | 79.31 |
| total_network_bytes | 19571100 | 4051847 | 79.30 |
| execution_time_ms | 14300.61969999224 | 4121.898800003692 | 71.18 |

Final optimized result and metrics (displayed sample):

```text
│ booking.booking_id │ booking.country │ booking.adr │
├────────────────────┼─────────────────┼─────────────┤
│ 270                │ PRT             │ 144.43      │
│ 273                │ PRT             │ 133.83      │
│ 274                │ PRT             │ 159.75      │
│ 276                │ PRT             │ 112.2       │
│ 281                │ PRT             │ 153.96      │
│ 283                │ PRT             │ 90.67       │
│ 284                │ PRT             │ 126.67      │
│ 285                │ PRT             │ 144.4       │
│ 287                │ PRT             │ 139.4       │
│ 288                │ PRT             │ 73.8        │
Displayed 10 / 62816 rows
{
    'total_tasks': 3,
    'local_tasks': 1,
    'remote_tasks': 2,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'BOOKING_2', 'BOOKING_3A', 'BOOKING_3B'],
    'remote_rows_received': 50687,
    'network_bytes_sent': 2212,
    'network_bytes_received': 4049635,
    'total_network_bytes': 4051847,
    'execution_time_ms': 4813.209700005245
}
```

### B03 — Distributed JOIN

Coordinator: Site 3. 

```powershell
python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT b.booking_id, b.country, s.adults FROM BOOKING b INNER JOIN STAY_DETAILS s ON b.booking_id = s.booking_id WHERE b.country = 'PRT' AND s.adults > 2" --compare --repeats 5 --limit 10
```

```text
Mode: oracle; coordinator site 3
Equivalent: True
```

| Metric | Baseline | Optimized | Reduction % |
|---|---:|---:|---:|
| total_tasks | 6 | 4 | 33.33 |
| local_tasks | 2 | 1 | 50.00 |
| remote_tasks | 4 | 3 | 25.00 |
| involved_sites | 3 | 3 | 0.00 |
| accessed_fragments | 7 | 4 | 42.86 |
| remote_rows_received | 173978 | 52359 | 69.90 |
| network_bytes_sent | 2874 | 2143 | 25.43 |
| network_bytes_received | 43289446 | 2455346 | 94.33 |
| total_network_bytes | 43292320 | 2457489 | 94.32 |
| execution_time_ms | 27856.310900000608 | 2261.9223999990936 | 91.88 |

Final optimized result and metrics (displayed sample):

```text
│ b.booking_id │ b.country │ s.adults │
├──────────────┼───────────┼──────────┤
│ 274          │ PRT       │ 3        │
│ 285          │ PRT       │ 3        │
│ 316          │ PRT       │ 3        │
│ 355          │ PRT       │ 4        │
│ 374          │ PRT       │ 3        │
│ 407          │ PRT       │ 3        │
│ 424          │ PRT       │ 3        │
│ 428          │ PRT       │ 3        │
│ 483          │ PRT       │ 3        │
│ 508          │ PRT       │ 3        │
Displayed 10 / 1311 rows
{
    'total_tasks': 4,
    'local_tasks': 1,
    'remote_tasks': 3,
    'involved_sites': [1, 2, 3],
    'accessed_fragments': ['BOOKING_1', 'STAY_DETAILS_1', 'STAY_DETAILS_2', 'STAY_DETAILS_3'],
    'remote_rows_received': 52359,
    'network_bytes_sent': 2143,
    'network_bytes_received': 2455346,
    'total_network_bytes': 2457489,
    'execution_time_ms': 1899.823900001138
}
```

## 7. Summary for documentation

| Test group | Recorded successful outcomes | Qualification |
|---|---:|---|
| PING/PONG | 6/6 | TCP request/response verified in every direction |
| Remote SQL | 3/3 | Execution and expected fragment access |
| Distributed SQL | 3/3 | Execution, row counts and expected task metrics |
| Coordinator rotation | 3/3 | Execution and equal row counts, not independent full-row comparison |
| Single-run comparisons | 6/6 | Baseline/optimized bag equivalence |
| Repeated benchmarks | 3/3 | Equivalent summaries; B01 invocation not pasted |
| Total | 24/24 | Count of recorded test outputs, not individual plan repetitions |

### Single-run optimization results

| Case | Result rows | Baseline bytes | Optimized bytes | Traffic reduction | Time reduction |
|---|---:|---:|---:|---:|---:|
| C01 | 48,590 | 17,167,246 | 0 | 100.00% | 93.75% |
| C02 | 4,789 | 19,571,099 | 0 | 100.00% | 99.13% |
| C03 | 2,097 | 21,039,641 | 0 | 100.00% | 99.05% |
| C04 | 12,129 | 17,167,246 | 984,107 | 94.27% | 86.80% |
| C05 | 62,816 | 19,571,099 | 4,051,847 | 79.30% | 50.98% |
| C06 | 1,311 | 43,292,320 | 2,457,488 | 94.32% | 90.15% |

Total across these six selected executions: 137,808,651 baseline bytes, 7,493,442 optimized bytes, 130,315,209 bytes saved (94.56%). Decimal MB uses 1,000,000 bytes. These are selected cases, not a universal workload guarantee. Zero bytes means no measured peer communication, not no local Oracle communication.

### Repeated benchmark comparison table

| Case | Baseline median (ms) | Optimized median (ms) | Time reduction | Speedup | Last-run traffic reduction |
|---|---:|---:|---:|---:|---:|
| B01 | 8,250.72 | 888.72 | 89.23% | 9.28x | 94.27% |
| B02 | 14,300.62 | 4,121.90 | 71.18% | 3.47x | 79.30% |
| B03 | 27,856.31 | 2,261.92 | 91.88% | 12.32x | 94.32% |

### Interpretation and outstanding evidence

- C05 retains all three sites and four BOOKING fragments while reducing network traffic by 79.30%; this demonstrates the contribution of selection/projection pushdown beyond fragment elimination.
- C06 reduces accessed physical fragments from seven to four. The optimizer still accesses all three STAY_DETAILS fragments; join-aware derived horizontal fragment pruning is not demonstrated.
- Vertical reconstruction is observed on Site 3, but single-vertical-fragment elimination is not demonstrated by these physical tests.
- Independent source-data correctness, final regression on the merged release, and system acceptance belong to FT09 and are not claimed here.
- Original terminal screenshots, raw ICMP/TCP test logs, exact test commit, complete result sets, and per-repetition benchmark metrics should be retained separately if available. No synthetic evidence has been added.

**End of FT08 evidence.**
