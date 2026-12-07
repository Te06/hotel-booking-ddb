# Phân tích phạm vi giá trị số

import pandas as pd
from decimal import Decimal

from analysis.data_loader import DATA_DIR, load_datasets


def analyze_numeric(datasets):
    """Analyze numeric ranges and decimal precision."""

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

            print(
                f"Max decimal places: {max_decimal_places}"
            )

            if values.nunique() <= 20:
                print("Distinct values:")
                print(sorted(values.unique().tolist()))


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()
    analyze_numeric(datasets)
