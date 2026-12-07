
# Distributed Query Engine Design

## 1. Overview

The Distributed Query Engine processes SQL queries
against a global relational schema and generates
distributed execution plans for three Oracle sites.

The engine separates logical query processing from
physical data execution and peer-to-peer communication.

Its primary objective is to reduce unnecessary fragment
access and intermediate data transmission while
preserving query semantics.

## 2. Global Database Schema

The global database consists of three relations:

- HOTEL
- BOOKING
- STAY_DETAILS

HOTEL is fully replicated across all three sites.

BOOKING uses mixed fragmentation, combining horizontal
fragmentation based on country and vertical
fragmentation at Site 3.

STAY_DETAILS uses derived horizontal fragmentation
based on its relationship with BOOKING.

## 3. Physical Data Distribution

| Site | Physical Relations |
|------|-------------------|
| Site 1 | HOTEL, BOOKING_1, STAY_DETAILS_1 |
| Site 2 | HOTEL, BOOKING_2, STAY_DETAILS_2 |
| Site 3 | HOTEL, BOOKING_3A, BOOKING_3B, STAY_DETAILS_3 |

BOOKING_1 contains bookings associated with Portugal.

BOOKING_2 contains bookings associated with the
United Kingdom, France, Spain, and Germany.

BOOKING_3 contains bookings associated with the
remaining countries and NULL country values.

BOOKING_3 is vertically fragmented into BOOKING_3A
and BOOKING_3B using booking_id as the reconstruction
key.

## 4. Query Processing Architecture

The query processing pipeline consists of:

1. SQL parsing
2. Semantic validation
3. Query decomposition
4. General query optimization
5. Data localization
6. Horizontal fragmentation reduction
7. Vertical fragmentation reduction
8. Physical SQL generation
9. Distributed execution plan generation

SQLGlot is used for SQL syntax parsing and abstract
syntax tree representation.

The distributed query processing and optimization
algorithms are implemented independently in Python.

## 5. Query Decomposition

The SQL statement is transformed into a relational
algebra query tree.

Supported logical operators include:

- RELATION
- SELECTION
- PROJECTION
- JOIN

The decomposition process preserves projection order,
relation aliases, predicate expressions, and join
conditions.

## 6. General Query Optimization

The engine applies rule-based optimization.

### 6.1 Selection Pushdown

Selection predicates are moved toward the relations
that provide their referenced attributes.

Conjunctive predicates may be separated into
independent conditions.

Disjunctive and negated predicates are preserved
unless a safe transformation is available.

### 6.2 Projection Pushdown

Projection pushdown reduces unnecessary attributes
in intermediate relations.

Attributes required by selection predicates and join
conditions are retained.

Duplicate final projection columns and row
multiplicities are preserved by the planning design.

## 7. Data Localization

Global relation nodes are replaced with physical
fragment reconstruction trees.

Horizontal fragments are reconstructed using UNION ALL.

Vertical fragments are reconstructed using INNER JOIN
on the shared primary key.

Replicated HOTEL relations are accessed locally at
the coordinating site.

## 8. Fragmentation Reduction

### 8.1 Horizontal Reduction

Horizontal reduction eliminates BOOKING fragments
that cannot satisfy the query predicate.

The algorithm evaluates possible SQL truth values:

- TRUE
- FALSE
- UNKNOWN

A fragment is eliminated only when the predicate
cannot evaluate to TRUE under the supported
fragmentation assumptions.

Unsupported predicate forms are handled conservatively.

### 8.2 Vertical Reduction

Vertical reduction identifies the attributes required
by projections, selections, and joins.

A vertical fragment may be eliminated when another
fragment contains all required attributes.

This optimization requires verified reconstruction
integrity and equal primary-key sets between
BOOKING_3A and BOOKING_3B.

The optimization is disabled by default.

## 9. Physical SQL Generation

Localized query trees are converted into Oracle SQL
statements assigned to their corresponding sites.

Intermediate column identities use the format:

    relation_alias.column_name

Quoted output identifiers preserve column identities
across distributed operations.

String literals are represented using bind variables
where applicable.

Vertical reconstruction may be executed directly at
Site 3 to avoid unnecessary distributed joins.

## 10. Execution Plan Generation

The engine produces two execution plans.

### 10.1 Baseline Plan

The baseline plan reconstructs global relations
without applying the implemented general optimization
and fragmentation reduction techniques.

### 10.2 Optimized Plan

The optimized plan applies selection pushdown,
projection pushdown, fragmentation reduction, and
eligible single-site physical execution.

Both plans contain SQL tasks and result assembly trees.

## 11. Public Integration Interface

The query engine provides:

    plan_query(
        sql,
        current_site,
        vertical_keys_verified=False
    )

The returned object contains:

- initial_tree
- optimized_general_tree
- localized_tree
- reduced_tree
- baseline_plan
- optimized_plan
- optimization_summary

The execution engine consumes the generated plans
through the shared execution plan contract.

## 12. Optimization Evaluation

Structural optimization metrics include:

- Total SQL tasks
- Local SQL tasks
- Remote SQL tasks
- Number of involved sites
- Number of accessed physical fragments

The reduction percentage is calculated as:

    Reduction = (Baseline - Optimized)
                / Baseline * 100

When the baseline value is zero, the reduction
percentage is not applicable.

Actual network traffic and execution time must be
measured by the distributed execution engine.

## 13. Testing and Validation

Testing covers:

- Metadata consistency
- SQL parsing and semantic validation
- Query decomposition
- General query optimization
- Data localization
- Horizontal and vertical reduction
- Physical SQL generation
- Execution plan validation
- Public interface integration
- Advanced semantic and security regression cases
- Advanced optimization regression cases

The combined repository regression test run on
2026-12-07 reported 570 passing tests.

This result does not replace Oracle runtime testing
or distributed result equivalence verification.

## 14. Current Limitations

The supported SQL scope excludes aggregation,
subqueries, outer joins, grouping, ordering, and
other advanced SQL expressions.

Horizontal reduction currently focuses on BOOKING.

Derived fragment pruning through distributed joins
is not implemented.

Vertical reduction requires verified data integrity.

Physical SQL execution, distributed result equivalence,
and actual network performance require three-site
integration testing.
