
# Query Result and Metrics Contract

Contract Revision: 1.1
Protocol Version: 1.0
Status: Approved for Implementation

## 1. SQL Task Result

Each successful SQL task returns:

- task_id: string
- site_id: integer
- status: SUCCESS
- columns: ordered list of column names
- rows: list of ordered row values
- row_count: integer
- execution_time_ms: number

The number of values in each row must match the number
of output columns.

The row_count must equal the number of returned rows.

Rows must preserve duplicate records.

SQL NULL values are represented as JSON null.

Column names and ordering must match the SQL task's
output_columns contract.

## 2. Failed Task Result

Each failed SQL task returns:

- task_id: string
- site_id: integer
- status: ERROR
- error_code: string
- error_message: string

Error codes must follow Section 8 of this contract.

A failed task must not be treated as an empty
successful result.

## 3. Final Query Result

The final query result contains:

- columns: ordered list of output column names
- rows: list of ordered row values
- row_count: integer

Result assembly must preserve SQL bag semantics.

SQL three-valued logic must be respected when evaluating
predicates involving NULL values.

Duplicate final projection columns must be preserved.

Remote task values must be deserialized before result
assembly.

A failed required task causes the distributed query
to fail.

## 4. Execution Metrics

Each execution plan records:

- total_tasks
- local_tasks
- remote_tasks
- involved_sites
- accessed_fragments
- remote_rows_received
- network_bytes_sent
- network_bytes_received
- total_network_bytes
- execution_time_ms

Network traffic must be measured from actual
application-level P2P messages, including protocol framing.

Local Oracle execution must not be counted as P2P
network traffic.

Total network bytes are measured from the coordinator
perspective to avoid double-counting messages.

Total network bytes equal network_bytes_sent plus
network_bytes_received.

## 5. Optimization Comparison

Baseline and optimized plans must execute the same
logical query against an unchanged database state.

The comparison includes:

- Number of SQL tasks
- Number of involved sites
- Number of accessed physical fragments
- Remote rows received
- Total network bytes
- Execution time

Reduction percentage:

reduction = (baseline - optimized) / baseline * 100

If the baseline value is zero, the percentage is
undefined and must be displayed as N/A.

Final query results must be equivalent, including
duplicate row multiplicities, regardless of output
row ordering.

## 6. Serialization

### 6.1 General Rules

All network messages must use UTF-8 encoded JSON.

Serialization must preserve supported data types
and values.

Implicit conversion of unsupported values into
strings is prohibited.

NaN and Infinity are not supported.

Serialization must not modify the original task result.

Serialization is performed at the network boundary.

### 6.2 Native JSON Types

| Python Type | JSON Representation |
|---|---|
| None | null |
| bool | boolean |
| int | number |
| Finite float | number |
| str | string |
| list | array |
| dict | object |

Integer precision must be preserved.

Native JSON float support must not be used as a
replacement for Oracle NUMBER precision.

### 6.3 Typed JSON Values

Special scalar values must use a tagged JSON object
containing exactly two fields:

- *type*: supported type identifier
- value: encoded string value

The literal type key is "*type*", including both
asterisk characters.

Supported type identifiers:

- decimal
- date
- datetime

The legacy "__type__" key is not part of this revision.

### 6.4 Decimal

Python Decimal values must be encoded as strings.

Example:

    {"*type*": "decimal", "value": "125.7500"}

Decimal values must not be converted to float.

Precision and trailing zeros present in the original
Python Decimal value must be preserved.

Only finite Decimal values are supported.

### 6.5 Date

Python date values must use ISO 8601 date format.

Example:

    {"*type*": "date", "value": "2026-12-07"}

### 6.6 Datetime

Python datetime values must use ISO 8601 format.

Example:

    {"*type*": "datetime",
     "value": "2026-12-07T14:30:00.123456"}

Naive datetime values must remain naive.

Timezone-aware datetime values must preserve
their UTC offset.

A timezone must not be inferred automatically.

Python datetime precision is limited to microseconds.

Oracle timestamp precision beyond the supported
Python representation is outside the supported scope.

Timezone region information not preserved by the
Oracle driver is outside the supported scope.

### 6.7 Unsupported Values

Unsupported Python values must cause
SERIALIZATION_ERROR.

Unknown or malformed typed scalar objects must
cause DESERIALIZATION_ERROR.

Unsupported values must not be silently replaced
with NULL or converted into strings.

## 7. Deserialization and Oracle Type Mapping

### 7.1 Deserialization Rules

