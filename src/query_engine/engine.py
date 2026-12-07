
"""Public interface for distributed query planning."""

from copy import deepcopy

from .metadata_validator import validate_metadata
from .query_decomposer import decompose_query
from .general_optimizer import optimize_general_tree
from .data_localizer import localize_query_tree
from .horizontal_reducer import reduce_horizontal_fragments
from .vertical_reducer import reduce_vertical_fragments
from .plan_generator import generate_execution_plan
from .execution_plan import get_plan_summary
from .query_tree import validate_tree


def calculate_reduction(
    baseline: int,
    optimized: int,
) -> float | None:
    """Calculate structural reduction percentage."""

    if baseline == 0:
        return None

    return round(
        (baseline - optimized) / baseline * 100,
        2,
    )


def compare_execution_plans(
    baseline_plan: dict,
    optimized_plan: dict,
) -> dict:
    """Compare structural metrics of two execution plans."""

    baseline = get_plan_summary(baseline_plan)
    optimized = get_plan_summary(optimized_plan)

    metrics = [
        "total_tasks",
        "local_tasks",
        "remote_tasks",
        "total_involved_sites",
        "total_accessed_fragments",
    ]

    reductions = {}

    for metric in metrics:

        reductions[metric] = {
            "baseline": baseline[metric],
            "optimized": optimized[metric],
            "reduction_percentage": calculate_reduction(
                baseline[metric],
                optimized[metric],
            ),
        }

    return {
        "baseline": baseline,
        "optimized": optimized,
        "reductions": reductions,
    }


def plan_query(
    sql: str,
    current_site: int,
    vertical_keys_verified: bool = False,
) -> dict:
    """Generate baseline and optimized distributed query plans."""

    if (
        type(current_site) is not int
        or current_site not in (1, 2, 3)
    ):
        raise ValueError(
            f"Invalid current site: {current_site}"
        )

    if type(vertical_keys_verified) is not bool:
        raise ValueError(
            "vertical_keys_verified must be a boolean."
        )

    # 1. Validate metadata
    metadata_errors = validate_metadata()

    if metadata_errors:
        raise ValueError(
            "Invalid database metadata: "
            + "; ".join(metadata_errors)
        )

    # 2. SQL decomposition
    initial_tree = decompose_query(sql)

    # 3. Baseline localization
    baseline_tree = localize_query_tree(
        initial_tree,
        current_site,
    )

    # 4. General query optimization
    optimized_general_tree = optimize_general_tree(
        initial_tree
    )

    # 5. Data localization
    localized_tree = localize_query_tree(
        optimized_general_tree,
        current_site,
    )

    # 6. Horizontal fragmentation reduction
    horizontal_tree = reduce_horizontal_fragments(
        localized_tree
    )

    # 7. Vertical fragmentation reduction
    reduced_tree = reduce_vertical_fragments(
        horizontal_tree,
        vertical_keys_verified=vertical_keys_verified,
    )

    # 8. Validate reduced query tree
    errors = validate_tree(reduced_tree)

    if errors:
        raise ValueError(
            "Invalid reduced query tree: "
            + "; ".join(errors)
        )

    # 9. Generate baseline plan
    baseline_plan = generate_execution_plan(
        baseline_tree,
        current_site,
        "BASELINE",
    )

    # 10. Generate optimized plan
    optimized_plan = generate_execution_plan(
        reduced_tree,
        current_site,
        "OPTIMIZED",
    )

    # 11. Compare structural optimization metrics
    optimization_summary = compare_execution_plans(
        baseline_plan,
        optimized_plan,
    )

    return {
        "initial_tree": deepcopy(initial_tree),
        "optimized_general_tree": deepcopy(
            optimized_general_tree
        ),
        "localized_tree": deepcopy(localized_tree),
        "reduced_tree": deepcopy(reduced_tree),
        "baseline_plan": baseline_plan,
        "optimized_plan": optimized_plan,
        "optimization_summary": optimization_summary,
    }
