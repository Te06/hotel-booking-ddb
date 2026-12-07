
"""Advanced distributed query optimization regression tests."""

from copy import deepcopy

import pytest

from src.query_engine import plan_query

from src.query_engine.global_schema import GLOBAL_SCHEMA
from src.query_engine.fragmentation import FRAGMENTATION

from src.query_engine.query_tree import validate_tree

from src.query_engine.execution_plan_validator import (
    validate_execution_plan,
)


def accessed_fragments(plan):
    return {
        fragment
        for task in plan["tasks"]
        for fragment in task["fragments"]
    }


ALL_BOOKING = {
    "BOOKING_1",
    "BOOKING_2",
    "BOOKING_3A",
    "BOOKING_3B",
}

SITE_3 = {
    "BOOKING_3A",
    "BOOKING_3B",
}


# 1. Advanced horizontal fragmentation reduction

@pytest.mark.parametrize(
    "condition, expected",
    [
        ("country = 'FRA'", {"BOOKING_2"}),
        ("country = 'ESP'", {"BOOKING_2"}),
        ("country = 'DEU'", {"BOOKING_2"}),
        ("country = 'CHN'", SITE_3),
        ("'PRT' = country", {"BOOKING_1"}),
        ("'USA' = country", SITE_3),

        (
            "country <> 'PRT'",
            {"BOOKING_2"} | SITE_3,
        ),
        (
            "country <> 'USA'",
            ALL_BOOKING,
        ),
        (
            "NOT (country <> 'PRT')",
            {"BOOKING_1"},
        ),
        (
            "NOT (country = 'PRT' OR country = 'GBR')",
            {"BOOKING_2"} | SITE_3,
        ),
        (
            "country = 'PRT' AND country <> 'PRT'",
            set(),
        ),
        (
            "country = 'PRT' AND country IS NULL",
            set(),
        ),
        (
            "country IS NULL AND country IS NOT NULL",
            set(),
        ),
        (
            "country = 'PRT' OR country IS NULL",
            {"BOOKING_1"} | SITE_3,
        ),
        (
            "country IS NOT NULL",
            ALL_BOOKING,
        ),
        (
            "country <> NULL",
            set(),
        ),
        (
            "NOT (country = NULL)",
            set(),
        ),
        (
            "NOT (country IS NULL)",
            ALL_BOOKING,
        ),
        (
            "(country = 'PRT' OR country = 'GBR') "
            "AND country <> 'PRT'",
            {"BOOKING_2"},
        ),
        (
            "country = 'PRT' "
            "AND (adr > 100 OR lead_time > 20)",
            {"BOOKING_1"},
        ),
        (
            "country = 'PRT' OR adr > 100",
            ALL_BOOKING,
        ),
        (
            "NOT (country = 'PRT' AND adr > 100)",
            ALL_BOOKING,
        ),
        (
            "country = 'prt'",
            ALL_BOOKING,
        ),
        (
            "country > 'GBR'",
            ALL_BOOKING,
        ),
        (
            "country = ''",
            set(),
        ),
    ],
)
def test_advanced_horizontal_reduction(
    condition,
    expected,
):
    result = plan_query(
        "SELECT booking_id FROM BOOKING WHERE "
        + condition,
        1,
    )

    actual = accessed_fragments(
        result["optimized_plan"]
    )

    assert actual == expected


# 2. Vertical fragmentation reduction

@pytest.mark.parametrize(
    "sql, expected",
    [
        (
            "SELECT booking_id FROM BOOKING",
            {"BOOKING_1", "BOOKING_2", "BOOKING_3A"},
        ),
        (
            "SELECT hotel_id FROM BOOKING",
            {"BOOKING_1", "BOOKING_2", "BOOKING_3A"},
        ),
        (
            "SELECT customer_type FROM BOOKING",
            {"BOOKING_1", "BOOKING_2", "BOOKING_3A"},
        ),
        (
            "SELECT market_segment FROM BOOKING",
            {"BOOKING_1", "BOOKING_2", "BOOKING_3B"},
        ),
        (
            "SELECT lead_time FROM BOOKING",
            {"BOOKING_1", "BOOKING_2", "BOOKING_3B"},
        ),
        (
            "SELECT is_canceled FROM BOOKING",
            {"BOOKING_1", "BOOKING_2", "BOOKING_3B"},
        ),
        (
            "SELECT country, adr FROM BOOKING",
            ALL_BOOKING,
        ),
        (
            "SELECT country FROM BOOKING WHERE adr > 100",
            ALL_BOOKING,
        ),
        (
            "SELECT adr FROM BOOKING WHERE lead_time > 20",
            {"BOOKING_1", "BOOKING_2", "BOOKING_3B"},
        ),
        (
            "SELECT adr FROM BOOKING WHERE country = 'USA'",
            SITE_3,
        ),
        (
            "SELECT country FROM BOOKING WHERE country = 'USA'",
            {"BOOKING_3A"},
        ),
        (
            "SELECT * FROM BOOKING",
            ALL_BOOKING,
        ),
    ],
)
def test_advanced_vertical_reduction(sql, expected):

    result = plan_query(
        sql,
        1,
        vertical_keys_verified=True,
    )

    assert accessed_fragments(
        result["optimized_plan"]
    ) == expected


