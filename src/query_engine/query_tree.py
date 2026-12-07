
"""Common query tree node types and structures."""

from enum import Enum
from typing import Any


class NodeType(str, Enum):
    """Supported relational algebra node types."""

    RELATION = "RELATION"
    FRAGMENT = "FRAGMENT"
    SELECTION = "SELECTION"
    PROJECTION = "PROJECTION"
    JOIN = "JOIN"
    UNION_ALL = "UNION_ALL"
    EMPTY = "EMPTY"


def create_node(
    node_type: NodeType | str,
    children: list[dict] | None = None,
    **properties: Any,
) -> dict:
    """Create a query tree node."""

    node_type = NodeType(node_type)

    if "type" in properties:
        raise ValueError("Reserved property: type")

    node = {
        "type": node_type.value,
        **properties,
    }

    if children is not None:
        node["children"] = children

    return node


def relation_node(
    table_name: str,
    alias: str | None = None,
) -> dict:
    """Create a global relation node."""

    properties = {
        "name": table_name.upper(),
    }

    if alias is not None:
        properties["alias"] = alias

    return create_node(
        NodeType.RELATION,
        **properties,
    )


def fragment_node(
    fragment_name: str,
    site_id: int,
) -> dict:
    """Create a physical fragment node."""

    if type(site_id) is not int or site_id not in (1, 2, 3):
        raise ValueError(f"Invalid site: {site_id}")

    return create_node(
        NodeType.FRAGMENT,
        name=fragment_name.upper(),
        site_id=site_id,
    )


def selection_node(
    condition: str,
    child: dict,
) -> dict:
    """Create a selection node."""

    if not condition.strip():
        raise ValueError("Selection condition cannot be empty.")

    return create_node(
        NodeType.SELECTION,
        children=[child],
        condition=condition,
    )


def projection_node(
    attributes: list[str],
    child: dict,
) -> dict:
    """Create a projection node."""

    if not attributes:
        raise ValueError("Projection attributes cannot be empty.")

    return create_node(
        NodeType.PROJECTION,
        children=[child],
        attributes=attributes.copy(),
    )


def join_node(
    left: dict,
    right: dict,
    condition: str,
) -> dict:
    """Create an inner join node."""

    if not condition.strip():
        raise ValueError("Join condition cannot be empty.")

    return create_node(
        NodeType.JOIN,
        children=[left, right],
        join_type="INNER",
        condition=condition,
    )


def union_all_node(
    children: list[dict],
) -> dict:
    """Create a UNION ALL node."""

    if len(children) < 2:
        raise ValueError(
            "UNION ALL requires at least two children."
        )

    return create_node(
        NodeType.UNION_ALL,
        children=children.copy(),
    )


def empty_node(
    columns: list[str],
) -> dict:
    """Create an empty relation node."""

    return create_node(
        NodeType.EMPTY,
        columns=columns.copy(),
    )


def validate_tree(tree: dict) -> list[str]:
    """Validate the structural correctness of a query tree."""

    errors = []

    def is_nonempty_string(value):
        return isinstance(value, str) and bool(value.strip())

    def is_column_list(value):
        return (
            isinstance(value, list)
            and bool(value)
            and all(is_nonempty_string(item) for item in value)
        )

    def visit(node, path="root"):

        if not isinstance(node, dict):
            errors.append(f"{path}: Node must be a dictionary.")
            return

        try:
            node_type = NodeType(node.get("type"))
        except (ValueError, TypeError):
            errors.append(f"{path}: Invalid node type.")
            return

        children = node.get("children", [])

        if not isinstance(children, list):
            errors.append(f"{path}: Children must be a list.")
            return

        child_count = len(children)

        # 1. Global relation
        if node_type == NodeType.RELATION:

            if not is_nonempty_string(node.get("name")):
                errors.append(f"{path}: Missing relation name.")

            if child_count != 0:
                errors.append(f"{path}: RELATION cannot have children.")

        # 2. Physical fragment
        elif node_type == NodeType.FRAGMENT:

            if not is_nonempty_string(node.get("name")):
                errors.append(f"{path}: Missing fragment name.")

            site_id = node.get("site_id")

            if type(site_id) is not int or site_id not in (1, 2, 3):
                errors.append(f"{path}: Invalid fragment site.")

            if child_count != 0:
                errors.append(f"{path}: FRAGMENT cannot have children.")

        # 3. Selection
        elif node_type == NodeType.SELECTION:

            if not is_nonempty_string(node.get("condition")):
                errors.append(f"{path}: Missing selection condition.")

            if child_count != 1:
                errors.append(
                    f"{path}: SELECTION requires exactly one child."
                )

        # 4. Projection
        elif node_type == NodeType.PROJECTION:

            if not is_column_list(node.get("attributes")):
                errors.append(f"{path}: Invalid projection attributes.")

            if child_count != 1:
                errors.append(
                    f"{path}: PROJECTION requires exactly one child."
                )

        # 5. Join
        elif node_type == NodeType.JOIN:

            if node.get("join_type") != "INNER":
                errors.append(f"{path}: Unsupported join type.")

            if not is_nonempty_string(node.get("condition")):
                errors.append(f"{path}: Missing join condition.")

            if "join_key" in node:
                errors.append(
                    f"{path}: Deprecated JOIN property: join_key."
                )

            if child_count != 2:
                errors.append(
                    f"{path}: JOIN requires exactly two children."
                )

        # 6. Union All
        elif node_type == NodeType.UNION_ALL:

            if child_count < 2:
                errors.append(
                    f"{path}: UNION_ALL requires at least two children."
                )

        # 7. Empty relation
        elif node_type == NodeType.EMPTY:

            if not is_column_list(node.get("columns")):
                errors.append(f"{path}: Invalid empty relation columns.")

            if child_count != 0:
                errors.append(f"{path}: EMPTY cannot have children.")

        # Recursively validate child nodes
        for index, child in enumerate(children):
            visit(child, f"{path}.children[{index}]")

    visit(tree)

    return errors
