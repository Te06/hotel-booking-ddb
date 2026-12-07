
from src.query_engine.metadata_validator import validate_metadata
from src.query_engine.global_schema import GLOBAL_SCHEMA
from src.query_engine.fragmentation import FRAGMENTATION


def test_valid_metadata():
    assert validate_metadata() == []


def test_invalid_primary_key(monkeypatch):
    monkeypatch.setitem(
        GLOBAL_SCHEMA["BOOKING"],
        "primary_key",
        ["invalid_id"],
    )

    errors = validate_metadata()

    assert any(
        "Invalid primary key" in error
        for error in errors
    )


def test_invalid_foreign_key(monkeypatch):
    monkeypatch.setitem(
        GLOBAL_SCHEMA["BOOKING"],
        "foreign_keys",
        [
            {
                "column": "hotel_id",
                "references_table": "HOTEL",
                "references_column": "invalid_id",
            }
        ],
    )

    errors = validate_metadata()

    assert any(
        "Invalid foreign key reference" in error
        for error in errors
    )


def test_invalid_fragment_site(monkeypatch):
    fragment = FRAGMENTATION["BOOKING"][
        "horizontal_fragments"
    ][0]

    monkeypatch.setitem(fragment, "site_id", 4)

    errors = validate_metadata()

    assert "Invalid site for BOOKING_1." in errors


def test_missing_hotel_replica(monkeypatch):
    monkeypatch.setitem(
        FRAGMENTATION["HOTEL"],
        "replicas",
        [
            {"table": "HOTEL", "site_id": 1},
            {"table": "HOTEL", "site_id": 2},
        ],
    )

    errors = validate_metadata()

    assert (
        "HOTEL must have one replica at each site."
        in errors
    )


def test_overlapping_country_rules(monkeypatch):
    fragment = FRAGMENTATION["BOOKING"][
        "horizontal_fragments"
    ][1]

    monkeypatch.setitem(
        fragment,
        "countries",
        ["PRT", "GBR", "FRA", "ESP", "DEU"],
    )

    errors = validate_metadata()

    assert (
        "Overlapping country fragmentation rules."
        in errors
    )


def test_invalid_null_allocation(monkeypatch):
    fragment = FRAGMENTATION["BOOKING"][
        "horizontal_fragments"
    ][2]

    monkeypatch.setitem(
        fragment,
        "includes_null",
        False,
    )

    errors = validate_metadata()

    assert (
        "NULL countries must belong to exactly one fragment."
        in errors
    )


def test_incomplete_vertical_fragmentation(monkeypatch):
    fragment = FRAGMENTATION["BOOKING"][
        "horizontal_fragments"
    ][2]["vertical_fragments"][1]

    monkeypatch.setitem(
        fragment,
        "columns",
        [
            column
            for column in fragment["columns"]
            if column != "adr"
        ],
    )

    errors = validate_metadata()

    assert (
        "Vertical fragmentation is incomplete."
        in errors
    )


def test_overlapping_vertical_columns(monkeypatch):
    fragment = FRAGMENTATION["BOOKING"][
        "horizontal_fragments"
    ][2]["vertical_fragments"][1]

    monkeypatch.setitem(
        fragment,
        "columns",
        fragment["columns"] + ["country"],
    )

    errors = validate_metadata()

    assert (
        "Vertical fragments share invalid non-key columns."
        in errors
    )


def test_invalid_derived_parent(monkeypatch):
    fragment = FRAGMENTATION["STAY_DETAILS"][
        "fragments"
    ][0]

    monkeypatch.setitem(
        fragment,
        "parent_fragment",
        "UNKNOWN_FRAGMENT",
    )

    errors = validate_metadata()

    assert (
        "Invalid parent fragment: UNKNOWN_FRAGMENT."
        in errors
    )


def test_derived_allocation_mismatch(monkeypatch):
    fragment = FRAGMENTATION["STAY_DETAILS"][
        "fragments"
    ][0]

    monkeypatch.setitem(fragment, "site_id", 2)

    errors = validate_metadata()

    assert (
        "Allocation mismatch for STAY_DETAILS_1."
        in errors
    )
