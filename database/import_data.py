
import argparse

from analysis.data_loader import load_datasets
from analysis.csv_validation import validate_csv_format

from importer.fragmentation import (
    fragment_datasets,
    validate_fragment_counts
)

from importer.oracle_connection import (
    get_connection_config,
    create_connection,
    verify_connection
)

from importer.data_importer import (
    import_site_data
)

from importer.import_validation import (
    validate_imported_rows
)


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Hotel Booking Distributed "
            "Database Import Tool"
        )
    )

    parser.add_argument(
        "--site",
        type=int,
        choices=[1, 2, 3],
        required=True,
        help="Target physical database site"
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate fragments without database import"
    )

    args = parser.parse_args()

    site_id = args.site

    print("=" * 60)
    print("HOTEL BOOKING DISTRIBUTED DATABASE")
    print(f"TARGET SITE: {site_id}")
    print("=" * 60)

    # Validate source CSV files
    if not validate_csv_format():
        raise SystemExit(1)

    # Load source datasets
    datasets = load_datasets()

    # Generate physical fragments
    fragments = fragment_datasets(
        datasets
    )

    # Validate fragment counts
    if not validate_fragment_counts(
        fragments
    ):
        raise SystemExit(1)

    print(f"\nSelected Site: {site_id}")

    for table_name, dataframe in (
        fragments[site_id].items()
    ):

        print(
            f"{table_name}: "
            f"{len(dataframe):,} records"
        )

    # Dry run mode
    if args.dry_run:

        print("\nDRY RUN: PASS")
        print("No data was written to Oracle.")

        return

    # Oracle connection configuration
    config = get_connection_config()

    with create_connection(config) as connection:

        try:

            verify_connection(connection)

            confirmation = input(
                f"\nImport data into Site {site_id}? "
                "[yes/no]: "
            ).strip().lower()

            if confirmation != "yes":

                print("Import cancelled.")

                return

            import_site_data(
                connection,
                site_id,
                fragments
            )

            passed = validate_imported_rows(
                connection,
                site_id
            )

            if not passed:

                raise RuntimeError(
                    "Import validation failed."
                )

            # Commit only after validation passes
            connection.commit()

            print("\nTRANSACTION COMMIT: SUCCESS")
            print("DATA IMPORT: SUCCESS")

        except Exception as error:

            connection.rollback()

            print("\nTRANSACTION ROLLBACK")
            print(f"Import failed: {error}")

            raise


if __name__ == "__main__":
    main()
