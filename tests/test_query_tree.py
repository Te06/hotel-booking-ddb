
import json

import pytest

from src.query_engine.query_tree import (
    NodeType,
    create_node,
    relation_node,
    fragment_node,
    selection_node,
    projection_node,
    join_node,
    union_all_node,
    empty_node,
    validate_tree,
)

from src.query_engine.reconstruction import (
    build_reconstruction_tree,
)


# Node type tests

def test_supported_node_types():
    assert {node.value for node in NodeType} == {
        "RELATION",
        "FRAGMENT",
        "SELECTION",
        "PROJECTION",
        "JOIN",
        "UNION_ALL",
        "EMPTY",
    }


def test_create_node():
    assert create_node(
        NodeType.RELATION,
        name="BOOKING",
    ) == {
        "type": "RELATION",
        "name": "BOOKING",
    }


def test_invalid_node_type():
    with pytest.raises(ValueError):
        create_node("INVALID_TYPE")


# Node builder tests

def test_relation_node():
    assert relation_node("booking") == {
        "type": "RELATION",
        "name": "BOOKING",
    }


def test_relation_alias():
    assert relation_node("BOOKING", alias="b") == {
        "type": "RELATION",
        "name": "BOOKING",
        "alias": "b",
    }


def test_fragment_node():
    assert fragment_node("booking_1", 1) == {
        "type": "FRAGMENT",
        "name": "BOOKING_1",
        "site_id": 1,
    }


def test_invalid_fragment_site():
    with pytest.raises(ValueError):
        fragment_node("BOOKING_1", 4)


def test_selection_node():
    child = relation_node("BOOKING")

    tree = selection_node("adr > 100", child)

    assert tree["type"] == "SELECTION"
    assert tree["condition"] == "adr > 100"
    assert tree["children"] == [child]


def test_empty_selection_condition():
    with pytest.raises(ValueError):
        selection_node("", relation_node("BOOKING"))


def test_projection_node():
    child = relation_node("BOOKING")

    tree = projection_node(
        ["booking_id", "adr"],
        child,
    )

    assert tree["type"] == "PROJECTION"
    assert tree["attributes"] == ["booking_id", "adr"]
    assert tree["children"] == [child]


def test_empty_projection_attributes():
    with pytest.raises(ValueError):
        projection_node([], relation_node("BOOKING"))


def test_join_node():
    left = relation_node("BOOKING", alias="b")
    right = relation_node("STAY_DETAILS", alias="s")

    tree = join_node(
        left,
        right,
        "b.booking_id = s.booking_id",
    )

    assert tree["type"] == "JOIN"
    assert tree["join_type"] == "INNER"
    assert tree["condition"] == (
        "b.booking_id = s.booking_id"
    )
    assert tree["children"] == [left, right]


def test_empty_join_condition():
    with pytest.raises(ValueError):
        join_node(
            relation_node("BOOKING"),
            relation_node("STAY_DETAILS"),
            "",
        )


def test_union_all_node():
    children = [
        fragment_node("BOOKING_1", 1),
        fragment_node("BOOKING_2", 2),
    ]

    tree = union_all_node(children)

    assert tree["type"] == "UNION_ALL"
    assert tree["children"] == children


def test_union_all_requires_multiple_children():
    with pytest.raises(ValueError):
        union_all_node([
            fragment_node("BOOKING_1", 1)
        ])


def test_empty_node():
    assert empty_node(["booking_id", "adr"]) == {
        "type": "EMPTY",
        "columns": ["booking_id", "adr"],
    }


# Structural validation tests

def test_valid_query_tree():
    tree = projection_node(
        ["booking_id", "adr"],
        selection_node(
            "adr > 100",
            relation_node("BOOKING"),
        ),
    )

    assert validate_tree(tree) == []


def test_invalid_tree_type():
    errors = validate_tree({
        "type": "UNKNOWN",
    })

    assert "root: Invalid node type." in errors


def test_selection_without_child():
    errors = validate_tree({
        "type": "SELECTION",
        "condition": "adr > 100",
        "children": [],
    })

    assert (
        "root: SELECTION requires exactly one child."
        in errors
    )


def test_invalid_projection_attributes():
    errors = validate_tree({
        "type": "PROJECTION",
        "attributes": [],
        "children": [
            relation_node("BOOKING")
        ],
    })

    assert (
        "root: Invalid projection attributes."
        in errors
    )


def test_join_without_condition():
    errors = validate_tree({
        "type": "JOIN",
        "join_type": "INNER",
        "children": [
            relation_node("BOOKING"),
            relation_node("STAY_DETAILS"),
        ],
    })

    assert "root: Missing join condition." in errors


def test_invalid_fragment_site_validation():
    errors = validate_tree({
        "type": "FRAGMENT",
        "name": "BOOKING_1",
        "site_id": 5,
    })

    assert "root: Invalid fragment site." in errors


def test_invalid_union_all():
    errors = validate_tree({
        "type": "UNION_ALL",
        "children": [
            fragment_node("BOOKING_1", 1)
        ],
    })

    assert (
        "root: UNION_ALL requires at least two children."
        in errors
    )


def test_recursive_validation():
    tree = {
        "type": "PROJECTION",
        "attributes": ["booking_id"],
        "children": [
            {
                "type": "FRAGMENT",
                "name": "BOOKING_1",
                "site_id": 9,
            }
        ],
    }

    errors = validate_tree(tree)

    assert (
        "root.children[0]: Invalid fragment site."
        in errors
    )


# Integration and serialization tests

def test_reconstruction_tree_compatibility():
    for table in ("HOTEL", "BOOKING", "STAY_DETAILS"):
        for site in (1, 2, 3):
            tree = build_reconstruction_tree(
                table,
                site,
            )

            assert validate_tree(tree) == []


def test_json_serialization():
    tree = projection_node(
        ["booking_id", "adr"],
        selection_node(
            "adr > 100",
            relation_node("BOOKING"),
        ),
    )

    serialized = json.dumps(tree)
    restored = json.loads(serialized)

    assert restored == tree
    assert validate_tree(restored) == []


def test_reconstruction_json_serialization():
    tree = build_reconstruction_tree("BOOKING", 1)

    restored = json.loads(json.dumps(tree))

    assert restored == tree
    assert validate_tree(restored) == []



def test_deprecated_join_key_rejected():
    tree = {
        "type": "JOIN",
        "join_type": "INNER",
        "join_key": "booking_id",
        "children": [
            fragment_node("BOOKING_3A", 3),
            fragment_node("BOOKING_3B", 3),
        ],
    }

    errors = validate_tree(tree)

    assert "root: Missing join condition." in errors
    assert "root: Deprecated JOIN property: join_key." in errors


def test_join_with_deprecated_property():
    tree = join_node(
        fragment_node("BOOKING_3A", 3),
        fragment_node("BOOKING_3B", 3),
        "BOOKING_3A.booking_id = BOOKING_3B.booking_id",
    )

    tree["join_key"] = "booking_id"

    assert (
        "root: Deprecated JOIN property: join_key."
        in validate_tree(tree)
    )


def test_boolean_site_id_rejected():
    with pytest.raises(ValueError):
        fragment_node("BOOKING_1", True)


def test_float_site_id_rejected():
    with pytest.raises(ValueError):
        fragment_node("BOOKING_1", 1.0)
