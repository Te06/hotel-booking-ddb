
"""Advanced physical SQL and execution plan regression tests."""

import re

import pytest
import sqlglot

from sqlglot import exp

from src.query_engine import plan_query

from src.query_engine.fragmentation import (
    get_fragment_location,
)

from src.query_engine.execution_plan_validator import (
    validate_execution_plan,
)


TEST_QUERIES = [
    "SELECT * FROM BOOKING",

    "SELECT booking_id, country FROM BOOKING "
    "WHERE country = 'PRT'",

    "SELECT booking_id, adr FROM BOOKING "
    "WHERE country = 'GBR'",

    "SELECT booking_id, country FROM BOOKING "
    "WHERE country = 'USA'",

    "SELECT country FROM BOOKING "
    "WHERE country IS NULL",

    "SELECT country FROM BOOKING "
    "WHERE country IS NOT NULL",

    "SELECT country FROM BOOKING "
    "WHERE NOT (country = 'PRT')",

    "SELECT booking_id FROM BOOKING "
    "WHERE adr > 100 AND lead_time > 20",

    "SELECT booking_id FROM BOOKING "
    "WHERE country = 'PRT' OR country = 'GBR'",

    "SELECT booking_id FROM BOOKING "
    "WHERE country = 'PRT' AND country = 'USA'",

    "SELECT * FROM HOTEL",

    "SELECT hotel_name FROM HOTEL "
    "WHERE hotel_id = 1",

    "SELECT * FROM STAY_DETAILS",

    "SELECT booking_id, adults FROM STAY_DETAILS "
    "WHERE adults > 2",

    "SELECT b.booking_id, s.booking_id "
    "FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",

    "SELECT b.country, h.hotel_name "
    "FROM BOOKING b "
    "INNER JOIN HOTEL h "
    "ON b.hotel_id = h.hotel_id",

    "SELECT b.country, h.hotel_name, s.adults "
    "FROM BOOKING b "
    "INNER JOIN HOTEL h "
    "ON b.hotel_id = h.hotel_id "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",

    "SELECT b1.country, b2.country "
    "FROM BOOKING b1 "
    "INNER JOIN BOOKING b2 "
    "ON b1.booking_id = b2.booking_id",

    "SELECT country, country FROM BOOKING",

    "SELECT adr, country, booking_id FROM BOOKING",
]


def get_plans(sql, site=1, verified=False):

    result = plan_query(
        sql,
        site,
        vertical_keys_verified=verified,
    )

    return [
        result["baseline_plan"],
        result["optimized_plan"],
    ]


def collect_task_references(tree):

    if tree["type"] == "TASK_RESULT":
        return [tree["task_id"]]

    references = []

    for child in tree.get("children", []):
        references.extend(
            collect_task_references(child)
        )

    return references


# 1. Physical SQL syntax and table mapping

@pytest.mark.parametrize("sql", TEST_QUERIES)
def test_generated_physical_sql(sql):

    for plan in get_plans(sql):

        assert validate_execution_plan(plan) == []

        for task in plan["tasks"]:

            statements = sqlglot.parse(
                task["sql"],
                read="oracle",
            )

            assert len(statements) == 1

            statement = statements[0]

            assert isinstance(statement, exp.Select)

            actual_tables = {
                table.name.upper()
                for table in statement.find_all(exp.Table)
            }

            assert actual_tables == set(
                task["fragments"]
            )


# 2. Task routing at every coordinator

@pytest.mark.parametrize("site", [1, 2, 3])
@pytest.mark.parametrize("sql", [
    "SELECT * FROM BOOKING",
    "SELECT * FROM HOTEL",
    "SELECT * FROM STAY_DETAILS",
])
def test_physical_task_routing(site, sql):

    for plan in get_plans(sql, site):

        assert plan["coordinator_site"] == site

        for task in plan["tasks"]:

            for fragment in task["fragments"]:

                valid_sites = get_fragment_location(
                    fragment
                )

                assert task["site_id"] in valid_sites


# 3. Bind variable consistency

