
import argparse
from pathlib import Path
from decimal import Decimal

import pandas as pd

from importer.fragmentation import fragment_datasets

from importer.oracle_connection import (
    get_connection_config,
    create_connection,
    verify_connection
)

from validation.fragmentation_correctness import (
    display_results
)


DATA_DIR = Path(__file__).resolve().parent.parent / "data"

FETCH_SIZE = 5000

INTEGER_COLUMNS = {
    "hotel_id",
    "booking_id",
    "arrival_year",
    "lead_time",
    "is_canceled",
    "arrival_day",
    "adults",
    "children",
    "babies",
    "weekend_nights",
    "week_nights"
}


def load_source_datasets():
    """Read original CSV values without automatic type inference."""

    datasets = {}

    for table_name in (
        "HOTEL",
        "BOOKING",
        "STAY_DETAILS"
    ):

        dataframe = pd.read_csv(
            DATA_DIR / f"{table_name}.csv",
            dtype=str,
            keep_default_na=False
        )

        # Only empty CSV fields represent NULL
        dataframe = dataframe.replace("", None)

        datasets[table_name] = dataframe

    return datasets


def normalize_value(column, value):
    """Normalize CSV and Oracle values for exact comparison."""

    if pd.isna(value) or value == "":
        return None

    if column in INTEGER_COLUMNS:
        return Decimal(str(value))

    if column == "adr":
        return Decimal(str(value))

    return str(value)


def normalize_row(columns, row):
    """Normalize every attribute in one record."""

    return tuple(
        normalize_value(column, value)
        for column, value in zip(columns, row)
    )


def get_primary_key(table_name):

    if table_name == "HOTEL":
        return "hotel_id"

    return "booking_id"


def build_record_index(
    columns,
    rows,
    primary_key
):
    """Index records by primary key."""

    key_index = columns.index(primary_key)

    records = {}

    invalid_keys = 0
    total_rows = 0

    for row in rows:

        total_rows += 1

        normalized = normalize_row(
            columns,
            row
        )

        key = normalized[key_index]

        if key is None or key in records:

            invalid_keys += 1

            continue

        records[key] = normalized

    return records, invalid_keys, total_rows


def fetch_oracle_records(
    connection,
    table_name,
    columns,
    primary_key
):
    """Fetch physical Oracle data in batches."""

    select_columns = []

    for column in columns:

        if column == "adr":

            # Read NUMBER as exact decimal text
            select_columns.append(
                "TO_CHAR(adr, 'TM9', "
                "'NLS_NUMERIC_CHARACTERS=''.,''') "
                "AS adr"
            )

        else:

            select_columns.append(column)

    sql = (
        f"SELECT {', '.join(select_columns)} "
        f"FROM {table_name}"
    )

    with connection.cursor() as cursor:

        cursor.arraysize = FETCH_SIZE

        cursor.execute(sql)

        def iterate_rows():

            while True:

                batch = cursor.fetchmany(
                    FETCH_SIZE
                )

                if not batch:
                    break

                yield from batch

        return build_record_index(
            columns,
            iterate_rows(),
            primary_key
        )


