
# Distributed Database Technical Specification

## 1. Project

Distributed Database Query Engine Service for Hotel Booking.

## 2. Architecture

Three-site peer-to-peer distributed database system.

Python provides query processing, networking and result assembly.

Oracle Database 21c provides local physical data storage
and SQL execution.

The user interface is terminal-based.

## 3. Global Relations

- HOTEL
- BOOKING
- STAY_DETAILS

## 4. Physical Data Allocation

| Relation | Site 1 | Site 2 | Site 3 |
|---|---|---|---|
| HOTEL | HOTEL | HOTEL | HOTEL |
| BOOKING | BOOKING_1 | BOOKING_2 | BOOKING_3A, BOOKING_3B |
| STAY_DETAILS | STAY_DETAILS_1 | STAY_DETAILS_2 | STAY_DETAILS_3 |

BOOKING_3 is a logical fragment and must not be queried
as a physical Oracle table.

## 5. Query Processing Pipeline

1. SQL parsing
2. Semantic validation
3. Query decomposition
4. General query tree optimization
5. Data localization
6. Horizontal fragmentation reduction
7. Vertical fragmentation reduction
8. Physical execution plan generation
9. Distributed execution
10. Result assembly
11. Optimization comparison

## 6. Supported SQL Scope

- SELECT
- FROM
- WHERE
- Column projection
- SELECT *
- Comparison predicates
- AND, OR, NOT
- Parenthesized predicates
- IS NULL and IS NOT NULL
- INNER JOIN with equality predicates

Unsupported SQL features must be rejected explicitly.

## 7. Module Ownership

Thach:

- src/query_engine/
- Query processing and optimization
- Physical execution plan generation

Quan:

- database/
- Oracle schema and constraints
- Data fragmentation and import
- Reconstruction correctness verification

Nguyen:

- src/network/
- src/execution/
- src/db_connector/
- src/cli/
- Distributed execution and result assembly
- Network communication
- Execution metrics and terminal presentation

## 8. Shared Contracts

- query_tree_contract.md
- execution_plan_contract.md
- query_result_contract.md
- communication_contract.md

## 9. Query Engine Integration Interface

The query engine exposes:

plan_query(sql: str, current_site: int) -> dict

The returned dictionary contains:

- initial_tree
- optimized_general_tree
- localized_tree
- reduced_tree
- baseline_plan
- optimized_plan
- optimization_summary

The execution engine consumes baseline_plan and optimized_plan
using the shared execution plan contract.

This interface is currently an implementation target.

## 10. Testing Requirements

- Unit testing
- Metadata consistency testing
- Query parsing and validation testing
- Fragmentation reduction testing
- Oracle reconstruction testing
- Peer-to-peer communication testing
- Distributed execution testing
- Baseline and optimized result equivalence testing
- Actual network traffic measurement

## 11. Development Workflow

- main: reviewed integration branch
- feat/query-engine: query engine development
- feat/database: database development
- feat/execution: networking and execution development

Changes to shared contracts require team coordination.
