
# Configuration and Communication Contract

Contract Revision: 1.1
Protocol Version: 1.0
Status: Approved for Implementation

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

Local configuration files containing database
credentials must not be committed to GitHub.

## 3. Transport Protocol

- TCP/IP
- UTF-8 encoded JSON
- Length-prefixed message framing
- Four-byte unsigned big-endian payload length
- Configurable connection and read timeouts
- Configurable maximum message size

TCP messages must not assume that a single recv call
returns the complete payload.

The message length represents the encoded JSON
payload size in bytes.

The four-byte framing header is not included in
the payload length value.

Malformed frames and payloads exceeding the configured
maximum message size must be rejected.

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

The receiving site must validate the envelope,
target site, task identity, task structure,
SQL authorization, and supported parameter values.

The target site must match the receiving peer.

The SQL task site_id must match the receiving site.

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

Response sender_site and target_site must correspond
to the original request.

SQL_RESULT payloads must follow the SQL task result
structures defined in query_result_contract.md.

Task-level failures must use the failed SQL task
result structure.

Protocol-level or request-level failures may use
the ERROR response type.

A failure response must never be interpreted as
a successful empty result.

## 6. Error Handling

The system must detect and report:

- Connection failures
- Connection timeouts
- Invalid message framing
- Invalid JSON messages
- Invalid site identifiers
- Unsupported message types
- Invalid SQL tasks
- Unauthorized SQL statements
- Invalid database configuration
- Oracle connection errors
- Oracle execution errors
- Serialization errors
- Deserialization errors

The shared error codes are:

- INVALID_REQUEST
- INVALID_TASK
- UNSUPPORTED_SQL
- SQL_NOT_AUTHORIZED
- DB_CONFIG_ERROR
- DB_CONNECTION_ERROR
- SQL_EXECUTION_ERROR
- SERIALIZATION_ERROR
- DESERIALIZATION_ERROR
- NETWORK_ERROR
- TIMEOUT
- PROTOCOL_ERROR
- NOT_IMPLEMENTED
- INTERNAL_ERROR

Error code definitions are maintained in
query_result_contract.md.

Detailed Oracle errors must remain in local
diagnostic logs.

Errors transmitted over the network must not expose
database credentials or sensitive configuration.

Failed remote tasks must not silently return
empty results.

If a valid response cannot be transmitted, the
coordinator must report the corresponding local
network, timeout, or protocol failure.

## 7. Security

Only approved peer sites may communicate with
the service.

Incoming SQL tasks must be validated independently.

Only authorized read-only queries may be executed
through the distributed query service.

Oracle connections used for distributed queries
should have the minimum required read permissions.

Database credentials must not be committed to GitHub.

The TCP service is intended for a controlled private
network and must not be exposed directly to the
public Internet.

## 8. Protocol Version

Communication protocol version: 1.0

The existing framing format and envelope structure
remain unchanged.

Query Result Contract revision: 1.1

The contract revision is a documentation and
implementation compatibility requirement.

It does not introduce a new protocol envelope field.

All three sites must run compatible implementations
before remote SQL execution is enabled.

Mixed legacy and revision 1.1 codecs are unsupported.

## 9. Typed JSON Serialization

Network data serialization must follow
query_result_contract.md revision 1.1.

The supported typed scalar representation is:

    {"*type*": "decimal", "value": "125.7500"}

The literal type key is "*type*".

Supported type identifiers:

- decimal
- date
- datetime

The legacy "__type__" key is unsupported.

SQL NULL values use JSON null.

Serialization is performed before UTF-8 encoding
and message framing.

The receiving peer must decode the framed UTF-8
JSON payload and validate its structure.

Supported typed scalar values must be deserialized
before SQL execution or result assembly, as applicable.

The serializer must preserve native JSON values and
normal protocol envelope objects.

Unsupported or malformed typed values must be
rejected explicitly.

## 10. Execution Integration

The Local Executor returns native Python values.

The network codec converts supported data values
into JSON-compatible representations.

The Remote Executor restores supported native Python
values before passing task results to result assembly.

Remote execution must preserve task identity, site
identity, column ordering, row counts, NULL values,
and duplicate row multiplicities.

All required tasks must succeed before a distributed
query is reported as successful.

## 11. Network Metrics

Application-level P2P traffic must include both
the framing header and encoded payload bytes.

Traffic must be measured from the coordinator
perspective to prevent double-counting.

Local Oracle database operations are excluded from
P2P network traffic.

Network metrics must represent actual transmitted
and received bytes rather than estimated JSON sizes.

## 12. Integration Acceptance

Before three-site remote execution is enabled:

- All sites must use compatible protocol implementations.
- All sites must use Query Result Contract revision 1.1.
- Typed JSON round-trip tests must pass.
- Message validation tests must pass.
- Framing compatibility tests must pass.
- Oracle connector runtime tests must pass.
- Local and remote result types must be consistent.
- Error response propagation must be verified.

The contract is approved for implementation.

Runtime integration remains subject to validation.