def compare_table(
    connection,
    table_name,
    dataframe
):
    """Compare one Oracle table against its source fragment."""

    print(f"\nComparing {table_name}...")

    columns = list(dataframe.columns)

    primary_key = get_primary_key(
        table_name
    )

    expected, source_invalid_keys, source_rows = (
        build_record_index(
            columns,
            dataframe.itertuples(
                index=False,
                name=None
            ),
            primary_key
        )
    )

    actual, oracle_invalid_keys, oracle_rows = (
        fetch_oracle_records(
            connection,
            table_name,
            columns,
            primary_key
        )
    )

    expected_keys = set(expected)

    actual_keys = set(actual)

    missing_keys = (
        expected_keys - actual_keys
    )

    unexpected_keys = (
        actual_keys - expected_keys
    )

    common_keys = (
        expected_keys & actual_keys
    )

    mismatched_rows = 0

    mismatched_values = 0

    mismatch_samples = []

    # Compare all attributes of matching records
    for key in sorted(common_keys):

        expected_row = expected[key]

        actual_row = actual[key]

        if expected_row != actual_row:

            mismatched_rows += 1

            for column, exp, act in zip(
                columns,
                expected_row,
                actual_row
            ):

                if exp != act:

                    mismatched_values += 1

                    if len(mismatch_samples) < 10:

                        mismatch_samples.append(
                            (
                                key,
                                column,
                                exp,
                                act
                            )
                        )

    # Count NULL values independently
    expected_nulls = sum(
        value is None
        for row in expected.values()
        for value in row
    )

    actual_nulls = sum(
        value is None
        for row in actual.values()
        for value in row
    )

    identical = (
        source_rows == oracle_rows
        and source_invalid_keys == 0
        and oracle_invalid_keys == 0
        and not missing_keys
        and not unexpected_keys
        and mismatched_rows == 0
    )

    if missing_keys:

        print(
            "Missing key samples:",
            sorted(missing_keys)[:10]
        )

    if unexpected_keys:

        print(
            "Unexpected key samples:",
            sorted(unexpected_keys)[:10]
        )

    if mismatch_samples:

        print("\nAttribute mismatch samples:")

        for key, column, exp, act in mismatch_samples:

            print(
                f"  PK={key}, "
                f"column={column}, "
                f"expected={exp}, "
                f"actual={act}"
            )

    return [
        (
            f"{table_name} row count",
            source_rows,
            oracle_rows
        ),
        (
            f"{table_name} source invalid keys",
            0,
            source_invalid_keys
        ),
        (
            f"{table_name} Oracle invalid keys",
            0,
            oracle_invalid_keys
        ),
        (
            f"{table_name} missing records",
            0,
            len(missing_keys)
        ),
        (
            f"{table_name} unexpected records",
            0,
            len(unexpected_keys)
        ),
        (
            f"{table_name} mismatched rows",
            0,
            mismatched_rows
        ),
        (
            f"{table_name} mismatched values",
            0,
            mismatched_values
        ),
        (
            f"{table_name} NULL values",
            expected_nulls,
            actual_nulls
        ),
        (
            f"{table_name} identical data",
            True,
            identical
        )
    ]


def validate_physical_site(
    connection,
    site_id,
    fragments
):
    """Validate every physical table allocated to one site."""

    results = []

    tables = fragments[site_id]

    for table_name, dataframe in tables.items():

        results.extend(
            compare_table(
                connection,
                table_name,
                dataframe
            )
        )

    return results


def main():

    parser = argparse.ArgumentParser(
        description="Oracle physical data comparison"
    )

    parser.add_argument(
        "--site",
        type=int,
        choices=[1, 2, 3],
        required=True
    )

    args = parser.parse_args()

    site_id = args.site

    print("=" * 100)
    print("ORACLE PHYSICAL DATA COMPARISON")
    print(f"TARGET SITE: {site_id}")
    print("=" * 100)

    datasets = load_source_datasets()

    fragments = fragment_datasets(
        datasets
    )

    config = get_connection_config()

    with create_connection(config) as connection:

        verify_connection(connection)

        # Ensure a consistent read-only snapshot
        connection.rollback()

        with connection.cursor() as cursor:

            cursor.execute(
                "SET TRANSACTION READ ONLY"
            )

        results = validate_physical_site(
            connection,
            site_id,
            fragments
        )

        passed = display_results(results)

        connection.rollback()

    if not passed:

        print("PHYSICAL DATA COMPARISON: FAIL")

        raise SystemExit(1)

    print("PHYSICAL DATA COMPARISON: PASS")
    print("No database records were modified.")


if __name__ == "__main__":
    main()
