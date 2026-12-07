
import pytest

from src.query_engine.fragmentation import (
    get_fragmentation_type,
    get_horizontal_fragments,
    get_vertical_fragments,
    get_replicas,
    get_physical_fragments,
    get_fragment_location,
)


def test_hotel_fragmentation_type():
    assert get_fragmentation_type("HOTEL") == "FULL_REPLICATION"


def test_booking_fragmentation_type():
    assert get_fragmentation_type("BOOKING") == "MIXED"


def test_stay_details_fragmentation_type():
    assert (
        get_fragmentation_type("STAY_DETAILS")
        == "DERIVED_HORIZONTAL"
    )


def test_booking_horizontal_fragments():
    fragments = get_horizontal_fragments("BOOKING")

    assert [f["name"] for f in fragments] == [
        "BOOKING_1",
        "BOOKING_2",
        "BOOKING_3",
    ]


def test_booking_vertical_fragments():
    fragments = get_vertical_fragments("BOOKING_3")

    assert [f["name"] for f in fragments] == [
        "BOOKING_3A",
        "BOOKING_3B",
    ]


def test_booking_physical_fragments():
    fragments = get_physical_fragments("BOOKING")

    assert [f["name"] for f in fragments] == [
        "BOOKING_1",
        "BOOKING_2",
        "BOOKING_3A",
        "BOOKING_3B",
    ]


def test_hotel_replicas():
    replicas = get_replicas("HOTEL")

    assert len(replicas) == 3
    assert [r["site_id"] for r in replicas] == [1, 2, 3]


def test_hotel_replica_locations():
    assert get_fragment_location("HOTEL") == [1, 2, 3]


def test_booking_fragment_locations():
    assert get_fragment_location("BOOKING_1") == [1]
    assert get_fragment_location("BOOKING_2") == [2]
    assert get_fragment_location("BOOKING_3A") == [3]
    assert get_fragment_location("BOOKING_3B") == [3]


def test_stay_details_fragments():
    fragments = get_horizontal_fragments("STAY_DETAILS")

    assert [f["name"] for f in fragments] == [
        "STAY_DETAILS_1",
        "STAY_DETAILS_2",
        "STAY_DETAILS_3",
    ]


def test_derived_fragment_relationships():
    fragments = get_horizontal_fragments("STAY_DETAILS")

    assert fragments[0]["parent_fragment"] == "BOOKING_1"
    assert fragments[1]["parent_fragment"] == "BOOKING_2"
    assert fragments[2]["parent_fragment"] == "BOOKING_3A"


def test_stay_details_locations():
    assert get_fragment_location("STAY_DETAILS_1") == [1]
    assert get_fragment_location("STAY_DETAILS_2") == [2]
    assert get_fragment_location("STAY_DETAILS_3") == [3]


def test_country_fragmentation_rules():
    fragments = get_horizontal_fragments("BOOKING")

    assert fragments[0]["countries"] == ["PRT"]

    assert set(fragments[1]["countries"]) == {
        "GBR", "FRA", "ESP", "DEU"
    }

    assert set(fragments[2]["excluded_countries"]) == {
        "PRT", "GBR", "FRA", "ESP", "DEU"
    }


def test_null_country_allocation():
    fragments = get_horizontal_fragments("BOOKING")

    assert fragments[0]["includes_null"] is False
    assert fragments[1]["includes_null"] is False
    assert fragments[2]["includes_null"] is True


def test_virtual_fragment():
    fragments = get_horizontal_fragments("BOOKING")

    assert fragments[2]["virtual"] is True

    with pytest.raises(ValueError):
        get_fragment_location("BOOKING_3")


def test_vertical_fragment_join_key():
    fragments = get_horizontal_fragments("BOOKING")

    assert fragments[2]["join_key"] == "booking_id"

    for fragment in get_vertical_fragments("BOOKING_3"):
        assert "booking_id" in fragment["columns"]


def test_unknown_table():
    with pytest.raises(ValueError):
        get_fragmentation_type("UNKNOWN_TABLE")


def test_unknown_fragment():
    with pytest.raises(ValueError):
        get_fragment_location("UNKNOWN_FRAGMENT")


def test_case_insensitive_lookup():
    assert get_fragment_location("booking_3a") == [3]
    assert get_fragmentation_type("hotel") == "FULL_REPLICATION"


def test_metadata_is_not_modified():
    fragments = get_horizontal_fragments("BOOKING")
    fragments[0]["countries"].append("INVALID")

    original = get_horizontal_fragments("BOOKING")

    assert original[0]["countries"] == ["PRT"]
