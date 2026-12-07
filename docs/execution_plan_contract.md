
# Execution Plan Contract

## 1. Purpose

The execution plan defines how distributed SQL queries are executed
across three peer-to-peer database sites.

## 2. Plan Structure

Each execution plan contains:

- plan_type: BASELINE or OPTIMIZED
- coordinator_site: Integer 1, 2, or 3
- tasks: List of SQL execution tasks
- result_tree: Result assembly tree

Any site can act as the query coordinator.

## 3. SQL Task Structure

| Property | Type |
|---|---|
| task_id | string |
| site_id | integer |
| sql | string |
| parameters | dictionary |
| fragments | list of strings |
| output_columns | list of strings |

Task identifiers must be unique within an execution plan.

All fragments referenced by a task must be available at its assigned site.

A task may access multiple physical fragments at the same site.

SQL parameters must be passed to Oracle using bind variables.

## 4. Result Assembly Nodes

| Node Type | Required Properties | Children |
|---|---|---|
| TASK_RESULT | task_id | 0 |
| UNION_ALL | None | At least 2 |
| JOIN | join_type, condition | 2 |
| SELECTION | condition | 1 |
| PROJECTION | attributes | 1 |
| EMPTY | columns | 0 |

UNION_ALL must preserve duplicate rows.

JOIN currently supports INNER JOIN only.

TASK_RESULT references an existing SQL task.

EMPTY represents an empty result with known output columns.

## 5. Execution Responsibilities

The query engine is responsible for:

- Generating execution plans.
- Generating physical SQL tasks.
- Assigning tasks to sites.
- Defining result assembly operations.

The execution engine is responsible for:

- Executing local SQL tasks.
- Dispatching remote SQL tasks.
- Receiving task results.
- Assembling intermediate results.
- Returning the final query result.
- Measuring execution time and network traffic.

## 6. Validation

Execution plans must pass validate_execution_plan before execution.

Structural validation alone does not guarantee SQL safety or semantic
correctness.

The execution layer must enforce read-only SQL execution and validate
incoming requests independently.

## 7. Contract Status

Status: Initial integration contract.

Result column resolution, SQL NULL semantics, wire protocol,
result serialization, and execution metrics will be finalized in
subsequent integration contracts.
