
import pandas as pd

from analysis.data_loader import load_datasets
from importer.fragmentation import fragment_datasets


def same_relation(left, right, primary_key):
    """Compare all values of two relations."""

    if set(left.columns) != set(right.columns):
        return False

    if len(left) != len(right):
        return False

    if left[primary_key].isna().any():
        return False

    if right[primary_key].isna().any():
        return False

    if not left[primary_key].is_unique:
        return False

    if not right[primary_key].is_unique:
        return False

    columns = list(right.columns)

    left = (
        left[columns]
        .sort_values(primary_key)
        .reset_index(drop=True)
    )

    right = (
        right[columns]
        .sort_values(primary_key)
        .reset_index(drop=True)
    )

    try:
        pd.testing.assert_frame_equal(
            left,
            right,
            check_dtype=False,
            check_exact=True
        )

        return True

    except AssertionError:
        return False


def get_booking_ids(fragments):

    return {
        1: set(
            fragments[1]["BOOKING_1"]["booking_id"]
        ),
        2: set(
            fragments[2]["BOOKING_2"]["booking_id"]
        ),
        3: set(
            fragments[3]["BOOKING_3A"]["booking_id"]
        )
    }


def validate_completeness(datasets, fragments):

    original_ids = set(
        datasets["BOOKING"]["booking_id"]
    )

    ids = get_booking_ids(fragments)

    distributed_ids = (
        ids[1] | ids[2] | ids[3]
    )

    missing = original_ids - distributed_ids
    unexpected = distributed_ids - original_ids

    return [
        (
            "Missing BOOKING records",
            0,
            len(missing)
        ),
        (
            "Unexpected BOOKING records",
            0,
            len(unexpected)
        ),
        (
            "Distributed unique BOOKING IDs",
            len(original_ids),
            len(distributed_ids)
        )
    ]


def validate_disjointness(fragments):

    ids = get_booking_ids(fragments)

    return [
        (
            "Site 1 intersection Site 2",
            0,
            len(ids[1] & ids[2])
        ),
        (
            "Site 1 intersection Site 3",
            0,
            len(ids[1] & ids[3])
        ),
        (
            "Site 2 intersection Site 3",
            0,
            len(ids[2] & ids[3])
        )
    ]


def validate_predicates(fragments):

    b1 = fragments[1]["BOOKING_1"]
    b2 = fragments[2]["BOOKING_2"]
    b3 = fragments[3]["BOOKING_3A"]

    invalid_1 = (
        ~b1["country"].isin(["PRT"])
    ).sum()

    invalid_2 = (
        ~b2["country"].isin(
            ["GBR", "FRA", "ESP", "DEU"]
        )
    ).sum()

    invalid_3 = b3["country"].isin(
        ["PRT", "GBR", "FRA", "ESP", "DEU"]
    ).sum()

    return [
        ("Site 1 invalid predicate", 0, int(invalid_1)),
        ("Site 2 invalid predicate", 0, int(invalid_2)),
        ("Site 3 invalid predicate", 0, int(invalid_3))
    ]


def validate_reconstruction(datasets, fragments):

    booking = datasets["BOOKING"]

    b1 = fragments[1]["BOOKING_1"]
    b2 = fragments[2]["BOOKING_2"]
    b3a = fragments[3]["BOOKING_3A"]
    b3b = fragments[3]["BOOKING_3B"]

    ids_3a = set(b3a["booking_id"])
    ids_3b = set(b3b["booking_id"])

    # Reconstruct vertical fragments
    booking_3 = b3a.merge(
        b3b,
        on="booking_id",
        how="inner",
        validate="one_to_one"
    )

    # Reconstruct horizontal fragments
    reconstructed = pd.concat(
        [b1, b2, booking_3],
        ignore_index=True
    )

    original_3 = booking[
        ~booking["country"].isin(
            ["PRT", "GBR", "FRA", "ESP", "DEU"]
        )
    ]

    return [
        (
            "BOOKING_3A missing from 3B",
            0,
            len(ids_3a - ids_3b)
        ),
        (
            "BOOKING_3B missing from 3A",
            0,
            len(ids_3b - ids_3a)
        ),
        (
            "Shared vertical attributes",
            ["booking_id"],
            sorted(
                set(b3a.columns) & set(b3b.columns)
            )
        ),
        (
            "Vertical reconstruction rows",
            len(original_3),
            len(booking_3)
        ),
        (
            "Vertical reconstruction values",
            True,
            same_relation(
                booking_3,
                original_3,
                "booking_id"
            )
        ),
        (
            "Global BOOKING reconstruction rows",
            len(booking),
            len(reconstructed)
        ),
        (
            "Global BOOKING reconstruction values",
            True,
            same_relation(
                reconstructed,
                booking,
                "booking_id"
            )
        )
    ]


