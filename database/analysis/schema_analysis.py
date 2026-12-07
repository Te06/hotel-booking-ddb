# 	Phân tích cấu trúc bảng

from analysis.data_loader import load_datasets


def analyze_schema(datasets):
    """Analyze the structure of each dataset."""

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


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()
    analyze_schema(datasets)
