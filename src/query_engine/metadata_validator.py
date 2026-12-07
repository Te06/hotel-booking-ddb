
"""Validate global schema and fragmentation metadata consistency."""

from .global_schema import (
    GLOBAL_SCHEMA,
    get_columns,
    get_primary_key,
    get_foreign_keys,
    column_exists,
)

from .fragmentation import (
    FRAGMENTATION,
    get_horizontal_fragments,
    get_vertical_fragments,
    get_physical_fragments,
    get_replicas,
)


VALID_SITES = {1, 2, 3}


def validate_metadata() -> list[str]:
    """Return metadata consistency errors."""

    errors = []

    # 1. Validate global table coverage
    if set(GLOBAL_SCHEMA) != set(FRAGMENTATION):
        errors.append(
            "Global schema and fragmentation tables do not match."
        )

    # 2. Validate primary and foreign keys
    for table_name in GLOBAL_SCHEMA:

        columns = set(get_columns(table_name))

        for key in get_primary_key(table_name):
            if key not in columns:
                errors.append(
                    f"Invalid primary key: {table_name}.{key}"
                )

        for fk in get_foreign_keys(table_name):

            if fk["column"] not in columns:
                errors.append(
                    f"Invalid foreign key in {table_name}."
                )

            if not column_exists(
                fk["references_table"],
                fk["references_column"],
            ):
                errors.append(
                    f"Invalid foreign key reference in {table_name}."
                )

    # 3. Validate physical fragments
    for table_name in GLOBAL_SCHEMA:

        if table_name not in FRAGMENTATION:
            continue

        global_columns = set(get_columns(table_name))
        primary_key = set(get_primary_key(table_name))

        for fragment in get_physical_fragments(table_name):

            fragment_columns = set(fragment["columns"])
            fragment_name = fragment["name"]

            if fragment["site_id"] not in VALID_SITES:
                errors.append(
                    f"Invalid site for {fragment_name}."
                )

            if not fragment_columns.issubset(global_columns):
                errors.append(
                    f"Unknown columns in {fragment_name}."
                )

            if not primary_key.issubset(fragment_columns):
                errors.append(
                    f"Missing primary key in {fragment_name}."
                )

    # 4. Validate full replication
    replicas = get_replicas("HOTEL")
    replica_sites = [r["site_id"] for r in replicas]

    if (
        set(replica_sites) != VALID_SITES
        or len(replica_sites) != len(VALID_SITES)
    ):
        errors.append(
            "HOTEL must have one replica at each site."
        )

    # 5. Validate horizontal country allocation
    booking_fragments = get_horizontal_fragments("BOOKING")

    included_countries = set()
    excluded_countries = set()
    complement_count = 0
    null_fragment_count = 0

    for fragment in booking_fragments:

        countries = set(fragment.get("countries", []))

        if included_countries.intersection(countries):
            errors.append(
                "Overlapping country fragmentation rules."
            )

        included_countries.update(countries)

        if "excluded_countries" in fragment:
            complement_count += 1
            excluded_countries.update(
                fragment["excluded_countries"]
            )

        if fragment.get("includes_null", False):
            null_fragment_count += 1

    if complement_count != 1:
        errors.append(
            "Exactly one complement fragment is required."
        )

    if included_countries != excluded_countries:
        errors.append(
            "Inconsistent country fragmentation rules."
        )

    if null_fragment_count != 1:
        errors.append(
            "NULL countries must belong to exactly one fragment."
        )

    # 6. Validate vertical fragmentation
    vertical_fragments = get_vertical_fragments("BOOKING_3")

    if len(vertical_fragments) != 2:
        errors.append(
            "BOOKING_3 must contain two vertical fragments."
        )

    else:
        columns_a = set(vertical_fragments[0]["columns"])
        columns_b = set(vertical_fragments[1]["columns"])

        global_columns = set(get_columns("BOOKING"))
        primary_key = set(get_primary_key("BOOKING"))

        if columns_a.union(columns_b) != global_columns:
            errors.append(
                "Vertical fragmentation is incomplete."
            )

        if columns_a.intersection(columns_b) != primary_key:
            errors.append(
                "Vertical fragments share invalid non-key columns."
            )

    # 7. Validate derived horizontal fragmentation
    booking_locations = {
        f["name"]: f["site_id"]
        for f in get_physical_fragments("BOOKING")
    }

    for fragment in get_horizontal_fragments("STAY_DETAILS"):

        parent = fragment["parent_fragment"]

        if parent not in booking_locations:
            errors.append(
                f"Invalid parent fragment: {parent}."
            )

        elif booking_locations[parent] != fragment["site_id"]:
            errors.append(
                f"Allocation mismatch for {fragment['name']}."
            )

    return errors
