
import pytest

from src.query_engine.reconstruction import (
    fragment_node,
    build_reconstruction_tree,
)


def test_fragment_node():
    assert fragment_node("BOOKING_1", 1) == {
        "type": "FRAGMENT",
        "name": "BOOKING_1",
        "site_id": 1,
    }


def test_hotel_replica_site1():
    tree = build_reconstruction_tree("HOTEL", 1)

    assert tree["type"] == "FRAGMENT"
    assert tree["name"] == "HOTEL"
    assert tree["site_id"] == 1


def test_hotel_replica_site2():
    tree = build_reconstruction_tree("HOTEL", 2)

    assert tree["site_id"] == 2


def test_hotel_replica_site3():
    tree = build_reconstruction_tree("HOTEL", 3)

    assert tree["site_id"] == 3


def test_booking_root_operation():
    tree = build_reconstruction_tree("BOOKING", 1)

    assert tree["type"] == "UNION_ALL"
    assert len(tree["children"]) == 3


def test_booking_site1_fragment():
    tree = build_reconstruction_tree("BOOKING", 1)

    assert tree["children"][0] == {
        "type": "FRAGMENT",
        "name": "BOOKING_1",
        "site_id": 1,
    }


def test_booking_site2_fragment():
    tree = build_reconstruction_tree("BOOKING", 1)

    assert tree["children"][1] == {
        "type": "FRAGMENT",
        "name": "BOOKING_2",
        "site_id": 2,
    }


def test_booking_site3_join():
    tree = build_reconstruction_tree("BOOKING", 1)
    join_node = tree["children"][2]

    assert join_node["type"] == "JOIN"
    assert join_node["join_type"] == "INNER"

    assert join_node["condition"] == (
        "BOOKING_3A.booking_id = BOOKING_3B.booking_id"
    )

    assert len(join_node["children"]) == 2


def test_booking_vertical_fragments():
    tree = build_reconstruction_tree("BOOKING", 1)
    children = tree["children"][2]["children"]

    assert [node["name"] for node in children] == [
        "BOOKING_3A",
        "BOOKING_3B",
    ]

    assert all(
        node["site_id"] == 3
        for node in children
    )


def test_booking_virtual_fragment_not_used():
    tree = build_reconstruction_tree("BOOKING", 1)

    def collect_fragment_names(node):
        if node["type"] == "FRAGMENT":
            return [node["name"]]

        names = []

        for child in node.get("children", []):
            names.extend(collect_fragment_names(child))

        return names

    names = collect_fragment_names(tree)

    assert "BOOKING_3" not in names

    assert set(names) == {
        "BOOKING_1",
        "BOOKING_2",
        "BOOKING_3A",
        "BOOKING_3B",
    }


def test_stay_details_reconstruction():
    tree = build_reconstruction_tree(
        "STAY_DETAILS", 1
    )

    assert tree["type"] == "UNION_ALL"
    assert len(tree["children"]) == 3

    assert [
        node["name"] for node in tree["children"]
    ] == [
        "STAY_DETAILS_1",
        "STAY_DETAILS_2",
        "STAY_DETAILS_3",
    ]

    assert [
        node["site_id"] for node in tree["children"]
    ] == [1, 2, 3]


def test_booking_independent_of_coordinator():
    assert (
        build_reconstruction_tree("BOOKING", 1)
        == build_reconstruction_tree("BOOKING", 2)
        == build_reconstruction_tree("BOOKING", 3)
    )


def test_case_insensitive_table_name():
    assert (
        build_reconstruction_tree("booking", 1)
        == build_reconstruction_tree("BOOKING", 1)
    )


def test_invalid_site():
    with pytest.raises(ValueError):
        build_reconstruction_tree("HOTEL", 4)


def test_unknown_table():
    with pytest.raises(ValueError):
        build_reconstruction_tree("CUSTOMER", 1)


def test_reconstruction_tree_is_independent():
    tree = build_reconstruction_tree("BOOKING", 1)

    tree["children"].clear()

    new_tree = build_reconstruction_tree("BOOKING", 1)

    assert len(new_tree["children"]) == 3
