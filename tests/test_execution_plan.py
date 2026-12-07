
import json

import pytest

from src.query_engine.execution_plan import (
    PlanType,
    ResultNodeType,
    create_execution_plan,
    create_sql_task,
    task_result_node,
    result_union_all_node,
    result_join_node,
    result_selection_node,
    result_projection_node,
    result_empty_node,
    build_execution_plan,
    get_task_by_id,
    get_tasks_by_site,
    get_involved_sites,
    get_local_tasks,
    get_remote_tasks,
    get_accessed_fragments,
    get_plan_summary,
)

from src.query_engine.execution_plan_validator import (
    validate_execution_plan,
)


# Shared test data

@pytest.fixture
def sample_tasks():
    return [
        create_sql_task(
            "T001",
            1,
            "SELECT booking_id FROM BOOKING_1",
            ["BOOKING_1"],
            ["booking_id"],
        ),
        create_sql_task(
            "T002",
            2,
            "SELECT booking_id FROM BOOKING_2",
            ["BOOKING_2"],
            ["booking_id"],
        ),
        create_sql_task(
            "T003",
            3,
            "SELECT a.booking_id FROM BOOKING_3A a "
            "INNER JOIN BOOKING_3B b "
            "ON a.booking_id = b.booking_id",
            ["BOOKING_3A", "BOOKING_3B"],
            ["booking_id"],
        ),
    ]


@pytest.fixture
def sample_plan(sample_tasks):
    tree = result_union_all_node([
        task_result_node("T001"),
        task_result_node("T002"),
        task_result_node("T003"),
    ])

    return build_execution_plan(
        PlanType.BASELINE,
        1,
        sample_tasks,
        tree,
    )


# 1. Execution plan structure tests

def test_supported_plan_types():
    assert {item.value for item in PlanType} == {
        "BASELINE",
        "OPTIMIZED",
    }


def test_create_execution_plan():
    plan = create_execution_plan("BASELINE", 1)

    assert plan == {
        "plan_type": "BASELINE",
        "coordinator_site": 1,
        "tasks": [],
        "result_tree": None,
    }


def test_invalid_plan_type():
    with pytest.raises(ValueError):
        create_execution_plan("INVALID", 1)


def test_invalid_coordinator():
    with pytest.raises(ValueError):
        create_execution_plan("BASELINE", 4)


# 2. SQL task tests

def test_create_sql_task():
    task = create_sql_task(
        "T001",
        2,
        "SELECT booking_id FROM BOOKING_2",
        ["booking_2"],
        ["booking_id"],
    )

    assert task["task_id"] == "T001"
    assert task["site_id"] == 2
    assert task["fragments"] == ["BOOKING_2"]
    assert task["output_columns"] == ["booking_id"]
    assert task["parameters"] == {}


def test_sql_task_bind_parameters():
    task = create_sql_task(
        "T001",
        2,
        "SELECT booking_id FROM BOOKING_2 "
        "WHERE country = :country",
        ["BOOKING_2"],
        ["booking_id"],
        {"country": "GBR"},
    )

    assert task["parameters"] == {"country": "GBR"}


def test_invalid_task_id():
    with pytest.raises(ValueError):
        create_sql_task(
            "",
            1,
            "SELECT booking_id FROM BOOKING_1",
            ["BOOKING_1"],
            ["booking_id"],
        )


def test_invalid_task_site():
    with pytest.raises(ValueError):
        create_sql_task(
            "T001",
            4,
            "SELECT booking_id FROM BOOKING_1",
            ["BOOKING_1"],
            ["booking_id"],
        )


def test_empty_sql_statement():
    with pytest.raises(ValueError):
        create_sql_task(
            "T001",
            1,
            "",
            ["BOOKING_1"],
            ["booking_id"],
        )


def test_empty_task_fragments():
    with pytest.raises(ValueError):
        create_sql_task(
            "T001",
            1,
            "SELECT booking_id FROM BOOKING_1",
            [],
            ["booking_id"],
        )


