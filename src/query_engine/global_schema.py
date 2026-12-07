
"""Global database schema metadata for the Hotel Booking system."""

GLOBAL_SCHEMA = {
    "HOTEL": {
        "columns": [
            "hotel_id",
            "hotel_name",
        ],
        "primary_key": ["hotel_id"],
        "foreign_keys": [],
    },

    "BOOKING": {
        "columns": [
            "booking_id",
            "hotel_id",
            "arrival_year",
            "country",
            "customer_type",
            "market_segment",
            "lead_time",
            "adr",
            "is_canceled",
        ],
        "primary_key": ["booking_id"],
        "foreign_keys": [
            {
                "column": "hotel_id",
                "references_table": "HOTEL",
                "references_column": "hotel_id",
            }
        ],
    },

    "STAY_DETAILS": {
        "columns": [
            "booking_id",
            "arrival_month",
            "arrival_day",
            "adults",
            "children",
            "babies",
            "weekend_nights",
            "week_nights",
            "reserved_room_type",
            "meal",
        ],
        "primary_key": ["booking_id"],
        "foreign_keys": [
            {
                "column": "booking_id",
                "references_table": "BOOKING",
                "references_column": "booking_id",
            }
        ],
    },
}


def table_exists(table_name: str) -> bool:
    """Check whether a global table exists."""
    return table_name.upper() in GLOBAL_SCHEMA


def get_columns(table_name: str) -> list[str]:
    """Return all columns of a global table."""
    table_name = table_name.upper()

    if not table_exists(table_name):
        raise ValueError(f"Unknown table: {table_name}")

    return GLOBAL_SCHEMA[table_name]["columns"].copy()


def column_exists(table_name: str, column_name: str) -> bool:
    """Check whether a column exists in a global table."""
    if not table_exists(table_name):
        return False

    return column_name.lower() in get_columns(table_name)


def get_primary_key(table_name: str) -> list[str]:
    """Return the primary key of a global table."""
    table_name = table_name.upper()

    if not table_exists(table_name):
        raise ValueError(f"Unknown table: {table_name}")

    return GLOBAL_SCHEMA[table_name]["primary_key"].copy()


def get_foreign_keys(table_name: str) -> list[dict]:
    """Return the foreign keys of a global table."""
    table_name = table_name.upper()

    if not table_exists(table_name):
        raise ValueError(f"Unknown table: {table_name}")

    return [
        fk.copy()
        for fk in GLOBAL_SCHEMA[table_name]["foreign_keys"]
    ]
