
from analysis.data_loader import load_datasets
from analysis.schema_analysis import analyze_schema
from analysis.missing_values import analyze_missing_values
from analysis.string_analysis import analyze_strings
from analysis.numeric_analysis import analyze_numeric
from analysis.country_distribution import analyze_country_distribution
from analysis.primary_key_validation import validate_primary_keys
from analysis.foreign_key_validation import validate_foreign_keys
from analysis.csv_validation import validate_csv_format


def main():
    """Run all dataset analysis and validation modules."""

    # CSV format validation
    if not validate_csv_format():
        raise SystemExit(1)

    # Load datasets
    datasets = load_datasets()

    # Dataset analysis
    analyze_schema(datasets)
    analyze_missing_values(datasets)
    analyze_strings(datasets)
    analyze_numeric(datasets)
    analyze_country_distribution(datasets)

    # Data integrity validation
    validate_primary_keys(datasets)
    validate_foreign_keys(datasets)


if __name__ == "__main__":
    main()
