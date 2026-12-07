
import json

import pytest

from src.query_engine import plan_query

from src.query_engine.engine import (
    calculate_reduction,
)

from src.query_engine.query_tree import validate_tree

from src.query_engine.execution_plan_validator import (
    validate_execution_plan,
)


def test_public_interface():

    result = plan_query(
        "SELECT booking_id FROM BOOKING",
        1,
    )

    assert set(result) == {
        "initial_tree",
        "optimized_general_tree",
        "localized_tree",
        "reduced_tree",
        "baseline_plan",
        "optimized_plan",
        "optimization_summary",
    }


def test_all_query_trees_valid():

    result = plan_query(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'GBR'",
        1,
    )

    keys = [
        "initial_tree",
        "optimized_general_tree",
        "localized_tree",
        "reduced_tree",
    ]

    for key in keys:
        assert validate_tree(result[key]) == []


def test_execution_plans_valid():

    result = plan_query(
        "SELECT country FROM BOOKING",
        1,
    )

    assert validate_execution_plan(
        result["baseline_plan"]
    ) == []

    assert validate_execution_plan(
        result["optimized_plan"]
    ) == []


@pytest.mark.parametrize(
    "country, expected_site",
    [
        ("PRT", 1),
        ("GBR", 2),
        ("USA", 3),
    ],
)
def test_horizontal_optimization(
    country,
    expected_site,
):

    result = plan_query(
        "SELECT booking_id FROM BOOKING "
        f"WHERE country = '{country}'",
        1,
    )

    tasks = result["optimized_plan"]["tasks"]

    assert len(tasks) == 1
    assert tasks[0]["site_id"] == expected_site


def test_verified_vertical_optimization():

    result = plan_query(
        "SELECT country FROM BOOKING "
        "WHERE country = 'USA'",
        1,
        vertical_keys_verified=True,
    )

    task = result["optimized_plan"]["tasks"][0]

    assert task["fragments"] == ["BOOKING_3A"]


def test_unverified_vertical_optimization():

    result = plan_query(
        "SELECT country FROM BOOKING "
        "WHERE country = 'USA'",
        1,
    )

    task = result["optimized_plan"]["tasks"][0]

    assert task["fragments"] == [
        "BOOKING_3A",
        "BOOKING_3B",
    ]


@pytest.mark.parametrize("site", [1, 2, 3])
def test_coordinator_selection(site):

    result = plan_query(
        "SELECT hotel_name FROM HOTEL",
        site,
    )

    for key in ("baseline_plan", "optimized_plan"):

        plan = result[key]

        assert plan["coordinator_site"] == site
        assert plan["tasks"][0]["site_id"] == site


def test_empty_result_plan():

    result = plan_query(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'PRT' "
        "AND country = 'USA'",
        1,
    )

    assert result["optimized_plan"]["tasks"] == []


def test_optimization_summary():

    result = plan_query(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'GBR'",
        1,
    )

    reductions = result[
        "optimization_summary"
    ]["reductions"]

    assert reductions["total_tasks"] == {
        "baseline": 3,
        "optimized": 1,
        "reduction_percentage": 66.67,
    }

    assert reductions["remote_tasks"] == {
        "baseline": 2,
        "optimized": 1,
        "reduction_percentage": 50.0,
    }

    assert reductions["total_accessed_fragments"] == {
        "baseline": 4,
        "optimized": 1,
        "reduction_percentage": 75.0,
    }


def test_zero_baseline_reduction():

    assert calculate_reduction(0, 0) is None


def test_no_reduction():

    assert calculate_reduction(3, 3) == 0.0


def test_negative_reduction():

    assert calculate_reduction(2, 3) == -50.0


@pytest.mark.parametrize(
    "site",
    [0, 4, True, 1.0, "1"],
)
def test_invalid_current_site(site):

    with pytest.raises(ValueError):

        plan_query(
            "SELECT * FROM BOOKING",
            site,
        )


def test_invalid_sql():

    with pytest.raises(ValueError):

        plan_query(
            "DELETE FROM BOOKING",
            1,
        )


def test_invalid_column():

    with pytest.raises(ValueError):

        plan_query(
            "SELECT salary FROM BOOKING",
            1,
        )


def test_distributed_join():

    result = plan_query(
        "SELECT b.country, s.adults "
        "FROM BOOKING b "
        "INNER JOIN STAY_DETAILS s "
        "ON b.booking_id = s.booking_id "
        "WHERE b.country = 'GBR'",
        1,
    )

    assert validate_execution_plan(
        result["optimized_plan"]
    ) == []


def test_json_serialization():

    result = plan_query(
        "SELECT country FROM BOOKING "
        "WHERE country = 'GBR'",
        1,
    )

    restored = json.loads(json.dumps(result))

    assert restored == result


def test_independent_query_planning():

    first = plan_query(
        "SELECT country FROM BOOKING",
        1,
    )

    first["baseline_plan"]["tasks"].clear()

    second = plan_query(
        "SELECT country FROM BOOKING",
        1,
    )

    assert len(
        second["baseline_plan"]["tasks"]
    ) == 3
