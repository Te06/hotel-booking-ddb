# Kiểm tra encoding và định dạng CSV


import csv
import io
from analysis.data_loader import DATA_DIR


# Expected CSV structure
EXPECTED_SCHEMAS = {
    "HOTEL": [
        "hotel_id",
        "hotel_name"
    ],
    "BOOKING": [
        "booking_id",
        "hotel_id",
        "arrival_year",
        "country",
        "customer_type",
        "market_segment",
        "lead_time",
        "adr",
        "is_canceled"
    ],
    "STAY_DETAILS": [
        "booking_id",
        "arrival_month",
        "arrival_day",
        "adults",
        "children",
        "babies",
        "weekend_nights",
        "week_nights",
        "reserved_room_type",
        "meal"
    ]
}


EXPECTED_RECORDS = {
    "HOTEL": 2,
    "BOOKING": 119390,
    "STAY_DETAILS": 119390
}


def validate_csv_format():
    """Validate the physical format of original CSV files."""

    print("\n" + "=" * 60)
    print("CSV FORMAT VALIDATION")
    print("=" * 60)

    all_passed = True

    for name, expected_header in EXPECTED_SCHEMAS.items():

        file_path = DATA_DIR / f"{name}.csv"

        print(f"\nFILE: {name}.csv")

        # Read original bytes
        raw_data = file_path.read_bytes()

        # Detect UTF-8 BOM
        has_bom = raw_data.startswith(b"\xef\xbb\xbf")

        # Validate UTF-8 encoding
        try:
            content = raw_data.decode("utf-8-sig")
            encoding = "UTF-8"
        except UnicodeDecodeError:
            print("Encoding: INVALID UTF-8")
            print("Validation status: FAIL")
            all_passed = False
            continue

        # Detect line endings
        crlf_count = raw_data.count(b"\r\n")
        lf_count = raw_data.count(b"\n") - crlf_count
        cr_count = raw_data.count(b"\r") - crlf_count

        print(f"File size: {len(raw_data):,} bytes")
        print(f"Encoding: {encoding}")
        print(f"UTF-8 BOM: {'YES' if has_bom else 'NO'}")
        print(f"CRLF line endings: {crlf_count:,}")
        print(f"LF line endings: {lf_count:,}")
        print(f"CR line endings: {cr_count:,}")

        # Validate comma-separated CSV structure
        reader = csv.reader(
            io.StringIO(content, newline=""),
            delimiter=",",
            strict=True
        )

        expected_columns = len(expected_header)
        invalid_rows = 0
        record_count = 0

        try:
            header = next(reader, [])
            header_valid = header == expected_header

            for row in reader:
                record_count += 1

                if len(row) != expected_columns:
                    invalid_rows += 1

        except csv.Error as error:
            print(f"CSV parsing error: {error}")
            print("Validation status: FAIL")
            all_passed = False
            continue

        count_valid = (
            record_count == EXPECTED_RECORDS[name]
        )

        print("Expected delimiter: ',' (Comma)")
        print(f"Expected columns: {expected_columns}")
        print(f"Actual header columns: {len(header)}")

        print(
            "Header validation:",
            "PASS" if header_valid else "FAIL"
        )

        print(
            f"Expected records: "
            f"{EXPECTED_RECORDS[name]:,}"
        )

        print(f"Actual records: {record_count:,}")
        print(f"Invalid column count rows: {invalid_rows}")

        passed = (
            header_valid
            and count_valid
            and invalid_rows == 0
        )

        print(
            "Validation status:",
            "PASS" if passed else "FAIL"
        )

        if not passed:
            all_passed = False

    print("\n" + "=" * 60)

    print(
        "OVERALL CSV VALIDATION:",
        "PASS" if all_passed else "FAIL"
    )

    print("=" * 60)

    return all_passed


# Standalone module testing
if __name__ == "__main__":
    validate_csv_format()
