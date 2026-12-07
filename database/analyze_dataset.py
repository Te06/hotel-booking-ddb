
import pandas as pd
from pathlib import Path

# Dataset directory
DATA_DIR = Path(__file__).resolve().parent / "data"

# Load datasets
hotel = pd.read_csv(DATA_DIR / "HOTEL.csv")
booking = pd.read_csv(DATA_DIR / "BOOKING.csv")
stay_details = pd.read_csv(DATA_DIR / "STAY_DETAILS.csv")

datasets = {
    "HOTEL": hotel,
    "BOOKING": booking,
    "STAY_DETAILS": stay_details
}

# Analyze each dataset
for name, df in datasets.items():
    print("\n" + "=" * 60)
    print(f"TABLE: {name}")
    print("=" * 60)

    print(f"Rows: {df.shape[0]}")
    print(f"Columns: {df.shape[1]}")

    print("\nCOLUMN NAMES:")
    print(df.columns.tolist())

    print("\nDATA TYPES:")
    print(df.dtypes)

    print("\nFIRST 5 RECORDS:")
    print(df.head().to_string(index=False))



# Analyze missing values and blank strings
print("\n" + "=" * 60)
print("MISSING VALUE ANALYSIS")
print("=" * 60)

for name, df in datasets.items():
    print(f"\nTABLE: {name}")

    # Count missing values
    print("\nNULL VALUES:")
    print(df.isna().sum())

    # Read original text without automatic NA conversion
    raw_df = pd.read_csv(
        DATA_DIR / f"{name}.csv",
        dtype=str,
        keep_default_na=False
    )

    print("\nEMPTY STRINGS:")
    print(raw_df.eq("").sum())

    print("\nWHITESPACE-ONLY STRINGS:")
    whitespace = raw_df.apply(
        lambda col: col.str.fullmatch(r"\s+", na=False)
    )
    print(whitespace.sum())

    print("\nRECORDS WITH MISSING VALUES:")
    missing_rows = df[df.isna().any(axis=1)]
    print(f"Total: {len(missing_rows)}")
    print(missing_rows.head(10).to_string(index=False))


# Analyze string lengths
print("\n" + "=" * 60)
print("STRING LENGTH ANALYSIS")
print("=" * 60)

for name, df in datasets.items():
    print(f"\nTABLE: {name}")

    # Select string columns
    string_columns = df.select_dtypes(
        include=["object", "string"]
    ).columns

    for column in string_columns:
        values = df[column].dropna().astype(str)
        lengths = values.str.len()

        print(f"\nColumn: {column}")
        print(f"Min length: {lengths.min()}")
        print(f"Max length: {lengths.max()}")
        print(f"Unique values: {values.nunique()}")

        print("Longest values:")
        print(
            values[lengths == lengths.max()]
            .unique()
            .tolist()[:10]
        )

        if values.nunique() <= 20:
            print("Distinct values:")
            print(sorted(values.unique().tolist()))


# Analyze numeric ranges
from decimal import Decimal

print("\n" + "=" * 60)
print("NUMERIC RANGE ANALYSIS")
print("=" * 60)

for name, df in datasets.items():
    print(f"\nTABLE: {name}")

    numeric_columns = df.select_dtypes(
        include=["number"]
    ).columns

    raw_df = pd.read_csv(
        DATA_DIR / f"{name}.csv",
        dtype=str,
        keep_default_na=False
    )

    for column in numeric_columns:
        values = df[column].dropna()

        print(f"\nColumn: {column}")
        print(f"Min value: {values.min()}")
        print(f"Max value: {values.max()}")
        print(f"Negative values: {(values < 0).sum()}")
        print(f"Zero values: {(values == 0).sum()}")
        print(f"NULL values: {df[column].isna().sum()}")

        non_integer = (values % 1 != 0).sum()
        print(f"Non-integer values: {non_integer}")

        # Check decimal precision from original CSV
        raw_values = raw_df.loc[
            raw_df[column] != "", column
        ]

        max_decimal_places = max(
            (
                max(
                    0,
                    -Decimal(value).as_tuple().exponent
                )
                for value in raw_values
            ),
            default=0
        )

        print(f"Max decimal places: {max_decimal_places}")

        if values.nunique() <= 20:
            print("Distinct values:")
            print(sorted(values.unique().tolist()))



# Analyze country distribution
print("\n" + "=" * 60)
print("COUNTRY DISTRIBUTION ANALYSIS")
print("=" * 60)

