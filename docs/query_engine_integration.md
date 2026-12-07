
# Query Engine Integration Guide

## Public Interface

Import:

    from src.query_engine import plan_query

Signature:

    plan_query(
        sql: str,
        current_site: int,
        vertical_keys_verified: bool = False
    ) -> dict

## Returned Properties

- initial_tree
- optimized_general_tree
- localized_tree
- reduced_tree
- baseline_plan
- optimized_plan
- optimization_summary

## Usage

    result = plan_query(
        "SELECT booking_id FROM BOOKING WHERE country = 'GBR'",
        current_site=1
    )

    baseline = result["baseline_plan"]
    optimized = result["optimized_plan"]

## Execution Rules

The execution engine consumes the generated execution plans
using the shared execution plan contract.

All required SQL tasks must complete successfully before
returning a successful final query result.

## Column Naming

Intermediate column identities follow the format:

    relation_alias.column_name

Examples:

    booking.booking_id
    b.country
    s.booking_id
    s.adults

Oracle SQL tasks may use quoted output identifiers to preserve
these names.

The execution engine must preserve column names, ordering,
NULL values, and duplicate row multiplicities.

Duplicate final projection columns are allowed.

## Localization Metadata

Localized query trees may contain additional properties:

- logical_relation
- relation_alias

These properties preserve the origin and identity of physical
fragments during query processing.

## Vertical Fragment Reduction

Vertical fragment reduction is disabled by default.

The vertical_keys_verified parameter may be enabled only
after the database owner has verified reconstruction
correctness and primary-key set equality between BOOKING_3A
and BOOKING_3B.

The verification must remain valid for the current data state.

## Optimization Summary

The optimization summary contains structural plan statistics
and reduction percentages.

These statistics are not measurements of network traffic
or actual query execution time.

Runtime measurements must be collected by the execution engine.

## Error Handling

Invalid SQL, unsupported expressions, invalid schema references,
and invalid execution plans raise ValueError or its subclasses.

The CLI must report these errors without terminating the
peer service.

## Integration Status

The query planning interface is implemented.

Oracle execution, distributed networking, result equivalence,
runtime performance, and end-to-end correctness require
integration testing.