def validate_derived_fragmentation(
    datasets,
    fragments
):

    results = []

    booking_ids = get_booking_ids(fragments)

    stay_fragments = []

    for site_id in (1, 2, 3):

        stay = fragments[site_id][
            f"STAY_DETAILS_{site_id}"
        ]

        stay_ids = set(stay["booking_id"])

        stay_fragments.append(stay)

        results.extend([
            (
                f"Site {site_id} orphan stay records",
                0,
                len(
                    stay_ids - booking_ids[site_id]
                )
            ),
            (
                f"Site {site_id} missing stay records",
                0,
                len(
                    booking_ids[site_id] - stay_ids
                )
            )
        ])

    reconstructed = pd.concat(
        stay_fragments,
        ignore_index=True
    )

    original = datasets["STAY_DETAILS"]

    results.extend([
        (
            "Global STAY_DETAILS rows",
            len(original),
            len(reconstructed)
        ),
        (
            "Global STAY_DETAILS values",
            True,
            same_relation(
                reconstructed,
                original,
                "booking_id"
            )
        )
    ])

    return results


def validate_replication(datasets, fragments):

    original = datasets["HOTEL"]

    results = []

    for site_id in (1, 2, 3):

        replica = fragments[site_id]["HOTEL"]

        results.append(
            (
                f"Site {site_id} HOTEL replica",
                True,
                same_relation(
                    replica,
                    original,
                    "hotel_id"
                )
            )
        )

    return results


def validate_null_preservation(datasets, fragments):

    booking = datasets["BOOKING"]
    stay = datasets["STAY_DETAILS"]

    ids = get_booking_ids(fragments)

    results = []

    booking_tables = {
        1: "BOOKING_1",
        2: "BOOKING_2",
        3: "BOOKING_3A"
    }

    for site_id in (1, 2, 3):

        original_booking = booking[
            booking["booking_id"].isin(ids[site_id])
        ]

        original_stay = stay[
            stay["booking_id"].isin(ids[site_id])
        ]

        actual_booking = fragments[site_id][
            booking_tables[site_id]
        ]

        actual_stay = fragments[site_id][
            f"STAY_DETAILS_{site_id}"
        ]

        results.extend([
            (
                f"Site {site_id} NULL country",
                int(
                    original_booking["country"]
                    .isna().sum()
                ),
                int(
                    actual_booking["country"]
                    .isna().sum()
                )
            ),
            (
                f"Site {site_id} NULL children",
                int(
                    original_stay["children"]
                    .isna().sum()
                ),
                int(
                    actual_stay["children"]
                    .isna().sum()
                )
            )
        ])

    return results


def display_results(results):

    print("\n" + "=" * 100)
    print("FRAGMENTATION CORRECTNESS VALIDATION")
    print("=" * 100)

    print(
        f"{'TEST NAME':<48}"
        f"{'EXPECTED':>20}"
        f"{'ACTUAL':>20}"
        f"{'STATUS':>10}"
    )

    print("-" * 100)

    passed_count = 0

    for name, expected, actual in results:

        passed = expected == actual

        if passed:
            passed_count += 1

        status = "PASS" if passed else "FAIL"

        print(
            f"{name:<48}"
            f"{str(expected):>20}"
            f"{str(actual):>20}"
            f"{status:>10}"
        )

    failed_count = len(results) - passed_count

    print("=" * 100)
    print(f"Total tests: {len(results)}")
    print(f"Passed: {passed_count}")
    print(f"Failed: {failed_count}")

    print(
        "OVERALL CORRECTNESS:",
        "PASS" if failed_count == 0 else "FAIL"
    )

    print("=" * 100)

    return failed_count == 0


def main():

    datasets = load_datasets()

    fragments = fragment_datasets(datasets)

    results = []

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
        validate_reconstruction(datasets, fragments)
    )

    results.extend(
        validate_derived_fragmentation(
            datasets,
            fragments
        )
    )

    results.extend(
        validate_replication(datasets, fragments)
    )

    results.extend(
        validate_null_preservation(
            datasets,
            fragments
        )
    )

    if not display_results(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