| Type Identifier | Python Reconstruction |
|---|---|
| decimal | Decimal(value) |
| date | date.fromisoformat(value) |
| datetime | datetime.fromisoformat(value) |

Type identifiers and encoded values must be
strictly validated.

Typed scalar objects are reserved for supported
data values in result rows and SQL parameters.

Ordinary protocol envelope objects must retain
their normal JSON structure.

Arbitrary Python object reconstruction is prohibited.

### 7.2 Oracle Type Mapping

| Oracle Type | Python Representation |
|---|---|
| NUMBER | Decimal |
| VARCHAR2 | str |
| CHAR | str |
| DATE | datetime |
| TIMESTAMP | datetime |
| SQL NULL | None |

Oracle NUMBER values must be fetched using
python-oracledb decimal fetching support.

The Oracle connector must enable fetch_decimals=True
or equivalent supported decimal fetching behavior.

Oracle NUMBER must not pass through float before
conversion to Decimal.

Oracle DATE must preserve both date and time.

Oracle TIMESTAMP must preserve supported
fractional-second precision.

Unsupported Oracle types must be rejected explicitly.

### 7.3 Local and Remote Consistency

The Local Executor returns native Python values.

Serialization occurs at the network boundary.

The Remote Executor must deserialize supported
typed values before result assembly.

Local and remote results must use equivalent
native Python value types.

Numeric comparisons must not introduce unnecessary
floating-point conversion.

Result assembly must preserve supported SQL
comparison semantics and NULL behavior.

## 8. Standard Error Codes

| Error Code | Description |
|---|---|
| INVALID_REQUEST | Invalid request payload |
| INVALID_TASK | Invalid SQL task structure |
| UNSUPPORTED_SQL | SQL outside the supported scope |
| SQL_NOT_AUTHORIZED | SQL is not authorized |
| DB_CONFIG_ERROR | Invalid database configuration |
| DB_CONNECTION_ERROR | Oracle connection failure |
| SQL_EXECUTION_ERROR | Oracle query execution failure |
| SERIALIZATION_ERROR | Failed value serialization |
| DESERIALIZATION_ERROR | Failed value deserialization |
| NETWORK_ERROR | Peer communication failure |
| TIMEOUT | Connection or execution timeout |
| PROTOCOL_ERROR | Communication protocol violation |
| NOT_IMPLEMENTED | Feature is not implemented |
| INTERNAL_ERROR | Unexpected internal failure |

Detailed Oracle error information must remain in
local diagnostic logs and be mapped to the shared
error codes for network transmission.

Network error messages must not expose credentials,
connection secrets, or sensitive configuration.

## 9. Remote Execution Requirements

The remote execution workflow consists of:

1. Validate the incoming request.
2. Validate the SQL task.
3. Authorize the SQL statement.
4. Deserialize supported SQL parameter values.
5. Execute the task using the local Oracle connector.
6. Validate the task result.
7. Serialize the task result at the network boundary.
8. Return the response using the communication protocol.
9. Validate the response at the coordinator.
10. Deserialize supported typed values.
11. Pass native Python values to result assembly.

Task identifiers, request identifiers, and site
identifiers must remain consistent with the
original request.

A failed required remote task must propagate an
explicit error to the coordinator.

Partial successful results must not be reported
as a complete successful distributed query.

## 10. Acceptance Testing

The implementation must include tests covering:

- NULL round-trip preservation
- Integer precision preservation
- Decimal precision preservation
- Decimal trailing-zero preservation
- Oracle NUMBER fetching behavior
- Date round-trip preservation
- Oracle DATE time-component preservation
- Datetime round-trip preservation
- Fractional-second preservation
- Supported timezone offset preservation
- Unicode string preservation
- Duplicate row preservation
- Invalid type identifier rejection
- Malformed typed value rejection
- NaN and Infinity rejection
- Unsupported value rejection
- SQL task result validation
- Error response propagation
- Local and remote result type consistency
- Protocol framing compatibility
- Message validation compatibility

## 11. Version Compatibility

The communication protocol remains version 1.0.

This document defines Query Result Contract revision 1.1.

All three sites must implement the same serialization
contract before remote SQL execution is enabled.

Mixed legacy and revision 1.1 codecs are unsupported.

Contract revision 1.1 does not add a new field to the
existing communication envelope.

## 12. Approval and Implementation Status

The serialization strategy, Oracle type mapping,
type identifiers, error codes, and protocol version
have been agreed by the Query Engine and Execution
Engine owners.

The contract is approved for implementation.

Codec migration and Oracle runtime verification
remain required before three-site remote execution
is considered validated.
