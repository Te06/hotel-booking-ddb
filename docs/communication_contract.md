
# Configuration and Communication Contract

## 1. Distributed Architecture

The system uses three peer-to-peer database sites.

Any site can initiate a distributed query and act as
the coordinator.

Each site contains:

- Local Oracle database
- Query engine
- TCP server
- TCP client
- Execution engine
- Command-line interface

## 2. Site Allocation

| Site | Member | Default TCP Port |
|---|---|---|
| 1 | Thach | 9001 |
| 2 | Quan | 9002 |
| 3 | Nguyen | 9003 |

IP addresses are configurable.

Oracle connection settings are local to each site.

## 3. Transport Protocol

- TCP/IP
- UTF-8 encoded JSON
- Length-prefixed message framing
- Four-byte unsigned big-endian payload length
- Configurable connection and read timeouts
- Configurable maximum message size

TCP messages must not assume that a single recv call
returns the complete payload.

## 4. Request Envelope

Each request contains:

- protocol_version
- request_id
- message_type
- sender_site
- target_site
- payload

Supported request types:

- PING
- EXECUTE_SQL

An EXECUTE_SQL payload contains a SQL task defined in
execution_plan_contract.md.

## 5. Response Envelope

Each response contains:

- protocol_version
- request_id
- message_type
- sender_site
- target_site
- payload

Supported response types:

- PONG
- SQL_RESULT
- ERROR

The response request_id must match the original request.

## 6. Error Handling

The system must detect and report:

- Connection failures
- Connection timeouts
- Invalid message framing
- Invalid JSON messages
- Invalid site identifiers
- Unsupported message types
- Oracle execution errors

Failed remote tasks must not silently return empty results.

## 7. Security

Only approved peer sites may communicate with the service.

Incoming SQL tasks must be validated independently.

Only authorized read-only queries may be executed through
the distributed query service.

Oracle connections used for distributed queries should have
the minimum required read permissions.

Database credentials must not be committed to GitHub.

The TCP service is intended for a controlled private network
and must not be exposed directly to the public Internet.

## 8. Protocol Version

Initial protocol version: 1.0