def test_empty_output_columns():
    with pytest.raises(ValueError):
        create_sql_task(
            "T001",
            1,
            "SELECT booking_id FROM BOOKING_1",
            ["BOOKING_1"],
            [],
        )


def test_invalid_bind_parameters():
    with pytest.raises(ValueError):
        create_sql_task(
            "T001",
            1,
            "SELECT booking_id FROM BOOKING_1",
            ["BOOKING_1"],
            ["booking_id"],
            ["INVALID"],
        )


# 3. Result assembly tree tests

def test_supported_result_node_types():
    assert {item.value for item in ResultNodeType} == {
        "TASK_RESULT",
        "UNION_ALL",
        "JOIN",
        "SELECTION",
        "PROJECTION",
        "EMPTY",
    }


def test_task_result_node():
    assert task_result_node("T001") == {
        "type": "TASK_RESULT",
        "task_id": "T001",
    }


def test_result_union_all_node():
    children = [
        task_result_node("T001"),
        task_result_node("T002"),
    ]

    tree = result_union_all_node(children)

    assert tree["type"] == "UNION_ALL"
    assert tree["children"] == children


def test_result_union_requires_multiple_children():
    with pytest.raises(ValueError):
        result_union_all_node([
            task_result_node("T001")
        ])


def test_result_join_node():
    tree = result_join_node(
        task_result_node("T001"),
        task_result_node("T002"),
        "b.booking_id = s.booking_id",
    )

    assert tree["type"] == "JOIN"
    assert tree["join_type"] == "INNER"
    assert len(tree["children"]) == 2


def test_result_selection_node():
    tree = result_selection_node(
        "adr > 100",
        task_result_node("T001"),
    )

    assert tree["type"] == "SELECTION"
    assert tree["condition"] == "adr > 100"


def test_result_projection_node():
    tree = result_projection_node(
        ["booking_id"],
        task_result_node("T001"),
    )

    assert tree["type"] == "PROJECTION"
    assert tree["attributes"] == ["booking_id"]


def test_result_empty_node():
    assert result_empty_node(["booking_id"]) == {
        "type": "EMPTY",
        "columns": ["booking_id"],
    }


# 4. Execution plan builder and accessor tests

def test_build_execution_plan(sample_plan):
    assert sample_plan["plan_type"] == "BASELINE"
    assert sample_plan["coordinator_site"] == 1
    assert len(sample_plan["tasks"]) == 3
    assert sample_plan["result_tree"]["type"] == "UNION_ALL"


def test_get_task_by_id(sample_plan):
    task = get_task_by_id(sample_plan, "T002")

    assert task["site_id"] == 2


def test_unknown_task_id(sample_plan):
    with pytest.raises(ValueError):
        get_task_by_id(sample_plan, "T999")


def test_get_tasks_by_site(sample_plan):
    tasks = get_tasks_by_site(sample_plan, 3)

    assert len(tasks) == 1
    assert tasks[0]["task_id"] == "T003"


def test_get_involved_sites(sample_plan):
    assert get_involved_sites(sample_plan) == [1, 2, 3]


def test_get_local_tasks(sample_plan):
    tasks = get_local_tasks(sample_plan)

    assert len(tasks) == 1
    assert tasks[0]["task_id"] == "T001"


def test_get_remote_tasks(sample_plan):
    tasks = get_remote_tasks(sample_plan)

    assert [task["task_id"] for task in tasks] == [
        "T002",
        "T003",
    ]


def test_get_accessed_fragments(sample_plan):
    assert get_accessed_fragments(sample_plan) == [
        "BOOKING_1",
        "BOOKING_2",
        "BOOKING_3A",
        "BOOKING_3B",
    ]


def test_get_plan_summary(sample_plan):
    summary = get_plan_summary(sample_plan)

    assert summary["total_tasks"] == 3
    assert summary["local_tasks"] == 1
    assert summary["remote_tasks"] == 2
    assert summary["total_involved_sites"] == 3
    assert summary["total_accessed_fragments"] == 4


