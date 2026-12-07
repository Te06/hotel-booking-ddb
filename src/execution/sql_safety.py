"""Fail-closed Oracle SELECT subset; canonical SQL is executed, never raw SQL."""

from dataclasses import dataclass
import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel, SqlglotError
from sqlglot.tokens import TokenType

from src.query_engine.execution_plan import create_sql_task
from src.query_engine.fragmentation import FRAGMENTATION, get_physical_fragments


class TaskValidationError(ValueError):
    def __init__(self, code, message):
        self.error_code = code
        self.error_message = message
        super().__init__(message)


@dataclass(frozen=True)
class ValidatedTask:
    task: dict
    sql: str


ALLOWED_NODES = {
    exp.Select, exp.From, exp.Table, exp.TableAlias, exp.Identifier, exp.Column,
    exp.Star, exp.Alias, exp.Join, exp.Where, exp.And, exp.Or, exp.Not,
    exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Is, exp.Null,
    exp.Paren, exp.Literal, exp.Placeholder, exp.Neg, exp.In, exp.Subquery,
}


def local_fragments(site_id):
    return {fragment["name"] for relation in FRAGMENTATION
            for fragment in get_physical_fragments(relation)
            if fragment["site_id"] == site_id}


def _identifier(node):
    if not isinstance(node, exp.Identifier):
        return None
    return node.this if node.args.get("quoted") else node.this.upper()


def _deny():
    raise TaskValidationError("SQL_NOT_AUTHORIZED", "SQL is outside the authorized local SELECT scope")


def _equijoin(condition):
    if isinstance(condition, exp.Paren):
        return _equijoin(condition.this)
    if isinstance(condition, exp.And):
        return _equijoin(condition.this) and _equijoin(condition.expression)
    return (isinstance(condition, exp.EQ) and isinstance(condition.this, exp.Column)
            and isinstance(condition.expression, exp.Column))


def validate_local_task(task, current_site, username):
    if type(current_site) is not int or current_site not in (1, 2, 3):
        raise TaskValidationError("INVALID_TASK", "Invalid local execution site")
    try:
        if not isinstance(task, dict) or not isinstance(task["parameters"], dict):
            raise ValueError
        clean = create_sql_task(**{key: task[key] for key in (
            "task_id", "site_id", "sql", "parameters", "fragments", "output_columns")})
    except (KeyError, TypeError, ValueError):
        raise TaskValidationError("INVALID_TASK", "Invalid SQL task structure") from None
    if clean["site_id"] != current_site:
        raise TaskValidationError("TASK_SITE_MISMATCH", "SQL task does not belong to the local site")
    allowed = local_fragments(current_site)
    declared = set(clean["fragments"])
    if not declared <= allowed:
        _deny()
    try:
        # Avoid SQLGlot's command fallback (which can log the supplied SQL).
        # This token check is only a prefilter; the full AST allowlist follows.
        tokens = sqlglot.Dialect.get_or_raise("oracle").tokenize(clean["sql"])
        if not tokens or tokens[0].token_type != TokenType.SELECT:
            _deny()
        statements = sqlglot.parse(clean["sql"], read="oracle", error_level=ErrorLevel.RAISE)
    except TaskValidationError:
        raise
    except (SqlglotError, RecursionError, ValueError):
        raise TaskValidationError("SQL_SYNTAX_ERROR", "Invalid Oracle SELECT syntax") from None
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        _deny()
    tree = statements[0]
    if any(type(node) not in ALLOWED_NODES for node in tree.walk()):
        _deny()
    for select in tree.find_all(exp.Select):
        if select.args.get("from_") is None:
            _deny()
    for subquery in tree.find_all(exp.Subquery):
        # The official planner compiles single-site projection, selection and
        # joins into nested FROM/JOIN SELECTs. Predicate/scalar subqueries and
        # CTEs remain outside the permitted scope. Every nested node and base
        # table is checked by the same allowlists below.
        if (not isinstance(subquery.parent, (exp.From, exp.Join))
                or not isinstance(subquery.this, exp.Select)
                or not subquery.alias):
            _deny()
    referenced = set()
    for table in tree.find_all(exp.Table):
        name = _identifier(table.this)
        if name not in allowed or table.args.get("catalog"):
            _deny()
        owner = table.args.get("db")
        if owner is not None and _identifier(owner) != username.upper():
            _deny()
        referenced.add(name)
        # Bind every table reference to the authenticated project schema.
        table.set("db", exp.to_identifier(username.upper(), quoted=True))
    if referenced != declared:
        _deny()
    for column in tree.find_all(exp.Column):
        if column.args.get("db") or column.args.get("catalog"):
            _deny()
        if column.name.upper() in {"NEXTVAL", "CURRVAL"}:
            _deny()
    for join in tree.find_all(exp.Join):
        condition = join.args.get("on")
        if (join.args.get("side") or join.args.get("method")
                or join.args.get("kind") not in (None, "", "INNER")
                or not _equijoin(condition)):
            _deny()
    placeholders = set()
    for placeholder in tree.find_all(exp.Placeholder):
        name = placeholder.this
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
            _deny()
        placeholders.add(name)
    if set(clean["parameters"]) != placeholders:
        raise TaskValidationError("DB_BIND_ERROR", "Bind parameters do not match the SQL placeholders")
    try:
        sql = tree.sql(dialect="oracle", comments=False, unsupported_level=ErrorLevel.RAISE)
    except SqlglotError:
        _deny()
    return ValidatedTask(clean, sql)
