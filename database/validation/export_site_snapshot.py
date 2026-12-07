
import argparse
import json
from pathlib import Path

from importer.fragmentation import (
    fragment_datasets,
    EXPECTED_ROW_COUNTS
)

from importer.oracle_connection import (
    get_connection_config,
    create_connection,
    verify_connection
)

from validation.oracle_data_comparison import (
    load_source_datasets,
    fetch_oracle_records,
    get_primary_key,
    validate_physical_site
)

from validation.fragmentation_correctness import (
    display_results
)


SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots"


def export_snapshot(connection, site_id, fragments):
    """Export physical Oracle records to a JSON snapshot."""

    snapshot = {
        "site_id": site_id,
        "tables": {}
    }

    for table_name, dataframe in fragments[site_id].items():

        columns = list(dataframe.columns)

        primary_key = get_primary_key(table_name)

        records, invalid_keys, total_rows = (
            fetch_oracle_records(
                connection,
                table_name,
                columns,
                primary_key
            )
        )

        expected_rows = EXPECTED_ROW_COUNTS[
            site_id
        ][table_name]

        if invalid_keys != 0:
            raise RuntimeError(
                f"{table_name}: Invalid primary keys"
            )

        if total_rows != expected_rows:
            raise RuntimeError(
                f"{table_name}: Incorrect row count"
            )

        rows = []

        for key in sorted(records):

            row = records[key]

            # Preserve exact numeric values and NULL
            serialized_row = [
                None if value is None else str(value)
                for value in row
            ]

            rows.append(serialized_row)

        snapshot["tables"][table_name] = {
            "columns": columns,
            "row_count": total_rows,
            "rows": rows
        }

        print(
            f"{table_name:<20}"
            f"{total_rows:>10,} records exported"
        )

    return snapshot


def save_snapshot(snapshot, site_id):
    """Save the snapshot to a local JSON file."""

    SNAPSHOT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        SNAPSHOT_DIR / f"site{site_id}.json"
    )

    temporary_path = output_path.with_suffix(".tmp")

    with temporary_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            snapshot,
            file,
            ensure_ascii=False,
            separators=(",", ":")
        )

    temporary_path.replace(output_path)

    total_rows = sum(
        table["row_count"]
        for table in snapshot["tables"].values()
    )

    print("\n" + "=" * 60)
    print(f"Site: {site_id}")
    print(f"Total physical rows: {total_rows:,}")
    print(f"Snapshot: {output_path}")
    print("SNAPSHOT EXPORT: SUCCESS")
    print("=" * 60)


def main():

    parser = argparse.ArgumentParser(
        description="Export Oracle site snapshot"
    )

    parser.add_argument(
        "--site",
        type=int,
        choices=[1, 2, 3],
        required=True
    )

    args = parser.parse_args()

    site_id = args.site

    datasets = load_source_datasets()

    fragments = fragment_datasets(datasets)

    config = get_connection_config()

    with create_connection(config) as connection:

        verify_connection(connection)

        connection.rollback()

        with connection.cursor() as cursor:

            cursor.execute(
                "SET TRANSACTION READ ONLY"
            )

        try:

            # Validate Oracle data before exporting
            results = validate_physical_site(
                connection,
                site_id,
                fragments
            )

            if not display_results(results):
                raise RuntimeError(
                    "Physical data comparison failed."
                )

            snapshot = export_snapshot(
                connection,
                site_id,
                fragments
            )

            save_snapshot(snapshot, site_id)

        finally:

            connection.rollback()

    print("No database records were modified.")


if __name__ == "__main__":
    main()
