
import pandas as pd
from decimal import Decimal


BATCH_SIZE = 5000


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


def convert_value(column, value):
    """Convert pandas values to Oracle-compatible values."""

    # Preserve missing values as Oracle NULL
    if pd.isna(value):
        return None

    # Convert integer attributes
    if column in INTEGER_COLUMNS:
        return int(value)

    # Preserve decimal precision for ADR
    if column == "adr":
        return Decimal(str(value))

    # Convert string attributes
    return str(value)


def dataframe_to_records(dataframe):
    """Convert DataFrame rows into Oracle bind records."""

    columns = list(dataframe.columns)

    records = []

    for row in dataframe.itertuples(
        index=False,
        name=None
    ):

        converted_row = tuple(
            convert_value(column, value)
            for column, value in zip(columns, row)
        )

        records.append(converted_row)

    return records


def verify_target_tables(connection, tables):
    """Verify that all required physical tables exist."""

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT table_name
            FROM user_tables
        """)

        existing_tables = {
            row[0]
            for row in cursor.fetchall()
        }

    missing_tables = (
        set(tables) - existing_tables
    )

    if missing_tables:
        raise RuntimeError(
            f"Missing Oracle tables: {missing_tables}"
        )

    print("Target tables verification: PASS")


def verify_tables_empty(connection, tables):
    """Prevent duplicate imports into non-empty tables."""

    with connection.cursor() as cursor:

        for table_name in tables:

            cursor.execute(
                f"SELECT COUNT(*) FROM {table_name}"
            )

            row_count = cursor.fetchone()[0]

            if row_count != 0:
                raise RuntimeError(
                    f"{table_name} already contains "
                    f"{row_count:,} records. "
                    "Import cancelled."
                )

    print("Empty tables verification: PASS")


def insert_dataframe(
    connection,
    table_name,
    dataframe
):
    """Insert DataFrame records using batch inserts."""

    columns = list(dataframe.columns)

    column_names = ", ".join(columns)

    placeholders = ", ".join(
        f":{index + 1}"
        for index in range(len(columns))
    )

    sql = (
        f"INSERT INTO {table_name} "
        f"({column_names}) "
        f"VALUES ({placeholders})"
    )

    records = dataframe_to_records(
        dataframe
    )

    total_records = len(records)

    print(f"\nImporting {table_name}")
    print(f"Total records: {total_records:,}")

    inserted = 0

    with connection.cursor() as cursor:

        for start in range(
            0,
            total_records,
            BATCH_SIZE
        ):

            batch = records[
                start:start + BATCH_SIZE
            ]

            cursor.executemany(
                sql,
                batch
            )

            inserted += len(batch)

            print(
                f"Inserted: {inserted:,}"
                f"/{total_records:,}"
            )

    print(f"{table_name}: INSERT COMPLETE")

    return inserted


def import_site_data(
    connection,
    site_id,
    fragments
):
    """Import all physical fragments for one site."""

    tables = fragments[site_id]

    print("\n" + "=" * 60)
    print(f"DATA IMPORT - SITE {site_id}")
    print("=" * 60)

    verify_target_tables(
        connection,
        tables
    )

    verify_tables_empty(
        connection,
        tables
    )

    total_inserted = 0

    # Dictionary order follows foreign key dependencies
    for table_name, dataframe in tables.items():

        inserted = insert_dataframe(
            connection,
            table_name,
            dataframe
        )

        total_inserted += inserted

    print("\n" + "=" * 60)

    print(
        f"Total inserted rows: "
        f"{total_inserted:,}"
    )

    print("All insert operations completed.")
    print("Transaction is not committed yet.")

    print("=" * 60)

    return total_inserted
