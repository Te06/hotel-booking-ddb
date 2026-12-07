
"""Parse SQL queries using SQLGlot."""

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


class SQLParserError(ValueError):
    """Raised when SQL parsing fails."""


def parse_sql(sql: str) -> exp.Select:
    """Parse a single SELECT statement."""

    if not isinstance(sql, str) or not sql.strip():
        raise SQLParserError("SQL query cannot be empty.")

    try:
        statements = sqlglot.parse(sql, read="oracle")

    except ParseError as error:
        raise SQLParserError(
            f"Invalid SQL syntax: {error}"
        ) from error

    if len(statements) != 1:
        raise SQLParserError(
            "Exactly one SQL statement is required."
        )

    statement = statements[0]

    if not isinstance(statement, exp.Select):
        raise SQLParserError(
            "Only SELECT statements are supported."
        )

    return statement
