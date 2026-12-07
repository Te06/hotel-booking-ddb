
"""Fragmentation and allocation metadata for the distributed database."""

from .global_schema import get_columns


FRAGMENTATION = {
    "HOTEL": {
        "type": "FULL_REPLICATION",
        "replicas": [
            {"table": "HOTEL", "site_id": 1},
            {"table": "HOTEL", "site_id": 2},
            {"table": "HOTEL", "site_id": 3},
        ],
    },

    "BOOKING": {
        "type": "MIXED",
        "horizontal_attribute": "country",

        "horizontal_fragments": [
            {
                "name": "BOOKING_1",
                "site_id": 1,
                "predicate": "country = 'PRT'",
                "countries": ["PRT"],
                "includes_null": False,
                "columns": get_columns("BOOKING"),
            },

            {
                "name": "BOOKING_2",
                "site_id": 2,
                "predicate": (
                    "country IN ('GBR', 'FRA', 'ESP', 'DEU')"
                ),
                "countries": ["GBR", "FRA", "ESP", "DEU"],
                "includes_null": False,
                "columns": get_columns("BOOKING"),
            },

            {
                "name": "BOOKING_3",
                "site_id": 3,
                "predicate": (
                    "country NOT IN "
                    "('PRT', 'GBR', 'FRA', 'ESP', 'DEU') "
                    "OR country IS NULL"
                ),
                "excluded_countries": [
                    "PRT", "GBR", "FRA", "ESP", "DEU"
                ],
                "includes_null": True,
                "virtual": True,

                "vertical_fragments": [
                    {
                        "name": "BOOKING_3A",
                        "site_id": 3,
                        "columns": [
                            "booking_id",
                            "hotel_id",
                            "arrival_year",
                            "country",
                            "customer_type",
                        ],
                    },
                    {
                        "name": "BOOKING_3B",
                        "site_id": 3,
                        "columns": [
                            "booking_id",
                            "market_segment",
                            "lead_time",
                            "adr",
                            "is_canceled",
                        ],
                    },
                ],

                "join_key": "booking_id",
            },
        ],
    },

    "STAY_DETAILS": {
        "type": "DERIVED_HORIZONTAL",
        "parent_table": "BOOKING",
        "join_key": "booking_id",

        "fragments": [
            {
                "name": "STAY_DETAILS_1",
                "site_id": 1,
                "parent_fragment": "BOOKING_1",
                "columns": get_columns("STAY_DETAILS"),
            },
            {
                "name": "STAY_DETAILS_2",
                "site_id": 2,
                "parent_fragment": "BOOKING_2",
                "columns": get_columns("STAY_DETAILS"),
            },
            {
                "name": "STAY_DETAILS_3",
                "site_id": 3,
                "parent_fragment": "BOOKING_3A",
                "columns": get_columns("STAY_DETAILS"),
            },
        ],
    },
}


from copy import deepcopy


def get_fragmentation_type(table_name: str) -> str:
    """Return the fragmentation type of a global table."""
    table_name = table_name.upper()

    if table_name not in FRAGMENTATION:
        raise ValueError(f"Unknown table: {table_name}")

    return FRAGMENTATION[table_name]["type"]


def get_horizontal_fragments(table_name: str) -> list[dict]:
    """Return horizontal fragments of a global table."""
    table_name = table_name.upper()
    fragmentation_type = get_fragmentation_type(table_name)

    metadata = FRAGMENTATION[table_name]

    if fragmentation_type == "MIXED":
        return deepcopy(metadata["horizontal_fragments"])

    if fragmentation_type == "DERIVED_HORIZONTAL":
        return deepcopy(metadata["fragments"])

    return []


def get_vertical_fragments(fragment_name: str) -> list[dict]:
    """Return vertical fragments of a horizontal fragment."""
    fragment_name = fragment_name.upper()

    for fragment in get_horizontal_fragments("BOOKING"):
        if fragment["name"] == fragment_name:
            return deepcopy(fragment.get("vertical_fragments", []))

    raise ValueError(f"Unknown horizontal fragment: {fragment_name}")


def get_replicas(table_name: str) -> list[dict]:
    """Return available replicas of a global table."""
    table_name = table_name.upper()
    get_fragmentation_type(table_name)

    return deepcopy(
        FRAGMENTATION[table_name].get("replicas", [])
    )


def get_physical_fragments(table_name: str) -> list[dict]:
    """Return physical fragments of a global table."""
    table_name = table_name.upper()
    fragmentation_type = get_fragmentation_type(table_name)

    if fragmentation_type == "FULL_REPLICATION":
        return [
            {
                "name": replica["table"],
                "site_id": replica["site_id"],
                "columns": get_columns(table_name),
            }
            for replica in get_replicas(table_name)
        ]

    physical_fragments = []

    for fragment in get_horizontal_fragments(table_name):
        if fragment.get("virtual", False):
            physical_fragments.extend(
                fragment.get("vertical_fragments", [])
            )
        else:
            physical_fragments.append(fragment)

    return deepcopy(physical_fragments)


def get_fragment_location(fragment_name: str) -> list[int]:
    """Return all sites storing a physical fragment."""
    fragment_name = fragment_name.upper()
    locations = set()

    for table_name in FRAGMENTATION:
        for fragment in get_physical_fragments(table_name):
            if fragment["name"] == fragment_name:
                locations.add(fragment["site_id"])

    if not locations:
        raise ValueError(
            f"Unknown physical fragment: {fragment_name}"
        )

    return sorted(locations)