country = booking["country"]

# Count bookings by country
print("\nCOUNTRY DISTRIBUTION:")
print(country.value_counts(dropna=False).to_string())

print(f"\nUnique countries: {country.nunique()}")
print(f"NULL countries: {country.isna().sum()}")

# Fragmentation predicates
site1_countries = ["PRT"]
site2_countries = ["GBR", "FRA", "ESP", "DEU"]

site1_mask = country.isin(site1_countries)
site2_mask = country.isin(site2_countries)

site3_mask = (
    ~country.isin(site1_countries + site2_countries)
    | country.isna()
)

# Calculate fragment cardinalities
site1_count = int(site1_mask.sum())
site2_count = int(site2_mask.sum())
site3_count = int(site3_mask.sum())

total = len(booking)
allocated = site1_count + site2_count + site3_count

print("\nFRAGMENTATION STATISTICS:")

print(
    f"Site 1 (PRT): "
    f"{site1_count:,} records "
    f"({site1_count / total * 100:.2f}%)"
)

print(
    f"Site 2 (GBR, FRA, ESP, DEU): "
    f"{site2_count:,} records "
    f"({site2_count / total * 100:.2f}%)"
)

print(
    f"Site 3 (Others + NULL): "
    f"{site3_count:,} records "
    f"({site3_count / total * 100:.2f}%)"
)

print("\nSITE 2 COUNTRY DETAILS:")
print(country[site2_mask].value_counts().to_string())

print("\nALLOCATION CHECK:")
print(f"Original records: {total:,}")
print(f"Allocated records: {allocated:,}")
print(f"Difference: {total - allocated}")

print(
    f"NULL country records in Site 3: "
    f"{country[site3_mask].isna().sum()}"
)

# Check how many sites each row belongs to
membership_count = (
    site1_mask.astype(int)
    + site2_mask.astype(int)
    + site3_mask.astype(int)
)

print(f"Unallocated records: {(membership_count == 0).sum()}")
print(f"Overlapping records: {(membership_count > 1).sum()}")



# Validate primary keys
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


# Validate foreign keys
print("\n" + "=" * 60)
print("FOREIGN KEY VALIDATION")
print("=" * 60)

# FK 1: BOOKING.hotel_id -> HOTEL.hotel_id
invalid_hotel_fk = booking[
    ~booking["hotel_id"].isin(hotel["hotel_id"])
]

print("\nFK 1: BOOKING.hotel_id -> HOTEL.hotel_id")
print(f"Invalid foreign keys: {len(invalid_hotel_fk)}")
print(
    "Validation status:",
    "PASS" if invalid_hotel_fk.empty else "FAIL"
)

if not invalid_hotel_fk.empty:
    print(invalid_hotel_fk.head(10).to_string(index=False))


# FK 2: STAY_DETAILS.booking_id -> BOOKING.booking_id
invalid_booking_fk = stay_details[
    ~stay_details["booking_id"].isin(
        booking["booking_id"]
    )
]

print("\nFK 2: STAY_DETAILS.booking_id -> BOOKING.booking_id")
print(f"Invalid foreign keys: {len(invalid_booking_fk)}")
print(
    "Validation status:",
    "PASS" if invalid_booking_fk.empty else "FAIL"
)

if not invalid_booking_fk.empty:
    print(invalid_booking_fk.head(10).to_string(index=False))


# Validate one-to-one relationship
print("\n" + "=" * 60)
print("ONE-TO-ONE RELATIONSHIP VALIDATION")
print("=" * 60)

missing_stay_details = booking[
    ~booking["booking_id"].isin(
        stay_details["booking_id"]
    )
]

print(f"Total bookings: {len(booking):,}")
print(f"Total stay details: {len(stay_details):,}")

print(
    f"Bookings without stay details: "
    f"{len(missing_stay_details)}"
)

print(
    f"Stay details without bookings: "
    f"{len(invalid_booking_fk)}"
)

booking_unique = (
    booking["booking_id"].notna().all()
    and booking["booking_id"].is_unique
)

stay_unique = (
    stay_details["booking_id"].notna().all()
    and stay_details["booking_id"].is_unique
)

if (
    missing_stay_details.empty
    and invalid_booking_fk.empty
    and booking_unique
    and stay_unique
):
    print("One-to-one relationship: PASS")
else:
    print("One-to-one relationship: FAIL")