def test_task_accessor_independence(sample_plan):
    task = get_task_by_id(sample_plan, "T001")
    task["fragments"].clear()

    original = get_task_by_id(sample_plan, "T001")

    assert original["fragments"] == ["BOOKING_1"]


def test_plan_builder_independence(sample_tasks):
    tree = result_union_all_node([
        task_result_node("T001"),
        task_result_node("T002"),
        task_result_node("T003"),
    ])

    plan = build_execution_plan(
        "BASELINE",
        1,
        sample_tasks,
        tree,
    )

    sample_tasks[0]["fragments"].clear()
    tree["children"].clear()

    assert plan["tasks"][0]["fragments"] == ["BOOKING_1"]
    assert len(plan["result_tree"]["children"]) == 3


# 5. Execution plan validation tests

def test_valid_execution_plan(sample_plan):
    assert validate_execution_plan(sample_plan) == []


def test_duplicate_task_id(sample_plan):
    sample_plan["tasks"].append(
        sample_plan["tasks"][0].copy()
    )

    errors = validate_execution_plan(sample_plan)

    assert any(
        "Duplicate task ID: T001" in error
        for error in errors
    )


def test_fragment_allocation_mismatch(sample_plan):
    sample_plan["tasks"][0]["site_id"] = 2

    errors = validate_execution_plan(sample_plan)

    assert (
        "tasks[0]: Fragment BOOKING_1 "
        "is not available at site 2."
    ) in errors


def test_unknown_physical_fragment(sample_plan):
    sample_plan["tasks"][0]["fragments"] = [
        "UNKNOWN_FRAGMENT"
    ]

    errors = validate_execution_plan(sample_plan)

    assert (
        "tasks[0]: Unknown physical fragment: "
        "UNKNOWN_FRAGMENT."
    ) in errors


def test_virtual_fragment_rejected(sample_plan):
    sample_plan["tasks"][2]["fragments"] = [
        "BOOKING_3"
    ]

    errors = validate_execution_plan(sample_plan)

    assert (
        "tasks[2]: Unknown physical fragment: BOOKING_3."
        in errors
    )


def test_unknown_task_reference(sample_plan):
    sample_plan["result_tree"]["children"][0] = (
        task_result_node("T999")
    )

    errors = validate_execution_plan(sample_plan)

    assert any(
        "Unknown task reference: T999" in error
        for error in errors
    )


def test_unused_sql_task(sample_plan):
    sample_plan["result_tree"]["children"].pop()

    errors = validate_execution_plan(sample_plan)

    assert "Unused SQL task: T003." in errors


def test_invalid_result_tree(sample_plan):
    sample_plan["result_tree"] = {
        "type": "INVALID",
    }

    errors = validate_execution_plan(sample_plan)

    assert (
        "result_tree: Invalid result node type."
        in errors
    )


def test_valid_empty_execution_plan():
    plan = build_execution_plan(
        "OPTIMIZED",
        1,
        [],
        result_empty_node(["booking_id"]),
    )

    assert validate_execution_plan(plan) == []
    assert get_involved_sites(plan) == []
    assert get_remote_tasks(plan) == []


# 6. Integration and serialization tests

def test_execution_plan_json_serialization(sample_plan):
    restored = json.loads(json.dumps(sample_plan))

    assert restored == sample_plan
    assert validate_execution_plan(restored) == []


def test_multi_fragment_local_join(sample_plan):
    task = get_task_by_id(sample_plan, "T003")

    assert task["site_id"] == 3
    assert task["fragments"] == [
        "BOOKING_3A",
        "BOOKING_3B",
    ]

    assert validate_execution_plan(sample_plan) == []


def test_coordinator_independence(sample_plan):
    sample_plan["coordinator_site"] = 3

    local = get_local_tasks(sample_plan)
    remote = get_remote_tasks(sample_plan)

    assert [task["task_id"] for task in local] == ["T003"]

    assert [task["task_id"] for task in remote] == [
        "T001",
        "T002",
    ]

    assert validate_execution_plan(sample_plan) == []
