
import json

import pytest
from sqlglot import exp

from src.query_engine.sql_parser import (
    parse_sql,
    SQLParserError,
)

from src.query_engine.semantic_validator import (
    parse_and_validate,
    SemanticValidationError,
)

from src.query_engine.query_decomposer import (
    decompose_query,
)

from src.query_engine.query_tree import validate_tree


def test_parse_select():
    statement = parse_sql(
        "SELECT booking_id FROM BOOKING"
    )

    assert isinstance(statement, exp.Select)


@pytest.mark.parametrize("sql", [
    "",
    "SELECT FROM",
    "DELETE FROM BOOKING",
    "UPDATE BOOKING SET adr = 100",
    "DROP TABLE BOOKING",
    "SELECT * FROM BOOKING; SELECT * FROM HOTEL",
])
def test_invalid_sql(sql):
    with pytest.raises(SQLParserError):
        parse_sql(sql)


@pytest.mark.parametrize("sql", [
    "SELECT * FROM UNKNOWN_TABLE",
    "SELECT salary FROM BOOKING",
    "SELECT x.booking_id FROM BOOKING b",
    "SELECT * FROM BOOKING_3",
    "SELECT COUNT(*) FROM BOOKING",
    "SELECT DISTINCT country FROM BOOKING",
    "SELECT * FROM BOOKING ORDER BY adr",
    "SELECT country FROM BOOKING GROUP BY country",
    "SELECT * FROM BOOKING WHERE adr IN (100, 200)",
    "SELECT * FROM BOOKING WHERE adr BETWEEN 100 AND 200",
    "SELECT * FROM BOOKING WHERE adr + 1 > 100",
    "SELECT * FROM BOOKING WHERE adr",
    "SELECT * FROM BOOKING WHERE country IS NOT NULL LIMIT 10",
    "SELECT * FROM BOOKING WHERE booking_id IN "
    "(SELECT booking_id FROM STAY_DETAILS)",
    "SELECT booking_id FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",
    "SELECT * FROM BOOKING b "
    "LEFT JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",
])
def test_semantic_rejection(sql):
    with pytest.raises(SemanticValidationError):
        parse_and_validate(sql)


@pytest.mark.parametrize("sql", [
    "SELECT * FROM BOOKING",
    "SELECT booking_id FROM BOOKING",
    "SELECT booking_id FROM BOOKING WHERE adr > 100",
    "SELECT country FROM BOOKING WHERE country IS NULL",
    "SELECT country FROM BOOKING WHERE country IS NOT NULL",
    "SELECT booking_id FROM BOOKING WHERE adr >= -10",
    "SELECT booking_id FROM BOOKING "
    "WHERE country = 'PRT' AND adr > 100",
    "SELECT booking_id FROM BOOKING "
    "WHERE NOT (country = 'PRT' OR adr > 100)",
    "SELECT b.booking_id FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",
])
def test_valid_queries(sql):
    assert isinstance(
        parse_and_validate(sql),
        exp.Select,
    )


def test_simple_decomposition():
    tree = decompose_query(
        "SELECT booking_id FROM BOOKING"
    )

    assert tree["type"] == "PROJECTION"
    assert tree["attributes"] == ["booking_id"]
    assert tree["children"][0]["type"] == "RELATION"


def test_selection_decomposition():
    tree = decompose_query(
        "SELECT booking_id, adr "
        "FROM BOOKING WHERE adr > 100"
    )

    selection = tree["children"][0]

    assert selection["type"] == "SELECTION"
    assert selection["condition"] == "adr > 100"
    assert selection["children"][0]["name"] == "BOOKING"


def test_join_decomposition():
    tree = decompose_query(
        "SELECT b.booking_id, s.adults "
        "FROM BOOKING b "
        "INNER JOIN STAY_DETAILS s "
        "ON b.booking_id = s.booking_id"
    )

    join = tree["children"][0]

    assert join["type"] == "JOIN"
    assert join["join_type"] == "INNER"

    assert join["children"][0]["name"] == "BOOKING"
    assert join["children"][1]["name"] == "STAY_DETAILS"


def test_select_star():
    tree = decompose_query(
        "SELECT * FROM BOOKING"
    )

    assert len(tree["attributes"]) == 9


def test_qualified_star():
    tree = decompose_query(
        "SELECT b.* FROM BOOKING b"
    )

    assert len(tree["attributes"]) == 9
    assert tree["attributes"][0] == "b.booking_id"


def test_projection_order():
    tree = decompose_query(
        "SELECT adr, booking_id FROM BOOKING"
    )

    assert tree["attributes"] == [
        "adr",
        "booking_id",
    ]


def test_tree_validation():
    tree = decompose_query(
        "SELECT booking_id FROM BOOKING "
        "WHERE adr > 100"
    )

    assert validate_tree(tree) == []


def test_tree_serialization():
    tree = decompose_query(
        "SELECT * FROM BOOKING"
    )

    assert json.loads(json.dumps(tree)) == tree
