
import pytest

from src.query_engine.global_schema import (
    GLOBAL_SCHEMA,
    table_exists,
    get_columns,
    column_exists,
    get_primary_key,
    get_foreign_keys,
)


def test_global_tables():
    assert set(GLOBAL_SCHEMA.keys()) == {
        "HOTEL",
        "BOOKING",
        "STAY_DETAILS",
    }


def test_existing_table():
    assert table_exists("BOOKING") is True


def test_non_existing_table():
    assert table_exists("CUSTOMER") is False


def test_table_case_insensitive():
    assert table_exists("booking") is True


def test_existing_column():
    assert column_exists("BOOKING", "adr") is True


def test_non_existing_column():
    assert column_exists("BOOKING", "salary") is False


def test_column_case_insensitive():
    assert column_exists("booking", "ADR") is True


def test_column_counts():
    assert len(get_columns("HOTEL")) == 2
    assert len(get_columns("BOOKING")) == 9
    assert len(get_columns("STAY_DETAILS")) == 10


def test_primary_keys():
    assert get_primary_key("HOTEL") == ["hotel_id"]
    assert get_primary_key("BOOKING") == ["booking_id"]
    assert get_primary_key("STAY_DETAILS") == ["booking_id"]


def test_booking_foreign_key():
    assert get_foreign_keys("BOOKING") == [
        {
            "column": "hotel_id",
            "references_table": "HOTEL",
            "references_column": "hotel_id",
        }
    ]


def test_stay_details_foreign_key():
    assert get_foreign_keys("STAY_DETAILS") == [
        {
            "column": "booking_id",
            "references_table": "BOOKING",
            "references_column": "booking_id",
        }
    ]


def test_unknown_table_error():
    with pytest.raises(ValueError):
        get_columns("UNKNOWN_TABLE")


def test_schema_is_not_modified():
    columns = get_columns("BOOKING")
    columns.append("invalid_column")

    assert column_exists("BOOKING", "invalid_column") is False
