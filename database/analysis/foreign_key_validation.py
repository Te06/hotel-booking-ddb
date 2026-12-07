# 	Kiểm tra FK và quan hệ 1-1


from analysis.data_loader import load_datasets


def validate_foreign_keys(datasets):
    """Validate foreign keys and one-to-one relationship."""

    hotel = datasets["HOTEL"]
    booking = datasets["BOOKING"]
    stay_details = datasets["STAY_DETAILS"]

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
        print(
            invalid_hotel_fk.head(10).to_string(index=False)
        )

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
        print(
            invalid_booking_fk.head(10).to_string(index=False)
        )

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


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()
    validate_foreign_keys(datasets)
