
import json

import pytest

from src.query_engine.query_decomposer import (
    decompose_query,
)

from src.query_engine.general_optimizer import (
    optimize_general_tree,
)

from src.query_engine.data_localizer import (
    localize_query_tree,
)

from src.query_engine.horizontal_reducer import (
    reduce_horizontal_fragments,
)

from src.query_engine.vertical_reducer import (
    reduce_vertical_fragments,
)

from src.query_engine.plan_generator import (
    generate_execution_plan,
)

from src.query_engine.execution_plan import (
    get_plan_summary,
)

from src.query_engine.execution_plan_validator import (
    validate_execution_plan,
)


def create_plans(sql, site=1, verified=False):

    initial = decompose_query(sql)

    baseline_tree = localize_query_tree(
        initial, site
    )

    optimized = optimize_general_tree(initial)

    localized = localize_query_tree(
        optimized, site
    )

    reduced = reduce_horizontal_fragments(
        localized
    )

    reduced = reduce_vertical_fragments(
        reduced,
        vertical_keys_verified=verified,
    )

    baseline = generate_execution_plan(
        baseline_tree, site, "BASELINE"
    )

    optimized_plan = generate_execution_plan(
        reduced, site, "OPTIMIZED"
    )

    return baseline, optimized_plan


def test_baseline_accesses_all_booking_fragments():

    baseline, _ = create_plans(
        "SELECT booking_id FROM BOOKING"
    )

    summary = get_plan_summary(baseline)

    assert summary["total_tasks"] == 3

    assert summary["total_accessed_fragments"] == 4

    assert summary["involved_sites"] == [1, 2, 3]


@pytest.mark.parametrize(
    "country, expected_site",
    [
        ("PRT", 1),
        ("GBR", 2),
        ("USA", 3),
    ],
)
def test_country_fragment_pruning(
    country,
    expected_site,
):

    _, optimized = create_plans(
        "SELECT booking_id FROM BOOKING "
        f"WHERE country = '{country}'"
    )

    assert len(optimized["tasks"]) == 1

    assert (
        optimized["tasks"][0]["site_id"]
        == expected_site
    )


def test_vertical_fragment_pruning():

    _, optimized = create_plans(
        "SELECT booking_id, country "
        "FROM BOOKING WHERE country = 'USA'",
        verified=True,
    )

    assert optimized["tasks"][0]["fragments"] == [
        "BOOKING_3A"
    ]


def test_vertical_join_retained_when_unverified():

    _, optimized = create_plans(
        "SELECT country FROM BOOKING "
        "WHERE country = 'USA'"
    )

    assert optimized["tasks"][0]["fragments"] == [
        "BOOKING_3A",
        "BOOKING_3B",
    ]

    assert "INNER JOIN" in optimized["tasks"][0]["sql"]


def test_bind_variable_generation():

    _, optimized = create_plans(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'GBR'"
    )

    task = optimized["tasks"][0]

    assert "GBR" not in task["sql"]
    assert ":p1" in task["sql"]

    assert task["parameters"] == {
        "p1": "GBR"
    }


def test_local_projection():

    _, optimized = create_plans(
        "SELECT booking_id, adr FROM BOOKING "
        "WHERE country = 'GBR'"
    )

    assert optimized["tasks"][0]["output_columns"] == [
        "booking.booking_id",
        "booking.adr",
    ]


def test_empty_plan():

    _, optimized = create_plans(
        "SELECT booking_id FROM BOOKING "
        "WHERE country = 'PRT' "
        "AND country = 'USA'"
    )

    assert optimized["tasks"] == []

    assert validate_execution_plan(optimized) == []


def test_hotel_uses_local_replica():

    baseline, optimized = create_plans(
        "SELECT hotel_name FROM HOTEL",
        site=3,
    )

    for plan in (baseline, optimized):

        assert len(plan["tasks"]) == 1

        assert plan["tasks"][0]["site_id"] == 3

        assert plan["tasks"][0]["fragments"] == [
            "HOTEL"
        ]


def test_distributed_join():

    baseline, optimized = create_plans(
        "SELECT b.country, s.adults "
        "FROM BOOKING b "
        "INNER JOIN STAY_DETAILS s "
        "ON b.booking_id = s.booking_id "
        "WHERE b.country = 'GBR'"
    )

    assert validate_execution_plan(baseline) == []

    assert validate_execution_plan(optimized) == []


def test_vertical_b_only_across_union():

    _, optimized = create_plans(
        "SELECT booking_id, adr FROM BOOKING",
        verified=True,
    )

    summary = get_plan_summary(optimized)

    assert "BOOKING_3B" in summary["accessed_fragments"]

    assert "BOOKING_3A" not in summary["accessed_fragments"]


def test_duplicate_final_projection():

    _, optimized = create_plans(
        "SELECT country, country FROM BOOKING"
    )

    assert optimized["result_tree"]["attributes"] == [
        "booking.country",
        "booking.country",
    ]


def test_serialization():

    baseline, optimized = create_plans(
        "SELECT country FROM BOOKING "
        "WHERE country = 'GBR'"
    )

    for plan in (baseline, optimized):

        restored = json.loads(json.dumps(plan))

        assert restored == plan

        assert validate_execution_plan(restored) == []


def test_unlocalized_tree_rejected():

    tree = decompose_query(
        "SELECT booking_id FROM BOOKING"
    )

    with pytest.raises(ValueError):

        generate_execution_plan(
            tree,
            1,
            "OPTIMIZED",
        )
