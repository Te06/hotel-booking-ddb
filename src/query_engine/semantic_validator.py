
"""Validate supported SQL syntax and global schema references."""

from sqlglot import exp

from .global_schema import (
    table_exists,
    column_exists,
)

from .sql_parser import parse_sql


class SemanticValidationError(ValueError):
    """Raised when SQL semantic validation fails."""


SUPPORTED_EXPRESSIONS = {
    exp.Select,
    exp.From,
    exp.Table,
    exp.TableAlias,
    exp.Identifier,
    exp.Column,
    exp.Star,
    exp.Where,
    exp.Join,
    exp.And,
    exp.Or,
    exp.Not,
    exp.Paren,
    exp.EQ,
    exp.NEQ,
    exp.GT,
    exp.GTE,
    exp.LT,
    exp.LTE,
    exp.Is,
    exp.Null,
    exp.Literal,
    exp.Neg,
}


COMPARISON_TYPES = (
    exp.EQ,
    exp.NEQ,
    exp.GT,
    exp.GTE,
    exp.LT,
    exp.LTE,
)


def is_scalar_operand(node):
    if isinstance(node, (exp.Column, exp.Literal, exp.Null)):
        return not isinstance(node.this, exp.Star)

    return (
        isinstance(node, exp.Neg)
        and isinstance(node.this, exp.Literal)
        and not node.this.is_string
    )


def validate_predicate(node):
    if isinstance(node, (exp.And, exp.Or)):
        validate_predicate(node.this)
        validate_predicate(node.expression)
        return

    if isinstance(node, (exp.Not, exp.Paren)):
        validate_predicate(node.this)
        return

    if isinstance(node, COMPARISON_TYPES):
        if (
            is_scalar_operand(node.this)
            and is_scalar_operand(node.expression)
        ):
            return

    if isinstance(node, exp.Is):
        if (
            is_scalar_operand(node.this)
            and isinstance(node.expression, exp.Null)
        ):
            return

    raise SemanticValidationError(
        f"Unsupported predicate: {node.sql()}"
    )


def validate_query(statement: exp.Select) -> dict:
    """Validate a parsed SELECT statement."""

    if not isinstance(statement, exp.Select):
        raise SemanticValidationError(
            "Only SELECT statements are supported."
        )

    allowed_select_args = {
        "expressions",
        "from_",
        "where",
        "joins",
    }

    for key, value in statement.args.items():
        if key not in allowed_select_args and value:
            raise SemanticValidationError(
                f"Unsupported SELECT clause: {key}"
            )

    for node in statement.walk():
        if type(node) not in SUPPORTED_EXPRESSIONS:
            raise SemanticValidationError(
                f"Unsupported SQL expression: "
                f"{type(node).__name__}"
            )

        if isinstance(node, exp.Identifier):
            if node.args.get("quoted"):
                raise SemanticValidationError(
                    "Quoted identifiers are not supported."
                )

    from_clause = statement.args.get("from_")

    if from_clause is None:
        raise SemanticValidationError(
            "FROM clause is required."
        )

    joins = statement.args.get("joins") or []
    source_tables = [from_clause.this]
    source_tables.extend(join.this for join in joins)

    relations = {}

    for table in source_tables:

        if not isinstance(table, exp.Table):
            raise SemanticValidationError(
                "Only global tables are supported."
            )

        if table.args.get("db") or table.args.get("catalog"):
            raise SemanticValidationError(
                "Qualified database names are not supported."
            )

        table_name = table.name.upper()

        if not table_exists(table_name):
            raise SemanticValidationError(
                f"Unknown global table: {table_name}"
            )

        alias = table.alias_or_name.lower()

        if alias in relations:
            raise SemanticValidationError(
                f"Duplicate relation alias: {alias}"
            )

        relations[alias] = table_name

    # Only explicit inner equijoins are supported.
    for join in joins:

        side = (join.side or "").upper()
        kind = (join.kind or "").upper()

        if side or kind not in ("", "INNER"):
            raise SemanticValidationError(
                "Only INNER JOIN is supported."
            )

        if join.args.get("method") or join.args.get("using"):
            raise SemanticValidationError(
                "Unsupported JOIN syntax."
            )

        condition = join.args.get("on")

        if (
            not isinstance(condition, exp.EQ)
            or not isinstance(condition.this, exp.Column)
            or not isinstance(condition.expression, exp.Column)
        ):
            raise SemanticValidationError(
                "JOIN requires a column equality predicate."
            )

        if (
            not condition.this.table
            or not condition.expression.table
            or condition.this.table.lower()
            == condition.expression.table.lower()
        ):
            raise SemanticValidationError(
                "JOIN requires columns from different "
                "qualified relations."
            )

    # Validate projection expressions.
    for item in statement.expressions:
        if not isinstance(item, (exp.Column, exp.Star)):
            raise SemanticValidationError(
                f"Unsupported projection: {item.sql()}"
            )

    # Validate WHERE predicate structure.
    where_clause = statement.args.get("where")

    if where_clause is not None:
        validate_predicate(where_clause.this)

    # Resolve column references.
    for column in statement.find_all(exp.Column):

        if column.args.get("db") or column.args.get("catalog"):
            raise SemanticValidationError(
                "Unsupported qualified column name."
            )

        qualifier = column.table.lower()
        column_name = column.name.lower()

        if qualifier and qualifier not in relations:
            raise SemanticValidationError(
                f"Unknown relation alias: {qualifier}"
            )

        if isinstance(column.this, exp.Star):
            if not qualifier:
                raise SemanticValidationError(
                    "Invalid qualified wildcard."
                )
            continue

        if qualifier:
            table_name = relations[qualifier]

            if not column_exists(table_name, column_name):
                raise SemanticValidationError(
                    f"Unknown column: "
                    f"{qualifier}.{column_name}"
                )

        else:
            matches = [
                alias
                for alias, table_name in relations.items()
                if column_exists(table_name, column_name)
            ]

            if not matches:
                raise SemanticValidationError(
                    f"Unknown column: {column_name}"
                )

            if len(matches) > 1:
                raise SemanticValidationError(
                    f"Ambiguous column: {column_name}"
                )

    # Each JOIN must connect the new table to an earlier table.
    available = {source_tables[0].alias_or_name.lower()}

    for join in joins:
        new_alias = join.this.alias_or_name.lower()
        condition = join.args["on"]

        qualifiers = {
            condition.this.table.lower(),
            condition.expression.table.lower(),
        }

        if (
            new_alias not in qualifiers
            or not (qualifiers - {new_alias}).issubset(available)
        ):
            raise SemanticValidationError(
                "JOIN references an unavailable relation."
            )

        available.add(new_alias)

    return {
        "relations": relations,
        "valid": True,
    }


def parse_and_validate(sql: str) -> exp.Select:
    """Parse SQL and validate its supported semantics."""

    statement = parse_sql(sql)
    validate_query(statement)

    return statement
