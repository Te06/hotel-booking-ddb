
"""Convert validated SQL into relational algebra query trees."""

from sqlglot import exp

from .semantic_validator import parse_and_validate
from .global_schema import get_columns

from .query_tree import (
    relation_node,
    selection_node,
    projection_node,
    join_node,
    validate_tree,
)


def build_relation(table: exp.Table) -> dict:
    """Create a global relation node from an SQL table."""

    return relation_node(
        table_name=table.name,
        alias=table.alias or None,
    )


def expand_projection(statement: exp.Select) -> list[str]:
    """Expand wildcard projections into ordered attributes."""

    from_clause = statement.args["from_"]

    tables = [from_clause.this]

    for join in statement.args.get("joins") or []:
        tables.append(join.this)

    attributes = []

    for item in statement.expressions:

        if isinstance(item, exp.Star):

            for table in tables:
                columns = get_columns(table.name)

                if len(tables) == 1:
                    attributes.extend(columns)
                else:
                    attributes.extend(
                        f"{table.alias_or_name}.{column}"
                        for column in columns
                    )

        elif (
            isinstance(item, exp.Column)
            and isinstance(item.this, exp.Star)
        ):

            for table in tables:
                if table.alias_or_name.lower() == item.table.lower():
                    attributes.extend(
                        f"{item.table}.{column}"
                        for column in get_columns(table.name)
                    )

        else:
            attributes.append(
                item.sql(dialect="oracle")
            )

    return attributes


def decompose_query(sql: str) -> dict:
    """Convert SQL into an initial general query tree."""

    statement = parse_and_validate(sql)

    from_clause = statement.args["from_"]

    tree = build_relation(from_clause.this)

    # Build JOIN operations.
    for join in statement.args.get("joins") or []:

        right = build_relation(join.this)

        condition = join.args["on"].sql(
            dialect="oracle"
        )

        tree = join_node(
            tree,
            right,
            condition,
        )

    # Build SELECTION operation.
    where_clause = statement.args.get("where")

    if where_clause is not None:

        condition = where_clause.this.sql(
            dialect="oracle"
        )

        tree = selection_node(
            condition,
            tree,
        )

    # Build PROJECTION operation.
    attributes = expand_projection(statement)

    tree = projection_node(
        attributes,
        tree,
    )

    errors = validate_tree(tree)

    if errors:
        raise ValueError(
            "Invalid query tree: "
            + "; ".join(errors)
        )

    return tree
