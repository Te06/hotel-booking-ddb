# 	Đọc dataset dùng chung


import pandas as pd
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Dataset directory
DATA_DIR = BASE_DIR / "data"


def load_datasets():
    """Load and return the three original datasets."""

    datasets = {
        "HOTEL": pd.read_csv(DATA_DIR / "HOTEL.csv"),
        "BOOKING": pd.read_csv(DATA_DIR / "BOOKING.csv"),
        "STAY_DETAILS": pd.read_csv(
            DATA_DIR / "STAY_DETAILS.csv"
        )
    }

    return datasets


# Standalone module testing
if __name__ == "__main__":
    datasets = load_datasets()

    print("DATA LOADER TEST")
    print("=" * 60)
    print(f"Data directory: {DATA_DIR}")

    for name, df in datasets.items():
        print(
            f"{name}: "
            f"{len(df):,} rows, "
            f"{len(df.columns)} columns"
        )

    print("\nData loading completed successfully.")
