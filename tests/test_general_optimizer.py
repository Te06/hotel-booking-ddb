
from copy import deepcopy

import pytest

from src.query_engine.query_decomposer import (
    decompose_query,
)

from src.query_engine.general_optimizer import (
    optimize_general_tree,
    push_down_selections,
    push_down_projections,
    parse_expression,
    split_conjuncts,
    get_relations,
    resolve_columns,
)

from src.query_engine.query_tree import validate_tree


JOIN_SQL = (
    "SELECT b.country, s.adults "
    "FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id "
)


def collect_nodes(tree, node_type):

    nodes = []

    if tree["type"] == node_type:
        nodes.append(tree)

    for child in tree.get("children", []):
        nodes.extend(
            collect_nodes(child, node_type)
        )

    return nodes


def test_collect_relations():

    tree = decompose_query(JOIN_SQL)

    assert get_relations(tree) == {
        "b": "BOOKING",
        "s": "STAY_DETAILS",
    }


def test_split_and_predicates():

    expression = parse_expression(
        "adr > 100 AND lead_time > 20"
    )

    assert len(split_conjuncts(expression)) == 2


def test_preserve_or_predicate():

    expression = parse_expression(
        "adr > 100 OR lead_time > 20"
    )

    assert len(split_conjuncts(expression)) == 1


def test_preserve_not_predicate():

    expression = parse_expression(
        "NOT (adr > 100 AND lead_time > 20)"
    )

    assert len(split_conjuncts(expression)) == 1


def test_resolve_qualified_columns():

    expression = parse_expression(
        "b.booking_id = s.booking_id"
    )

    relations = {
        "b": "BOOKING",
        "s": "STAY_DETAILS",
    }

    assert resolve_columns(expression, relations) == {
        ("b", "booking_id"),
        ("s", "booking_id"),
    }


def test_resolve_unqualified_column():

    expression = parse_expression("adr > 100")

    assert resolve_columns(
        expression,
        {"booking": "BOOKING"},
    ) == {
        ("booking", "adr"),
    }


def test_selection_pushdown():

    tree = decompose_query(
        JOIN_SQL
        + "WHERE b.adr > 100 AND s.adults > 2"
    )

    optimized = push_down_selections(tree)

    join = optimized["children"][0]

    assert join["type"] == "JOIN"

    assert join["children"][0]["type"] == "SELECTION"
    assert join["children"][1]["type"] == "SELECTION"


def test_cross_relation_predicate_remains_above_join():

    tree = decompose_query(
        JOIN_SQL
        + "WHERE b.lead_time > s.adults"
    )

    optimized = push_down_selections(tree)

    selection = optimized["children"][0]

    assert selection["type"] == "SELECTION"
    assert selection["children"][0]["type"] == "JOIN"


def test_cross_relation_or_not_split():

    tree = decompose_query(
        JOIN_SQL
        + "WHERE b.adr > 100 OR s.adults > 2"
    )

    optimized = push_down_selections(tree)

    selection = optimized["children"][0]

    assert selection["type"] == "SELECTION"
    assert selection["children"][0]["type"] == "JOIN"


def test_single_relation_or_pushdown():

    tree = decompose_query(
        JOIN_SQL
        + "WHERE b.adr > 100 OR b.lead_time > 20"
    )

    optimized = push_down_selections(tree)

    join = optimized["children"][0]

    assert join["type"] == "JOIN"
    assert join["children"][0]["type"] == "SELECTION"


def test_constant_predicate_not_assigned_to_relation():

    tree = decompose_query(
        JOIN_SQL + "WHERE 1 = 0"
    )

    optimized = push_down_selections(tree)

    assert optimized["children"][0]["type"] == "SELECTION"


def test_projection_pushdown():

    tree = decompose_query(
        "SELECT country FROM BOOKING"
    )

    optimized = push_down_projections(tree)

    projections = collect_nodes(
        optimized,
        "PROJECTION",
    )

    assert len(projections) == 2

    assert projections[1]["attributes"] == [
        "booking.country"
    ]


def test_selection_columns_preserved():

    tree = decompose_query(
        "SELECT country FROM BOOKING WHERE adr > 100"
    )

    optimized = optimize_general_tree(tree)

    projections = collect_nodes(
        optimized,
        "PROJECTION",
    )

    assert set(projections[1]["attributes"]) == {
        "booking.country",
        "booking.adr",
    }


def test_join_keys_preserved():

    tree = decompose_query(JOIN_SQL)

    optimized = optimize_general_tree(tree)

    projections = collect_nodes(
        optimized,
        "PROJECTION",
    )

    attributes = {
        attribute
        for projection in projections
        for attribute in projection["attributes"]
    }

    assert "b.booking_id" in attributes
    assert "s.booking_id" in attributes


def test_select_star_does_not_remove_columns():

    tree = decompose_query(
        "SELECT * FROM BOOKING"
    )

    optimized = optimize_general_tree(tree)

    assert len(optimized["attributes"]) == 9

    assert optimized["children"][0]["type"] == "RELATION"


def test_original_tree_not_modified():

    tree = decompose_query(
        JOIN_SQL
        + "WHERE b.adr > 100 AND s.adults > 2"
    )

    original = deepcopy(tree)

    optimize_general_tree(tree)

    assert tree == original


def test_optimized_tree_is_valid():

    tree = decompose_query(
        JOIN_SQL
        + "WHERE b.adr > 100 AND s.adults > 2"
    )

    optimized = optimize_general_tree(tree)

    assert validate_tree(optimized) == []


def test_final_projection_order_preserved():

    tree = decompose_query(
        "SELECT adr, booking_id, country FROM BOOKING"
    )

    optimized = optimize_general_tree(tree)

    assert optimized["attributes"] == [
        "adr",
        "booking_id",
        "country",
    ]


def test_duplicate_projection_preserved():

    tree = decompose_query(
        "SELECT country, country FROM BOOKING"
    )

    optimized = optimize_general_tree(tree)

    assert optimized["attributes"] == [
        "country",
        "country",
    ]


def test_invalid_input_tree():

    with pytest.raises(ValueError):
        optimize_general_tree({
            "type": "INVALID",
        })