@pytest.mark.parametrize("value, sql_literal", [
    ("GBR", "GBR"),
    ("USA", "USA"),
    ("O'Brien", "O''Brien"),
    ("A; B", "A; B"),
    ("SELECT * FROM HOTEL", "SELECT * FROM HOTEL"),
    ("a:b", "a:b"),
])
def test_bind_variable_consistency(value, sql_literal):

    _, optimized = get_plans(
        "SELECT hotel_id FROM HOTEL "
        f"WHERE hotel_name = '{sql_literal}'"
    )

    task = optimized["tasks"][0]

    placeholders = set(
        re.findall(
            r":(p\d+)\b",
            task["sql"],
        )
    )

    assert placeholders == set(
        task["parameters"]
    )

    assert list(
        task["parameters"].values()
    ) == [value]

    assert value not in task["sql"]


def test_multiple_bind_variables():

    _, optimized = get_plans(
        "SELECT hotel_id FROM HOTEL "
        "WHERE hotel_name = 'City Hotel' "
        "OR hotel_name = 'Resort Hotel'"
    )

    task = optimized["tasks"][0]

    assert task["parameters"] == {
        "p1": "City Hotel",
        "p2": "Resort Hotel",
    }

    assert ":p1" in task["sql"]
    assert ":p2" in task["sql"]


# 4. Output column identities

def test_projection_column_order():

    for plan in get_plans(
        "SELECT adr, booking_id, country "
        "FROM BOOKING"
    ):

        assert plan["result_tree"]["attributes"] == [
            "booking.adr",
            "booking.booking_id",
            "booking.country",
        ]


def test_duplicate_projection_columns():

    for plan in get_plans(
        "SELECT country, country FROM BOOKING"
    ):

        assert plan["result_tree"]["attributes"] == [
            "booking.country",
            "booking.country",
        ]


def test_join_column_identities():

    for plan in get_plans(
        "SELECT b.booking_id, s.booking_id "
        "FROM BOOKING b "
        "INNER JOIN STAY_DETAILS s "
        "ON b.booking_id = s.booking_id"
    ):

        assert plan["result_tree"]["attributes"] == [
            "b.booking_id",
            "s.booking_id",
        ]


def test_intermediate_columns_unique():

    for sql in TEST_QUERIES:

        for plan in get_plans(sql):

            for task in plan["tasks"]:

                columns = task["output_columns"]

                assert len(columns) == len(
                    set(columns)
                )


# 5. Vertical reconstruction

def test_vertical_reconstruction_sql():

    baseline, _ = get_plans(
        "SELECT * FROM BOOKING"
    )

    task = next(
        task
        for task in baseline["tasks"]
        if task["site_id"] == 3
    )

    assert set(task["fragments"]) == {
        "BOOKING_3A",
        "BOOKING_3B",
    }

    statement = sqlglot.parse_one(
        task["sql"],
        read="oracle",
    )

    assert list(
        statement.find_all(exp.Join)
    )

    assert task["output_columns"].count(
        "booking.booking_id"
    ) == 1


def test_verified_vertical_reduction_sql():

    _, optimized = get_plans(
        "SELECT booking_id, adr FROM BOOKING",
        verified=True,
    )

    task = next(
        task
        for task in optimized["tasks"]
        if task["site_id"] == 3
    )

    assert task["fragments"] == [
        "BOOKING_3B"
    ]

    assert "BOOKING_3A" not in task["sql"]


# 6. Result assembly integrity

@pytest.mark.parametrize("sql", TEST_QUERIES)
def test_result_tree_task_references(sql):

    for plan in get_plans(sql):

        declared = [
            task["task_id"]
            for task in plan["tasks"]
        ]

        referenced = collect_task_references(
            plan["result_tree"]
        )

        assert sorted(declared) == sorted(
            referenced
        )

        assert len(declared) == len(
            set(declared)
        )


# 7. Empty result optimization

def test_empty_plan_has_no_sql_tasks():

    baseline, optimized = get_plans(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'PRT' "
        "AND country = 'USA'"
    )

    assert len(baseline["tasks"]) == 3

    assert optimized["tasks"] == []

    assert collect_task_references(
        optimized["result_tree"]
    ) == []

    assert optimized["result_tree"]["attributes"] == [
        "booking.booking_id"
    ]


# 8. Baseline and optimized output compatibility

@pytest.mark.parametrize("sql", TEST_QUERIES)
def test_final_output_schema_compatibility(sql):

    baseline, optimized = get_plans(sql)

    assert baseline["result_tree"]["attributes"] == (
        optimized["result_tree"]["attributes"]
    )
