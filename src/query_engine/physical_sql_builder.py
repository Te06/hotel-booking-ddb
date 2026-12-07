
"""Generate physical Oracle SQL from localized query trees."""

from sqlglot import exp

from .fragmentation import get_physical_fragments
from .general_optimizer import parse_expression
from .vertical_reducer import is_vertical_reconstruction_join


def quote_identifier(value: str) -> str:
    """Quote an Oracle output identifier."""
    return '"' + value.replace('"', '""') + '"'


def get_fragment_columns(node: dict) -> list[str]:

    relation = node["logical_relation"]

    for fragment in get_physical_fragments(relation):

        if (
            fragment["name"] == node["name"]
            and fragment["site_id"] == node["site_id"]
        ):
            return fragment["columns"]

    raise ValueError(
        f"Unknown fragment: {node['name']}"
    )


def resolve_column(column, available: list[str]) -> str:

    name = column.name.lower()
    qualifier = column.table.lower()

    if qualifier:
        matches = [
            item for item in available
            if item.lower() == f"{qualifier}.{name}"
        ]
    else:
        matches = [
            item for item in available
            if item.rsplit(".", 1)[-1].lower() == name
        ]

    # Duplicate projected columns may share the same identity.
    matches = list(dict.fromkeys(matches))

    if len(matches) != 1:
        raise ValueError(
            f"Cannot resolve column: {column.sql()}"
        )

    return matches[0]


def resolve_attribute(
    attribute: str,
    available: list[str],
) -> str:

    expression = parse_expression(attribute)

    if not isinstance(expression, exp.Column):
        raise ValueError(
            f"Unsupported attribute: {attribute}"
        )

    return resolve_column(expression, available)


def get_output_columns(tree: dict) -> list[str]:

    node_type = tree["type"]

    if node_type == "FRAGMENT":

        alias = tree["relation_alias"]

        return [
            f"{alias}.{column}"
            for column in get_fragment_columns(tree)
        ]

    if node_type == "EMPTY":
        return tree["columns"].copy()

    if node_type == "SELECTION":
        return get_output_columns(
            tree["children"][0]
        )

    if node_type == "PROJECTION":

        available = get_output_columns(
            tree["children"][0]
        )

        return [
            resolve_attribute(attribute, available)
            for attribute in tree["attributes"]
        ]

    if node_type == "JOIN":

        left, right = tree["children"]

        columns = (
            get_output_columns(left)
            + get_output_columns(right)
        )

        if is_vertical_reconstruction_join(tree):
            return list(dict.fromkeys(columns))

        if len(columns) != len(set(columns)):
            raise ValueError(
                "Ambiguous intermediate JOIN columns."
            )

        return columns

    if node_type == "UNION_ALL":

        schemas = [
            get_output_columns(child)
            for child in tree["children"]
        ]

        if any(
            schema != schemas[0]
            for schema in schemas[1:]
        ):
            raise ValueError(
                "Incompatible UNION ALL schemas."
            )

        return schemas[0]

    raise ValueError(
        f"Unsupported physical node: {node_type}"
    )


def collect_fragments(tree: dict) -> list[dict]:

    if tree["type"] == "FRAGMENT":
        return [tree]

    fragments = []

    for child in tree.get("children", []):
        fragments.extend(
            collect_fragments(child)
        )

    return fragments


def normalize_predicate(
    condition: str,
    available: list[str],
) -> str:

    expression = parse_expression(condition)

    def transform(node):

        if isinstance(node, exp.Column):

            resolved = resolve_column(
                node, available
            )

            alias, name = resolved.rsplit(".", 1)

            return exp.column(
                name,
                table=alias,
            )

        return node

    return expression.transform(transform).sql(
        dialect="oracle"
    )


