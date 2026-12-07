
import json
from pathlib import Path

import pandas as pd

from importer.fragmentation import (
    fragment_datasets,
    EXPECTED_ROW_COUNTS
)

from validation.oracle_data_comparison import (
    load_source_datasets,
    normalize_row
)

from validation.fragmentation_correctness import (
    same_relation,
    validate_completeness,
    validate_disjointness,
    validate_predicates,
    validate_reconstruction,
    validate_derived_fragmentation,
    validate_replication,
    validate_null_preservation,
    display_results
)


SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots"


def normalize_dataframe(dataframe):
    """Normalize all values for exact comparison."""

    columns = list(dataframe.columns)

    rows = [
        normalize_row(columns, row)
        for row in dataframe.itertuples(
            index=False,
            name=None
        )
    ]

    return pd.DataFrame(
        rows,
        columns=columns
    )


def load_site_snapshot(site_id, expected_tables):
    """Load and validate one physical site snapshot."""

    path = SNAPSHOT_DIR / f"site{site_id}.json"

    if not path.exists():
        raise FileNotFoundError(
            f"Missing snapshot: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        snapshot = json.load(file)

    if snapshot["site_id"] != site_id:
        raise RuntimeError(
            f"Incorrect site ID in {path.name}"
        )

    tables = snapshot["tables"]

    if set(tables) != set(expected_tables):
        raise RuntimeError(
            f"Incorrect physical tables in Site {site_id}"
        )

    fragments = {}

    for table_name, table in tables.items():

        columns = table["columns"]
        rows = table["rows"]

        expected_columns = list(
            expected_tables[table_name].columns
        )

        if columns != expected_columns:
            raise RuntimeError(
                f"{table_name}: Incorrect columns"
            )

        if any(len(row) != len(columns) for row in rows):
            raise RuntimeError(
                f"{table_name}: Invalid row structure"
            )

        if len(rows) != table["row_count"]:
            raise RuntimeError(
                f"{table_name}: Invalid snapshot row count"
            )

        expected_rows = EXPECTED_ROW_COUNTS[
            site_id
        ][table_name]

        if len(rows) != expected_rows:
            raise RuntimeError(
                f"{table_name}: Incorrect physical row count"
            )

        dataframe = pd.DataFrame(
            rows,
            columns=columns
        )

        fragments[table_name] = (
            normalize_dataframe(dataframe)
        )

        print(
            f"{table_name:<20}"
            f"{len(dataframe):>10,} records loaded"
        )

    return fragments


def load_distributed_fragments(expected_fragments):
    """Load physical snapshots from all three sites."""

    fragments = {}

    for site_id in (1, 2, 3):

        print(f"\nLOADING SITE {site_id}")

        fragments[site_id] = load_site_snapshot(
            site_id,
            expected_fragments[site_id]
        )

    return fragments


def validate_physical_fragments(
    expected_fragments,
    actual_fragments
):
    """Compare each physical table against its source."""

    results = []

    for site_id in (1, 2, 3):

        for table_name, expected in (
            expected_fragments[site_id].items()
        ):

            actual = actual_fragments[
                site_id
            ][table_name]

            expected = normalize_dataframe(expected)

            primary_key = (
                "hotel_id"
                if table_name == "HOTEL"
                else "booking_id"
            )

            results.append(
                (
                    f"Site {site_id} {table_name} identical",
                    True,
                    same_relation(
                        actual,
                        expected,
                        primary_key
                    )
                )
            )

    return results


def main():

    print("=" * 100)
    print("DISTRIBUTED DATABASE CORRECTNESS VALIDATION")
    print("=" * 100)

    # Load exact original CSV values
    raw_datasets = load_source_datasets()

    # Expected physical fragments
    expected_fragments = fragment_datasets(
        raw_datasets
    )

    # Normalize original relations
    datasets = {
        table_name: normalize_dataframe(dataframe)
        for table_name, dataframe in raw_datasets.items()
    }

    # Load actual Oracle snapshots
    fragments = load_distributed_fragments(
        expected_fragments
    )

    results = []

    # Verify every physical table
    results.extend(
        validate_physical_fragments(
            expected_fragments,
            fragments
        )
    )

    # Verify global fragmentation correctness
    results.extend(
        validate_completeness(datasets, fragments)
    )

    results.extend(
        validate_disjointness(fragments)
    )

    results.extend(
        validate_predicates(fragments)
    )

    results.extend(
        validate_reconstruction(
            datasets,
            fragments
        )
    )

    results.extend(
        validate_derived_fragmentation(
            datasets,
            fragments
        )
    )

    results.extend(
        validate_replication(
            datasets,
            fragments
        )
    )

    results.extend(
        validate_null_preservation(
            datasets,
            fragments
        )
    )

    # Verify total physical rows
    total_physical_rows = sum(
        len(dataframe)
        for tables in fragments.values()
        for dataframe in tables.values()
    )

    results.append(
        (
            "Total distributed physical rows",
            271187,
            total_physical_rows
        )
    )

    passed = display_results(results)

    if not passed:

        print("DISTRIBUTED VALIDATION: FAIL")

        raise SystemExit(1)

    print("DISTRIBUTED VALIDATION: PASS")
    print("All global relations match the source dataset.")


if __name__ == "__main__":
    main()
