
from importer.fragmentation import EXPECTED_ROW_COUNTS


def validate_imported_rows(
    connection,
    site_id
):
    """Validate physical row counts after insertion."""

    print("\n" + "=" * 60)
    print(f"IMPORT VALIDATION - SITE {site_id}")
    print("=" * 60)

    expected_tables = EXPECTED_ROW_COUNTS[
        site_id
    ]

    all_passed = True

    total_actual = 0
    total_expected = 0

    with connection.cursor() as cursor:

        for table_name, expected in (
            expected_tables.items()
        ):

            cursor.execute(
                f"SELECT COUNT(*) FROM {table_name}"
            )

            actual = cursor.fetchone()[0]

            passed = actual == expected

            status = (
                "PASS" if passed else "FAIL"
            )

            print(
                f"{table_name:<20} "
                f"Actual: {actual:>7,} | "
                f"Expected: {expected:>7,} | "
                f"{status}"
            )

            total_actual += actual
            total_expected += expected

            if not passed:
                all_passed = False

    print("\n" + "=" * 60)

    print(
        f"Total actual rows: "
        f"{total_actual:,}"
    )

    print(
        f"Total expected rows: "
        f"{total_expected:,}"
    )

    print(
        "OVERALL IMPORT VALIDATION:",
        "PASS" if all_passed else "FAIL"
    )

    print("=" * 60)

    return all_passed