@pytest.mark.parametrize("column", [
    "booking_id",
    "country",
    "adr",
    "lead_time",
    "hotel_id",
])
def test_unverified_vertical_fragments_retained(column):

    result = plan_query(
        f"SELECT {column} FROM BOOKING",
        1,
        vertical_keys_verified=False,
    )

    assert accessed_fragments(
        result["optimized_plan"]
    ) == ALL_BOOKING


# 3. JOIN and alias correctness

def test_join_preserves_hotel_id():

    result = plan_query(
        "SELECT b.country, h.hotel_name "
        "FROM BOOKING b "
        "INNER JOIN HOTEL h "
        "ON b.hotel_id = h.hotel_id "
        "WHERE b.country = 'USA'",
        1,
        vertical_keys_verified=True,
    )

    fragments = accessed_fragments(
        result["optimized_plan"]
    )

    assert fragments == {
        "BOOKING_3A",
        "HOTEL",
    }


def test_join_requires_both_vertical_fragments():

    result = plan_query(
        "SELECT b.adr, h.hotel_name "
        "FROM BOOKING b "
        "INNER JOIN HOTEL h "
        "ON b.hotel_id = h.hotel_id "
        "WHERE b.country = 'USA'",
        1,
        vertical_keys_verified=True,
    )

    fragments = accessed_fragments(
        result["optimized_plan"]
    )

    assert fragments == {
        "BOOKING_3A",
        "BOOKING_3B",
        "HOTEL",
    }


def test_cross_relation_or_preserves_fragments():

    result = plan_query(
        "SELECT b.booking_id, s.adults "
        "FROM BOOKING b "
        "INNER JOIN STAY_DETAILS s "
        "ON b.booking_id = s.booking_id "
        "WHERE b.country = 'PRT' OR s.adults > 2",
        1,
    )

    fragments = accessed_fragments(
        result["optimized_plan"]
    )

    assert ALL_BOOKING.issubset(fragments)


def test_self_join_independent_aliases():

    result = plan_query(
        "SELECT b1.booking_id, b2.booking_id "
        "FROM BOOKING b1 "
        "INNER JOIN BOOKING b2 "
        "ON b1.hotel_id = b2.hotel_id "
        "WHERE b1.country = 'PRT' "
        "AND b2.country = 'GBR'",
        1,
    )

    assert accessed_fragments(
        result["optimized_plan"]
    ) == {
        "BOOKING_1",
        "BOOKING_2",
    }


# 4. Coordinator independence

@pytest.mark.parametrize("site", [1, 2, 3])
@pytest.mark.parametrize(
    "country, target",
    [
        ("PRT", 1),
        ("GBR", 2),
        ("USA", 3),
    ],
)
def test_coordinator_independent_pruning(
    site,
    country,
    target,
):
    result = plan_query(
        "SELECT booking_id FROM BOOKING "
        f"WHERE country = '{country}'",
        site,
    )

    plan = result["optimized_plan"]

    assert plan["coordinator_site"] == site
    assert len(plan["tasks"]) == 1
    assert plan["tasks"][0]["site_id"] == target

    summary = result[
        "optimization_summary"
    ]["optimized"]

    assert summary["local_tasks"] == int(
        site == target
    )

    assert summary["remote_tasks"] == int(
        site != target
    )


# 5. Optimization integrity

def test_metadata_unchanged():

    original_schema = deepcopy(GLOBAL_SCHEMA)
    original_fragmentation = deepcopy(FRAGMENTATION)

    plan_query(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'USA'",
        1,
        vertical_keys_verified=True,
    )

    assert GLOBAL_SCHEMA == original_schema

    assert FRAGMENTATION == original_fragmentation


def test_baseline_not_pruned():

    result = plan_query(
        "SELECT country FROM BOOKING "
        "WHERE country = 'PRT'",
        1,
        vertical_keys_verified=True,
    )

    assert accessed_fragments(
        result["baseline_plan"]
    ) == ALL_BOOKING


def test_repeated_planning_is_deterministic():

    sql = (
        "SELECT booking_id, country FROM BOOKING "
        "WHERE country = 'USA'"
    )

    first = plan_query(sql, 1)
    second = plan_query(sql, 1)

    assert first == second


def test_reduced_tree_and_plans_valid():

    result = plan_query(
        "SELECT b.country, s.adults "
        "FROM BOOKING b "
        "INNER JOIN STAY_DETAILS s "
        "ON b.booking_id = s.booking_id "
        "WHERE b.country = 'USA'",
        1,
        vertical_keys_verified=True,
    )

    assert validate_tree(
        result["reduced_tree"]
    ) == []

    assert validate_execution_plan(
        result["baseline_plan"]
    ) == []

    assert validate_execution_plan(
        result["optimized_plan"]
    ) == []