class PhysicalSQLBuilder:
    """Compile a single-site subtree into Oracle SQL."""

    def __init__(self):
        self.parameters = {}

    def compile_predicate(
        self,
        condition: str,
        column_sources: dict,
    ) -> str:

        expression = parse_expression(condition)

        def transform(node):

            if isinstance(node, exp.Column):

                resolved = resolve_column(
                    node,
                    list(column_sources),
                )

                source = column_sources[resolved]

                return exp.Column(
                    this=exp.Identifier(
                        this=resolved,
                        quoted=True,
                    ),
                    table=exp.Identifier(
                        this=source,
                        quoted=False,
                    ),
                )

            # Bind user-provided string values.
            if (
                isinstance(node, exp.Literal)
                and node.is_string
            ):

                key = f"p{len(self.parameters) + 1}"

                self.parameters[key] = node.this

                return exp.Placeholder(this=key)

            return node

        return expression.transform(transform).sql(
            dialect="oracle"
        )

    def compile(self, tree: dict) -> tuple[str, list[str]]:

        node_type = tree["type"]

        # Physical table scan
        if node_type == "FRAGMENT":

            alias = tree["relation_alias"]
            name = tree["name"]

            columns = get_fragment_columns(tree)

            expressions = [
                f"{column} AS "
                f"{quote_identifier(f'{alias}.{column}')}"
                for column in columns
            ]

            sql = (
                f"SELECT {', '.join(expressions)} "
                f"FROM {name}"
            )

            return sql, get_output_columns(tree)

        # Vertical reconstruction at Site 3
        if is_vertical_reconstruction_join(tree):

            left, right = tree["children"]

            left_sql, left_columns = self.compile(left)
            right_sql, right_columns = self.compile(right)

            alias = left["relation_alias"]
            key = quote_identifier(
                f"{alias}.booking_id"
            )

            expressions = ["l.*"]

            expressions.extend(
                f"r.{quote_identifier(column)}"
                for column in right_columns
                if column not in left_columns
            )

            sql = (
                f"SELECT {', '.join(expressions)} "
                f"FROM ({left_sql}) l "
                f"INNER JOIN ({right_sql}) r "
                f"ON l.{key} = r.{key}"
            )

            return sql, get_output_columns(tree)

        # Selection
        if node_type == "SELECTION":

            child_sql, columns = self.compile(
                tree["children"][0]
            )

            sources = {
                column: "q"
                for column in columns
            }

            predicate = self.compile_predicate(
                tree["condition"],
                sources,
            )

            sql = (
                f"SELECT q.* FROM ({child_sql}) q "
                f"WHERE {predicate}"
            )

            return sql, columns

        # Projection
        if node_type == "PROJECTION":

            child_sql, columns = self.compile(
                tree["children"][0]
            )

            projected = [
                resolve_attribute(attribute, columns)
                for attribute in tree["attributes"]
            ]

            if len(projected) != len(set(projected)):
                raise ValueError(
                    "Duplicate intermediate SQL columns."
                )

            expressions = [
                f"q.{quote_identifier(column)}"
                for column in projected
            ]

            sql = (
                f"SELECT {', '.join(expressions)} "
                f"FROM ({child_sql}) q"
            )

            return sql, projected

        # General local inner join
        if node_type == "JOIN":

            left, right = tree["children"]

            left_sql, left_columns = self.compile(left)
            right_sql, right_columns = self.compile(right)

            if set(left_columns) & set(right_columns):
                raise ValueError(
                    "Ambiguous local JOIN columns."
                )

            sources = {
                column: "l"
                for column in left_columns
            }

            sources.update({
                column: "r"
                for column in right_columns
            })

            predicate = self.compile_predicate(
                tree["condition"],
                sources,
            )

            sql = (
                f"SELECT l.*, r.* "
                f"FROM ({left_sql}) l "
                f"INNER JOIN ({right_sql}) r "
                f"ON {predicate}"
            )

            return sql, left_columns + right_columns

        raise ValueError(
            f"Cannot compile node: {node_type}"
        )


def build_physical_sql(tree: dict) -> dict:

    fragments = collect_fragments(tree)

    sites = {
        fragment["site_id"]
        for fragment in fragments
    }

    if len(sites) != 1:
        raise ValueError(
            "Physical SQL must execute at exactly one site."
        )

    builder = PhysicalSQLBuilder()

    sql, columns = builder.compile(tree)

    return {
        "site_id": next(iter(sites)),
        "sql": sql,
        "parameters": builder.parameters.copy(),
        "fragments": sorted({
            fragment["name"]
            for fragment in fragments
        }),
        "output_columns": columns,
    }
