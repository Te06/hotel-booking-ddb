
"""Advanced semantic and security regression tests."""

import pytest

from src.query_engine import plan_query
from src.query_engine.semantic_validator import parse_and_validate
from src.query_engine.execution_plan_validator import (
    validate_execution_plan,
)


# 1. Read-only SQL enforcement

@pytest.mark.parametrize("sql", [
    "INSERT INTO BOOKING (booking_id) VALUES (1)",
    "DELETE FROM BOOKING WHERE booking_id = 1",
    "UPDATE BOOKING SET adr = 100",
    "DROP TABLE BOOKING",
    "TRUNCATE TABLE BOOKING",
    "ALTER TABLE BOOKING ADD test_column NUMBER",
    "CREATE TABLE test_table (id NUMBER)",
    "SELECT * FROM BOOKING FOR UPDATE",
    "SELECT * FROM BOOKING; DELETE FROM BOOKING",
    "SELECT * FROM BOOKING UNION SELECT * FROM BOOKING",
])
def test_reject_unsupported_statements(sql):
    with pytest.raises(ValueError):
        plan_query(sql, 1)


# 2. Global schema boundaries

@pytest.mark.parametrize("sql", [
    "SELECT * FROM BOOKING_1",
    "SELECT * FROM BOOKING_2",
    "SELECT * FROM BOOKING_3A",
    "SELECT * FROM BOOKING_3B",
    "SELECT * FROM STAY_DETAILS_1",
    "SELECT * FROM SYS.USER$",
    "SELECT * FROM ALL_USERS",
    "SELECT * FROM USER_TABLES",
    "SELECT * FROM other_schema.BOOKING",
])
def test_reject_non_global_relations(sql):
    with pytest.raises(ValueError):
        plan_query(sql, 1)


# 3. Unsupported SQL expressions

@pytest.mark.parametrize("sql", [
    "SELECT COUNT(*) FROM BOOKING",
    "SELECT SUM(adr) FROM BOOKING",
    "SELECT AVG(adr) FROM BOOKING",
    "SELECT UPPER(country) FROM BOOKING",
    "SELECT adr + 100 FROM BOOKING",
    "SELECT * FROM BOOKING WHERE country LIKE 'P%'",
    "SELECT * FROM BOOKING WHERE adr BETWEEN 10 AND 100",
    "SELECT * FROM BOOKING WHERE adr IN (10, 100)",
    "SELECT DISTINCT country FROM BOOKING",
    "SELECT * FROM BOOKING ORDER BY adr",
])
def test_reject_unsupported_expressions(sql):
    with pytest.raises(ValueError):
        plan_query(sql, 1)


# 4. Column resolution and alias validation

@pytest.mark.parametrize("sql", [
    "SELECT missing_column FROM BOOKING",
    "SELECT b.missing_column FROM BOOKING b",
    "SELECT x.country FROM BOOKING b",
    "SELECT BOOKING.country FROM BOOKING b",
    "SELECT booking_id FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",
    "SELECT b.country FROM BOOKING b "
    "INNER JOIN HOTEL b "
    "ON b.hotel_id = b.hotel_id",
])
def test_reject_invalid_column_references(sql):
    with pytest.raises(ValueError):
        plan_query(sql, 1)


# 5. JOIN validation

@pytest.mark.parametrize("sql", [
    "SELECT * FROM BOOKING b "
    "LEFT JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",

    "SELECT * FROM BOOKING b "
    "RIGHT JOIN STAY_DETAILS s "
    "ON b.booking_id = s.booking_id",

    "SELECT * FROM BOOKING b "
    "CROSS JOIN HOTEL h",

    "SELECT * FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id > s.booking_id",

    "SELECT * FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = b.booking_id",

    "SELECT * FROM BOOKING b "
    "INNER JOIN STAY_DETAILS s "
    "ON b.booking_id = x.booking_id",
])
def test_reject_invalid_joins(sql):
    with pytest.raises(ValueError):
        plan_query(sql, 1)


# 6. Valid edge cases

@pytest.mark.parametrize("sql", [
    "select booking_id from booking",

    "SELECT BOOKING_ID FROM BOOKING",

    "SELECT b.booking_id FROM BOOKING b",

    "SELECT B.booking_id FROM BOOKING B",

    "SELECT country, country FROM BOOKING",

    "SELECT b.* FROM BOOKING b",

    "SELECT booking_id FROM BOOKING "
    "WHERE adr >= -100",

    "SELECT booking_id FROM BOOKING "
    "WHERE NOT (country = 'PRT')",

    "SELECT booking_id FROM BOOKING "
    "WHERE country IS NULL",

    "SELECT booking_id FROM BOOKING "
    "WHERE country IS NOT NULL",

    "SELECT booking_id FROM BOOKING "
    "WHERE (country = 'PRT' OR country = 'GBR') "
    "AND adr > 100",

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

    "SELECT b1.booking_id, b2.booking_id "
    "FROM BOOKING b1 "
    "INNER JOIN BOOKING b2 "
    "ON b1.booking_id = b2.booking_id",
])
def test_valid_edge_cases(sql):

    result = plan_query(sql, 1)

    assert validate_execution_plan(
        result["baseline_plan"]
    ) == []

    assert validate_execution_plan(
        result["optimized_plan"]
    ) == []


# 7. String literal and bind variable safety

def test_string_literal_uses_bind_variable():

    result = plan_query(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'GBR'",
        1,
    )

    task = result["optimized_plan"]["tasks"][0]

    assert "'GBR'" not in task["sql"]

    assert "GBR" in task["parameters"].values()


def test_escaped_quote_preserved_as_data():

    result = plan_query(
        "SELECT hotel_id FROM HOTEL "
        "WHERE hotel_name = 'O''Brien'",
        1,
    )

    task = result["optimized_plan"]["tasks"][0]

    assert "O'Brien" in task["parameters"].values()


def test_sql_like_content_inside_string_literal():

    value = "DROP TABLE HOTEL"

    result = plan_query(
        "SELECT hotel_id FROM HOTEL "
        f"WHERE hotel_name = '{value}'",
        1,
    )

    task = result["optimized_plan"]["tasks"][0]

    assert value not in task["sql"]

    assert value in task["parameters"].values()


# 8. Coordinator validation

@pytest.mark.parametrize("site", [
    None,
    False,
    True,
    0,
    -1,
    4,
    1.0,
    "2",
])
def test_reject_invalid_coordinator(site):

    with pytest.raises(ValueError):
        plan_query(
            "SELECT * FROM HOTEL",
            site,
        )


# 9. Vertical verification flag validation

@pytest.mark.parametrize("value", [
    0,
    1,
    None,
    "True",
])
def test_reject_invalid_vertical_verification_flag(value):

    with pytest.raises(ValueError):
        plan_query(
            "SELECT booking_id FROM BOOKING",
            1,
            vertical_keys_verified=value,
        )
