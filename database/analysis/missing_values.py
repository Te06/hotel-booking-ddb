# Kiểm tra NULL

import pandas as pd

from analysis.data_loader import DATA_DIR, load_datasets


def analyze_missing_values(datasets):
    """Analyze missing values and blank strings."""

    print("\n" + "=" * 60)
    print("MISSING VALUE ANALYSIS")
    print("=" * 60)

    for name, df in datasets.items():
        print(f"\nTABLE: {name}")

        # Count missing values
        print("\nNULL VALUES:")
        print(df.isna().sum())

        # Read original CSV without automatic NA conversion
        raw_df = pd.read_csv(
            DATA_DIR / f"{name}.csv",
            dtype=str,
            keep_default_na=False
        )

        print("\nEMPTY STRINGS:")
        print(raw_df.eq("").sum())

        print("\nWHITESPACE-ONLY STRINGS:")
        whitespace = raw_df.apply(
            lambda col: col.str.fullmatch(
                r"\s+", na=False
            )
        )
        print(whitespace.sum())

        print("\nRECORDS WITH MISSING VALUES:")
        missing_rows = df[df.isna().any(axis=1)]

        print(f"Total: {len(missing_rows)}")
        print(
            missing_rows.head(10).to_string(index=False)
        )


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()
    analyze_missing_values(datasets)
