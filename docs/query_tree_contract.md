
# Query Tree Contract

## 1. Purpose

The Query Tree Contract defines the common representation of relational
algebra operations used by the distributed query engine, optimizer,
execution planner, and terminal interface.

## 2. Data Representation

Query trees are represented as nested Python dictionaries that support
JSON serialization.

Every node must contain a `type` property.

Operator nodes contain a `children` list representing their input nodes.

## 3. Supported Node Types

| Node Type | Required Properties | Children |
|---|---|---|
| RELATION | name | 0 |
| FRAGMENT | name, site_id | 0 |
| SELECTION | condition | 1 |
| PROJECTION | attributes | 1 |
| JOIN | join_type, condition | 2 |
| UNION_ALL | None | At least 2 |
| EMPTY | columns | 0 |

## 4. Node Definitions

### RELATION

Represents a global relation before data localization.

Optional property: alias.

### FRAGMENT

Represents a physical database fragment.

Valid site identifiers are integer values 1, 2, and 3.

### SELECTION

Represents a filtering operation.

The condition property contains a non-empty SQL predicate.

### PROJECTION

Represents attribute selection.

The attributes property contains a non-empty ordered list of attributes.

### JOIN

Represents an inner join between two input relations.

The join_type property must be INNER.

The condition property contains the join predicate.

The deprecated join_key property must not be used.

### UNION_ALL

Combines the results of two or more input relations while preserving
duplicate rows.

### EMPTY

Represents an empty relation.

The columns property describes the expected output columns.

## 5. Validation

The validate_tree function recursively validates the structural
correctness of a query tree.

An empty error list indicates that no structural errors were detected.

Structural validation does not guarantee semantic SQL correctness.

## 6. Integration Rules

- All modules must use the same supported node types.
- Query trees must support JSON serialization.
- Child ordering must be preserved.
- Physical fragments must include valid site identifiers.
- JOIN nodes must use the condition property.
- Global relations must be localized before physical execution.
- Query trees must be structurally valid before being passed to
  subsequent query processing stages.

## 7. Known Limitations

SQL predicate validation, attribute resolution, output schema
compatibility, alias preservation during localization, and physical
execution correctness are handled in subsequent implementation stages.
