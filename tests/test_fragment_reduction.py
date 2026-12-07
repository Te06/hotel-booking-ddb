
from copy import deepcopy

import pytest

from src.query_engine.query_decomposer import (
    decompose_query,
)

from src.query_engine.general_optimizer import (
    optimize_general_tree,
)

from src.query_engine.data_localizer import (
    localize_query_tree,
)

from src.query_engine.horizontal_reducer import (
    reduce_horizontal_fragments,
)

from src.query_engine.vertical_reducer import (
    reduce_vertical_fragments,
)

from src.query_engine.query_tree import validate_tree


def collect_nodes(tree, node_type):

    nodes = []

    if tree["type"] == node_type:
        nodes.append(tree)

    for child in tree.get("children", []):
        nodes.extend(
            collect_nodes(child, node_type)
        )

    return nodes


def fragment_names(tree):

    return {
        node["name"]
        for node in collect_nodes(tree, "FRAGMENT")
    }


def localize_sql(sql, site=1):

    initial = decompose_query(sql)

    optimized = optimize_general_tree(initial)

    return localize_query_tree(
        optimized,
        site,
    )


def reduce_sql(sql, verified=False):

    localized = localize_sql(sql)

    horizontal = reduce_horizontal_fragments(
        localized
    )

    return reduce_vertical_fragments(
        horizontal,
        vertical_keys_verified=verified,
    )


# Localization tests

def test_booking_localization():

    tree = localize_sql(
        "SELECT * FROM BOOKING"
    )

    assert fragment_names(tree) == {
        "BOOKING_1",
        "BOOKING_2",
        "BOOKING_3A",
        "BOOKING_3B",
    }


@pytest.mark.parametrize("site", [1, 2, 3])
def test_hotel_local_replica(site):

    tree = localize_sql(
        "SELECT * FROM HOTEL",
        site,
    )

    fragments = collect_nodes(tree, "FRAGMENT")

    assert len(fragments) == 1
    assert fragments[0]["site_id"] == site


def test_stay_details_localization():

    tree = localize_sql(
        "SELECT * FROM STAY_DETAILS"
    )

    assert fragment_names(tree) == {
        "STAY_DETAILS_1",
        "STAY_DETAILS_2",
        "STAY_DETAILS_3",
    }


def test_localization_preserves_alias():

    tree = localize_sql(
        "SELECT b.country FROM BOOKING b"
    )

    fragments = collect_nodes(tree, "FRAGMENT")

    assert all(
        fragment["relation_alias"] == "b"
        for fragment in fragments
    )


def test_no_global_relation_after_localization():

    tree = localize_sql(
        "SELECT * FROM BOOKING"
    )

    assert collect_nodes(tree, "RELATION") == []


# Horizontal reduction tests

@pytest.mark.parametrize(
    "condition, expected",
    [
        (
            "country = 'PRT'",
            {"BOOKING_1"},
        ),
        (
            "country = 'GBR'",
            {"BOOKING_2"},
        ),
        (
            "country = 'USA'",
            {"BOOKING_3A", "BOOKING_3B"},
        ),
        (
            "country IS NULL",
            {"BOOKING_3A", "BOOKING_3B"},
        ),
        (
            "country = 'PRT' OR country = 'GBR'",
            {"BOOKING_1", "BOOKING_2"},
        ),
        (
            "country = 'PRT' AND country = 'GBR'",
            set(),
        ),
        (
            "NOT (country = 'PRT')",
            {"BOOKING_2", "BOOKING_3A", "BOOKING_3B"},
        ),
        (
            "country = 'PRT' AND adr > 100",
            {"BOOKING_1"},
        ),
        (
            "adr > 100",
            {
                "BOOKING_1",
                "BOOKING_2",
                "BOOKING_3A",
                "BOOKING_3B",
            },
        ),
        (
            "country = 'PRT' OR adr > 100",
            {
                "BOOKING_1",
                "BOOKING_2",
                "BOOKING_3A",
                "BOOKING_3B",
            },
        ),
        (
            "country = NULL",
            set(),
        ),
    ],
)
def test_horizontal_reduction(condition, expected):

    tree = reduce_sql(
        "SELECT * FROM BOOKING WHERE "
        + condition
    )

    assert fragment_names(tree) == expected


def test_qualified_country_predicate():

    tree = reduce_sql(
        "SELECT b.booking_id FROM BOOKING b "
        "WHERE b.country = 'PRT'"
    )

    assert fragment_names(tree) == {
        "BOOKING_1"
    }


def test_contradiction_creates_empty_node():

    tree = reduce_sql(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'PRT' "
        "AND country = 'USA'"
    )

    assert collect_nodes(tree, "EMPTY")


# Vertical reduction tests

def test_vertical_join_retained_without_verification():

    tree = reduce_sql(
        "SELECT booking_id, country "
        "FROM BOOKING WHERE country = 'USA'"
    )

    assert fragment_names(tree) == {
        "BOOKING_3A",
        "BOOKING_3B",
    }


def test_vertical_fragment_a_only():

    tree = reduce_sql(
        "SELECT booking_id, country "
        "FROM BOOKING WHERE country = 'USA'",
        verified=True,
    )

    assert fragment_names(tree) == {
        "BOOKING_3A"
    }


def test_vertical_fragment_b_only():

    tree = reduce_sql(
        "SELECT booking_id, adr FROM BOOKING",
        verified=True,
    )

    assert fragment_names(tree) == {
        "BOOKING_1",
        "BOOKING_2",
        "BOOKING_3B",
    }


def test_both_vertical_fragments_required():

    tree = reduce_sql(
        "SELECT country, adr FROM BOOKING "
        "WHERE country = 'USA'",
        verified=True,
    )

    assert fragment_names(tree) == {
        "BOOKING_3A",
        "BOOKING_3B",
    }


def test_predicate_columns_preserved():

    tree = reduce_sql(
        "SELECT country FROM BOOKING "
        "WHERE country = 'USA' AND adr > 100",
        verified=True,
    )

    assert fragment_names(tree) == {
        "BOOKING_3A",
        "BOOKING_3B",
    }


def test_star_requires_both_vertical_fragments():

    tree = reduce_sql(
        "SELECT * FROM BOOKING "
        "WHERE country = 'USA'",
        verified=True,
    )

    assert fragment_names(tree) == {
        "BOOKING_3A",
        "BOOKING_3B",
    }


# Regression and integration tests

def test_original_tree_not_modified():

    tree = localize_sql(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'USA'"
    )

    original = deepcopy(tree)

    reduced = reduce_horizontal_fragments(tree)

    reduce_vertical_fragments(
        reduced,
        vertical_keys_verified=True,
    )

    assert tree == original


def test_reduced_tree_structure():

    tree = reduce_sql(
        "SELECT booking_id, country "
        "FROM BOOKING WHERE country = 'USA'",
        verified=True,
    )

    assert validate_tree(tree) == []


def test_join_keys_preserved_during_reduction():

    tree = reduce_sql(
        "SELECT b.country, s.adults "
        "FROM BOOKING b "
        "INNER JOIN STAY_DETAILS s "
        "ON b.booking_id = s.booking_id "
        "WHERE b.country = 'USA'",
        verified=True,
    )

    assert "BOOKING_3A" in fragment_names(tree)

    assert "BOOKING_3B" not in fragment_names(tree)

    assert "BOOKING_1" not in fragment_names(tree)

    assert "BOOKING_2" not in fragment_names(tree)

    assert validate_tree(tree) == []
