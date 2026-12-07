
"""Rule-based optimization of general relational algebra trees."""

from copy import deepcopy

import sqlglot
from sqlglot import exp

from .global_schema import get_columns

from .query_tree import (
    selection_node,
    projection_node,
    validate_tree,
)


def parse_expression(expression: str):
    """Parse an SQL expression for dependency analysis."""
    return sqlglot.parse_one(
        expression,
        read="oracle",
    )


def split_conjuncts(expression):
    """Split AND predicates without breaking OR or NOT."""

    if isinstance(expression, exp.Paren):
        return split_conjuncts(expression.this)

    if isinstance(expression, exp.And):
        return (
            split_conjuncts(expression.this)
            + split_conjuncts(expression.expression)
        )

    return [expression]


def combine_conjuncts(expressions):
    """Combine predicates while preserving precedence."""

    return " AND ".join(
        f"({expression.sql(dialect='oracle')})"
        for expression in expressions
    )


def get_relations(tree: dict) -> dict:
    """Collect global relations and aliases."""

    if tree["type"] == "RELATION":
        alias = tree.get(
            "alias",
            tree["name"],
        ).lower()

        return {
            alias: tree["name"],
        }

    relations = {}

    for child in tree.get("children", []):
        relations.update(get_relations(child))

    return relations


def resolve_columns(expression, relations: dict):
    """Resolve column references to relation aliases."""

    resolved = set()

    for column in expression.find_all(exp.Column):

        if isinstance(column.this, exp.Star):
            raise ValueError(
                "Unexpected wildcard during optimization."
            )

        name = column.name.lower()
        qualifier = column.table.lower()

        if qualifier:

            if qualifier not in relations:
                raise ValueError(
                    f"Unknown relation: {qualifier}"
                )

            if name not in get_columns(relations[qualifier]):
                raise ValueError(
                    f"Unknown column: {qualifier}.{name}"
                )

            resolved.add((qualifier, name))

        else:

            matches = [
                alias
                for alias, table in relations.items()
                if name in get_columns(table)
            ]

            if len(matches) != 1:
                raise ValueError(
                    f"Cannot resolve column: {name}"
                )

            resolved.add((matches[0], name))

    return resolved


def get_predicate_relations(
    expression,
    relations: dict,
) -> set[str]:
    """Return relation aliases referenced by a predicate."""

    return {
        alias
        for alias, _ in resolve_columns(
            expression,
            relations,
        )
    }


def push_predicates(
    tree: dict,
    predicates: list,
    relations: dict,
) -> dict:
    """Push predicates through inner joins."""

    if not predicates:
        return tree

    if tree["type"] != "JOIN":
        return selection_node(
            combine_conjuncts(predicates),
            tree,
        )

    left, right = tree["children"]

    left_relations = set(get_relations(left))
    right_relations = set(get_relations(right))

    left_predicates = []
    right_predicates = []
    remaining_predicates = []

    for predicate in predicates:

        references = get_predicate_relations(
            predicate,
            relations,
        )

        if references and references.issubset(left_relations):
            left_predicates.append(predicate)

        elif references and references.issubset(right_relations):
            right_predicates.append(predicate)

        else:
            remaining_predicates.append(predicate)

    tree["children"] = [
        push_predicates(
            left,
            left_predicates,
            relations,
        ),
        push_predicates(
            right,
            right_predicates,
            relations,
        ),
    ]

    if remaining_predicates:
        return selection_node(
            combine_conjuncts(remaining_predicates),
            tree,
        )

    return tree


def push_down_selections(tree: dict) -> dict:
    """Apply selection pushdown."""

    tree = deepcopy(tree)
    relations = get_relations(tree)

    def optimize(node):

        node = deepcopy(node)

        if "children" in node:
            node["children"] = [
                optimize(child)
                for child in node["children"]
            ]

        if node["type"] != "SELECTION":
            return node

        child = node["children"][0]

        # Do not move predicates through unsupported operators.
        if child["type"] != "JOIN":
            return node

        expression = parse_expression(
            node["condition"]
        )

        predicates = split_conjuncts(expression)

        return push_predicates(
            child,
            predicates,
            relations,
        )

    return optimize(tree)


def push_down_projections(tree: dict) -> dict:
    """Insert projections while preserving required attributes."""

    tree = deepcopy(tree)

    if tree["type"] != "PROJECTION":
        return tree

    relations = get_relations(tree)

    required = set()

    for attribute in tree["attributes"]:
        expression = parse_expression(attribute)

        required.update(
            resolve_columns(
                expression,
                relations,
            )
        )

    def optimize(node, needed):

        node = deepcopy(node)
        node_type = node["type"]

        if node_type == "RELATION":

            alias = node.get(
                "alias",
                node["name"],
            ).lower()

            all_columns = get_columns(node["name"])

            selected_columns = [
                column
                for column in all_columns
                if (alias, column) in needed
            ]

            # Keep at least one column to preserve row multiplicity.
            if not selected_columns:
                selected_columns = [all_columns[0]]

            if len(selected_columns) == len(all_columns):
                return node

            attributes = [
                f"{alias}.{column}"
                for column in selected_columns
            ]

            return projection_node(
                attributes,
                node,
            )

        if node_type == "SELECTION":

            predicate = parse_expression(
                node["condition"]
            )

            child_needed = needed | resolve_columns(
                predicate,
                relations,
            )

            node["children"] = [
                optimize(
                    node["children"][0],
                    child_needed,
                )
            ]

            return node

        if node_type == "JOIN":

            predicate = parse_expression(
                node["condition"]
            )

            join_needed = needed | resolve_columns(
                predicate,
                relations,
            )

            children = []

            for child in node["children"]:

                child_relations = set(
                    get_relations(child)
                )

                child_needed = {
                    (alias, column)
                    for alias, column in join_needed
                    if alias in child_relations
                }

                children.append(
                    optimize(
                        child,
                        child_needed,
                    )
                )

            node["children"] = children

            return node

        # Leave unsupported operators unchanged.
        return node

    tree["children"] = [
        optimize(
            tree["children"][0],
            required,
        )
    ]

    return tree


def optimize_general_tree(tree: dict) -> dict:
    """Apply general query optimization rules."""

    errors = validate_tree(tree)

    if errors:
        raise ValueError(
            "Invalid input query tree: "
            + "; ".join(errors)
        )

    optimized = push_down_selections(tree)
    optimized = push_down_projections(optimized)

    errors = validate_tree(optimized)

    if errors:
        raise ValueError(
            "Invalid optimized query tree: "
            + "; ".join(errors)
        )

    return optimized
