
"""Reduce unnecessary vertical fragments."""

from copy import deepcopy

from sqlglot import exp

from .fragmentation import get_vertical_fragments
from .global_schema import get_columns
from .general_optimizer import parse_expression


def collect_required_columns(tree: dict) -> dict:
    """Collect required columns by logical relation alias."""

    required = {}
    relations = {}

    def collect_relations(node):

        relation = node.get("logical_relation")
        alias = node.get("relation_alias")

        if relation and alias:
            relations[alias.lower()] = relation

        for child in node.get("children", []):
            collect_relations(child)

    collect_relations(tree)

    def add_expression(expression):

        parsed = parse_expression(expression)

        for column in parsed.find_all(exp.Column):

            name = column.name.lower()
            qualifier = column.table.lower()

            if qualifier:

                if qualifier in relations:
                    required.setdefault(
                        qualifier, set()
                    ).add(name)

            else:

                for alias, table in relations.items():

                    if name in get_columns(table):
                        required.setdefault(
                            alias, set()
                        ).add(name)

    def visit(node):

        node_type = node["type"]

        if node_type == "PROJECTION":

            for attribute in node["attributes"]:
                add_expression(attribute)

        if node_type in ("SELECTION", "JOIN"):

            # Do not count the reconstruction join itself
            # as a user query requirement.
            if not is_vertical_reconstruction_join(node):
                add_expression(node["condition"])

        for child in node.get("children", []):
            visit(child)

    visit(tree)

    return required


def is_vertical_reconstruction_join(node):

    if node.get("type") != "JOIN":
        return False

    children = node.get("children", [])

    if len(children) != 2:
        return False

    if not all(
        child.get("type") == "FRAGMENT"
        for child in children
    ):
        return False

    names = {
        child.get("name")
        for child in children
    }

    aliases = {
        child.get("relation_alias")
        for child in children
    }

    return (
        names == {"BOOKING_3A", "BOOKING_3B"}
        and len(aliases) == 1
        and None not in aliases
    )


def reduce_vertical_fragments(
    tree: dict,
    vertical_keys_verified: bool = False,
) -> dict:
    """Remove unnecessary vertical fragments when safe."""

    tree = deepcopy(tree)

    # Removing the reconstruction join requires verified
    # equality of primary-key sets in the physical data.
    if not vertical_keys_verified:
        return tree

    required = collect_required_columns(tree)

    fragments = get_vertical_fragments("BOOKING_3")

    fragment_columns = {
        fragment["name"]: set(fragment["columns"])
        for fragment in fragments
    }

    def reduce(node):

        if is_vertical_reconstruction_join(node):

            alias = node["children"][0][
                "relation_alias"
            ].lower()

            needed = required.get(alias)

            # Missing dependency information must not
            # cause unsafe fragment elimination.
            if not needed:
                return node

            for child in node["children"]:

                available = fragment_columns[
                    child["name"]
                ]

                if needed.issubset(available):

                    result = deepcopy(child)

                    result["logical_relation"] = "BOOKING"
                    result["relation_alias"] = alias

                    return result

            return node

        if "children" in node:

            node["children"] = [
                reduce(child)
                for child in node["children"]
            ]

        return node

    return reduce(tree)
