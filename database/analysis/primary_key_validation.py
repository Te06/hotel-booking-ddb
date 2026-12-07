# Kiểm tra PK


from analysis.data_loader import load_datasets


def validate_primary_keys(datasets):
    """Validate primary keys of all datasets."""

    print("\n" + "=" * 60)
    print("PRIMARY KEY VALIDATION")
    print("=" * 60)

    primary_keys = {
        "HOTEL": "hotel_id",
        "BOOKING": "booking_id",
        "STAY_DETAILS": "booking_id"
    }

    for name, df in datasets.items():
        pk = primary_keys[name]

        print(f"\nTABLE: {name}")
        print(f"Primary key: {pk}")

        total_rows = len(df)
        null_count = df[pk].isna().sum()
        unique_count = df[pk].nunique()

        duplicate_count = df[pk].duplicated(
            keep=False
        ).sum()

        duplicate_records = df.duplicated().sum()

        print(f"Total records: {total_rows:,}")
        print(f"Unique primary keys: {unique_count:,}")
        print(f"NULL primary keys: {null_count}")
        print(f"Duplicate primary key rows: {duplicate_count}")
        print(f"Duplicate full records: {duplicate_records}")

        if null_count == 0 and duplicate_count == 0:
            print("Validation status: PASS")
        else:
            print("Validation status: FAIL")

            print("\nInvalid records:")
            print(
                df[
                    df[pk].isna()
                    | df[pk].duplicated(keep=False)
                ].head(10).to_string(index=False)
            )


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()
    validate_primary_keys(datasets)
