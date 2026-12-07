
# Query Result and Metrics Contract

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

A failed task must not be treated as an empty successful result.

## 3. Final Query Result

The final query result contains:

- columns: ordered list of output column names
- rows: list of ordered row values
- row_count: integer

Result assembly must preserve SQL bag semantics.

SQL three-valued logic must be respected when evaluating
predicates involving NULL values.

A failed required task causes the distributed query to fail.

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

Network traffic must be measured from actual application-level
P2P messages, including protocol framing.

Local Oracle execution must not be counted as P2P network traffic.

Total network bytes are measured from the coordinator perspective
to avoid double-counting messages.

## 5. Optimization Comparison

Baseline and optimized plans must execute the same logical query
against an unchanged database state.

The comparison includes:

- Number of SQL tasks
- Number of involved sites
- Number of accessed physical fragments
- Remote rows received
- Total network bytes
- Execution time

Reduction percentage:

reduction = (baseline - optimized) / baseline * 100

If the baseline value is zero, the percentage is undefined
and must be displayed as N/A.

Final query results must be equivalent, including duplicate
row multiplicities, regardless of output row ordering.

## 6. Serialization

All network messages must support JSON serialization.

Oracle-specific values must be converted using an agreed
lossless serialization strategy where required.

Numeric precision must not be silently discarded.
