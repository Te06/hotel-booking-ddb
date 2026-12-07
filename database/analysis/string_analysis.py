# Phân tích độ dài chuỗi

from analysis.data_loader import load_datasets


def analyze_strings(datasets):
    """Analyze string lengths and distinct values."""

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


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()
    analyze_strings(datasets)
