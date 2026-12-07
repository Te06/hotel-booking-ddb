
"""Run demonstration scenarios for distributed query planning."""

import argparse
from pathlib import Path

import sqlglot
from sqlglot import exp

from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from src.query_engine import plan_query


ROOT = Path(__file__).resolve().parents[1]
DEMO_FILE = ROOT / "docs" / "demo_queries.sql"

console = Console()

SCENARIOS = [
    "Full Replication",
    "Global Reconstruction",
    "Local Fragment Access",
    "Remote Fragment Access",
    "Mixed Fragmentation",
    "Vertical Reduction A",
    "Vertical Reduction B",
    "Multiple Fragments",
    "Boolean Negation",
    "Contradictory Predicate",
    "Distributed JOIN",
    "Complex Distributed Query",
]


def load_queries():
    """Load SELECT queries from the demonstration SQL file."""

    if not DEMO_FILE.is_file():
        raise FileNotFoundError(
            f"Demo SQL file not found: {DEMO_FILE}"
        )

    content = DEMO_FILE.read_text(
        encoding="utf-8-sig"
    )

    statements = sqlglot.parse(
        content,
        read="oracle",
    )

    queries = [
        statement.sql(
            dialect="oracle",
            comments=False,
        )
        for statement in statements
        if isinstance(statement, exp.Select)
    ]

    return queries


def format_reduction(value):

    if value is None:
        return "N/A"

    return f"{value:.2f}%"


def run_demo(current_site, verified):

    queries = load_queries()

    if len(queries) != len(SCENARIOS):
        raise ValueError(
            f"Unexpected number of demo queries. "
            f"Expected {len(SCENARIOS)}, "
            f"found {len(queries)}. "
            f"Check file: {DEMO_FILE}"
        )

    console.print(
        Panel(
            f"Coordinator: Site {current_site}\n"
            f"Vertical verification flag: {verified}\n"
            "Mode: Query planning only",
            title="Distributed Query Engine Demo",
        )
    )

    passed = 0
    failed = 0

    for index, sql in enumerate(queries, start=1):

        scenario = SCENARIOS[index - 1]

        console.rule(
            f"D{index:02d} - {scenario}"
        )

        console.print(sql, markup=False)

        try:

            result = plan_query(
                sql,
                current_site,
                vertical_keys_verified=verified,
            )

            summary = result[
                "optimization_summary"
            ]

            baseline = summary["baseline"]
            optimized = summary["optimized"]
            reductions = summary["reductions"]

            table = Table(
                title="Execution Plan Comparison"
            )

            table.add_column("Metric")
            table.add_column("Baseline")
            table.add_column("Optimized")
            table.add_column("Reduction")

            metrics = [
                ("SQL Tasks", "total_tasks"),
                ("Local Tasks", "local_tasks"),
                ("Remote Tasks", "remote_tasks"),
                ("Sites", "total_involved_sites"),
                (
                    "Fragments",
                    "total_accessed_fragments",
                ),
            ]

            for label, key in metrics:

                table.add_row(
                    label,
                    str(baseline[key]),
                    str(optimized[key]),
                    format_reduction(
                        reductions[key][
                            "reduction_percentage"
                        ]
                    ),
                )

            console.print(table)

            console.print(
                "Baseline fragments: "
                + (
                    ", ".join(
                        baseline["accessed_fragments"]
                    )
                    or "None"
                ),
                markup=False,
            )

            console.print(
                "Optimized fragments: "
                + (
                    ", ".join(
                        optimized["accessed_fragments"]
                    )
                    or "None"
                ),
                markup=False,
            )

            console.print(
                "[green]Planning successful[/green]"
            )

            passed += 1

        except Exception as error:

            console.print(
                f"Planning failed: {error}",
                style="red",
                markup=False,
            )

            failed += 1

    console.print(
        Panel(
            f"Successful: {passed}/{len(queries)}\n"
            f"Failed: {failed}\n"
            "Oracle execution: Not performed\n"
            "Network traffic: Not measured",
            title="Demo Summary",
        )
    )

    return failed


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--site",
        type=int,
        choices=[1, 2, 3],
        default=1,
    )

    parser.add_argument(
        "--verified-vertical-keys",
        action="store_true",
        help="Simulate verified vertical reconstruction.",
    )

    args = parser.parse_args()

    failed = run_demo(
        args.site,
        args.verified_vertical_keys,
    )

    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
