
from analysis.data_loader import load_datasets


SITE_1_COUNTRIES = ["PRT"]

SITE_2_COUNTRIES = [
    "GBR", "FRA", "ESP", "DEU"
]


BOOKING_3A_COLUMNS = [
    "booking_id",
    "hotel_id",
    "arrival_year",
    "country",
    "customer_type"
]


BOOKING_3B_COLUMNS = [
    "booking_id",
    "market_segment",
    "lead_time",
    "adr",
    "is_canceled"
]


EXPECTED_ROW_COUNTS = {
    1: {
        "HOTEL": 2,
        "BOOKING_1": 48590,
        "STAY_DETAILS_1": 48590
    },
    2: {
        "HOTEL": 2,
        "BOOKING_2": 38399,
        "STAY_DETAILS_2": 38399
    },
    3: {
        "HOTEL": 2,
        "BOOKING_3A": 32401,
        "BOOKING_3B": 32401,
        "STAY_DETAILS_3": 32401
    }
}


def fragment_datasets(datasets):
    """Create physical data fragments for all sites."""

    hotel = datasets["HOTEL"]
    booking = datasets["BOOKING"]
    stay_details = datasets["STAY_DETAILS"]

    country = booking["country"]

    # Primary horizontal fragmentation
    site1_mask = country.isin(
        SITE_1_COUNTRIES
    )

    site2_mask = country.isin(
        SITE_2_COUNTRIES
    )

    site3_mask = (
        ~(site1_mask | site2_mask)
    )

    booking_1 = booking[site1_mask].copy()
    booking_2 = booking[site2_mask].copy()
    booking_3 = booking[site3_mask].copy()

    # Vertical fragmentation at Site 3
    booking_3a = booking_3[
        BOOKING_3A_COLUMNS
    ].copy()

    booking_3b = booking_3[
        BOOKING_3B_COLUMNS
    ].copy()

    # Derived horizontal fragmentation
    stay_details_1 = stay_details[
        stay_details["booking_id"].isin(
            booking_1["booking_id"]
        )
    ].copy()

    stay_details_2 = stay_details[
        stay_details["booking_id"].isin(
            booking_2["booking_id"]
        )
    ].copy()

    stay_details_3 = stay_details[
        stay_details["booking_id"].isin(
            booking_3["booking_id"]
        )
    ].copy()

    # Allocate physical fragments
    fragments = {
        1: {
            "HOTEL": hotel.copy(),
            "BOOKING_1": booking_1,
            "STAY_DETAILS_1": stay_details_1
        },
        2: {
            "HOTEL": hotel.copy(),
            "BOOKING_2": booking_2,
            "STAY_DETAILS_2": stay_details_2
        },
        3: {
            "HOTEL": hotel.copy(),
            "BOOKING_3A": booking_3a,
            "BOOKING_3B": booking_3b,
            "STAY_DETAILS_3": stay_details_3
        }
    }

    return fragments


def validate_fragment_counts(fragments):
    """Validate expected physical fragment row counts."""

    print("\n" + "=" * 60)
    print("FRAGMENTATION ROW COUNT VALIDATION")
    print("=" * 60)

    all_passed = True
    total_physical_rows = 0

    for site_id, tables in fragments.items():

        print(f"\nSITE {site_id}")
        print("-" * 60)

        site_total = 0

        for table_name, dataframe in tables.items():

            actual = len(dataframe)

            expected = EXPECTED_ROW_COUNTS[
                site_id
            ][table_name]

            passed = actual == expected

            status = "PASS" if passed else "FAIL"

            print(
                f"{table_name:<20} "
                f"Actual: {actual:>7,} | "
                f"Expected: {expected:>7,} | "
                f"{status}"
            )

            site_total += actual

            if not passed:
                all_passed = False

        total_physical_rows += site_total

        print(f"Total site rows: {site_total:,}")

    print("\n" + "=" * 60)

    print(
        f"Total physical rows: "
        f"{total_physical_rows:,}"
    )

    print(
        "OVERALL FRAGMENTATION ROW COUNT:",
        "PASS" if all_passed else "FAIL"
    )

    print("=" * 60)

    return all_passed


if __name__ == "__main__":

    datasets = load_datasets()

    fragments = fragment_datasets(
        datasets
    )

    if not validate_fragment_counts(fragments):
        raise SystemExit(1)
