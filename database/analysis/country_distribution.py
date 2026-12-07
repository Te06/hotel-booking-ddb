# Thống kê phân mảnh ngang

from analysis.data_loader import load_datasets


def analyze_country_distribution(datasets):
    """Analyze country distribution and fragmentation."""

    print("\n" + "=" * 60)
    print("COUNTRY DISTRIBUTION ANALYSIS")
    print("=" * 60)

    booking = datasets["BOOKING"]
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

    # Check fragmentation membership
    membership_count = (
        site1_mask.astype(int)
        + site2_mask.astype(int)
        + site3_mask.astype(int)
    )

    print(
        f"Unallocated records: "
        f"{(membership_count == 0).sum()}"
    )

    print(
        f"Overlapping records: "
        f"{(membership_count > 1).sum()}"
    )


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()
    analyze_country_distribution(datasets)
