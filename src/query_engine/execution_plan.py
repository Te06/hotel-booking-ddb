
"""Common distributed execution plan types and structures."""

from enum import Enum


class PlanType(str, Enum):
    """Supported execution plan types."""

    BASELINE = "BASELINE"
    OPTIMIZED = "OPTIMIZED"


def create_execution_plan(
    plan_type: PlanType | str,
    coordinator_site: int,
    tasks: list[dict] | None = None,
    result_tree: dict | None = None,
) -> dict:
    """Create a distributed execution plan."""

    plan_type = PlanType(plan_type)

    if (
        type(coordinator_site) is not int
        or coordinator_site not in (1, 2, 3)
    ):
        raise ValueError(
            f"Invalid coordinator site: {coordinator_site}"
        )

    return {
        "plan_type": plan_type.value,
        "coordinator_site": coordinator_site,
        "tasks": tasks.copy() if tasks is not None else [],
        "result_tree": result_tree,
    }



def create_sql_task(
    task_id: str,
    site_id: int,
    sql: str,
    fragments: list[str],
    output_columns: list[str],
    parameters: dict | None = None,
) -> dict:
    """Create a SQL execution task for a specific site."""

    if not isinstance(task_id, str) or not task_id.strip():
        raise ValueError("Task ID cannot be empty.")

    if type(site_id) is not int or site_id not in (1, 2, 3):
        raise ValueError(f"Invalid task site: {site_id}")

    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL statement cannot be empty.")

    if (
        not isinstance(fragments, list)
        or not fragments
        or not all(
            isinstance(fragment, str) and fragment.strip()
            for fragment in fragments
        )
    ):
        raise ValueError("Invalid task fragments.")

    if (
        not isinstance(output_columns, list)
        or not output_columns
        or not all(
            isinstance(column, str) and column.strip()
            for column in output_columns
        )
    ):
        raise ValueError("Invalid task output columns.")

    if parameters is not None and not isinstance(parameters, dict):
        raise ValueError("SQL parameters must be a dictionary.")

    return {
        "task_id": task_id,
        "site_id": site_id,
        "sql": sql,
        "parameters": (
            parameters.copy()
            if parameters is not None
            else {}
        ),
        "fragments": [
            fragment.upper()
            for fragment in fragments
        ],
        "output_columns": output_columns.copy(),
    }



class ResultNodeType(str, Enum):
    """Supported result assembly node types."""

    TASK_RESULT = "TASK_RESULT"
    UNION_ALL = "UNION_ALL"
    JOIN = "JOIN"
    SELECTION = "SELECTION"
    PROJECTION = "PROJECTION"
    EMPTY = "EMPTY"


def create_result_node(
    node_type: ResultNodeType | str,
    children: list[dict] | None = None,
    **properties,
) -> dict:
    """Create a result assembly node."""

    node_type = ResultNodeType(node_type)

    if "type" in properties:
        raise ValueError("Reserved property: type")

    node = {
        "type": node_type.value,
        **properties,
    }

    if children is not None:
        node["children"] = children.copy()

    return node


def task_result_node(task_id: str) -> dict:
    """Reference the result of a SQL execution task."""

    if not isinstance(task_id, str) or not task_id.strip():
        raise ValueError("Task ID cannot be empty.")

    return create_result_node(
        ResultNodeType.TASK_RESULT,
        task_id=task_id,
    )


def result_union_all_node(
    children: list[dict],
) -> dict:
    """Combine task results while preserving duplicate rows."""

    if not isinstance(children, list) or len(children) < 2:
        raise ValueError(
            "UNION ALL requires at least two children."
        )

    return create_result_node(
        ResultNodeType.UNION_ALL,
        children=children,
    )


def result_join_node(
    left: dict,
    right: dict,
    condition: str,
) -> dict:
    """Join two intermediate result sets."""

    if not isinstance(condition, str) or not condition.strip():
        raise ValueError("Join condition cannot be empty.")

    return create_result_node(
        ResultNodeType.JOIN,
        children=[left, right],
        join_type="INNER",
        condition=condition,
    )


def result_selection_node(
    condition: str,
    child: dict,
) -> dict:
    """Filter intermediate query results."""

    if not isinstance(condition, str) or not condition.strip():
        raise ValueError("Selection condition cannot be empty.")

    return create_result_node(
        ResultNodeType.SELECTION,
        children=[child],
        condition=condition,
    )


def result_projection_node(
    attributes: list[str],
    child: dict,
) -> dict:
    """Select the required output attributes."""

    if (
        not isinstance(attributes, list)
        or not attributes
        or not all(
            isinstance(attribute, str) and attribute.strip()
            for attribute in attributes
        )
    ):
        raise ValueError("Invalid projection attributes.")

    return create_result_node(
        ResultNodeType.PROJECTION,
        children=[child],
        attributes=attributes.copy(),
    )


def result_empty_node(columns: list[str]) -> dict:
    """Represent an empty result with known output columns."""

    if (
        not isinstance(columns, list)
        or not columns
        or not all(
            isinstance(column, str) and column.strip()
            for column in columns
        )
    ):
        raise ValueError("Invalid empty result columns.")

    return create_result_node(
        ResultNodeType.EMPTY,
        columns=columns.copy(),
    )




def build_execution_plan(
    plan_type: PlanType | str,
    coordinator_site: int,
    tasks: list[dict],
    result_tree: dict,
) -> dict:
    """Build a complete distributed execution plan."""

    from copy import deepcopy

    if not isinstance(tasks, list):
        raise ValueError("Tasks must be a list.")

    if not isinstance(result_tree, dict):
        raise ValueError("Result tree must be a dictionary.")

    return create_execution_plan(
        plan_type=plan_type,
        coordinator_site=coordinator_site,
        tasks=deepcopy(tasks),
        result_tree=deepcopy(result_tree),
    )


def get_task_by_id(plan: dict, task_id: str) -> dict:
    """Retrieve a SQL task by its identifier."""

    from copy import deepcopy

    for task in plan["tasks"]:
        if task["task_id"] == task_id:
            return deepcopy(task)

    raise ValueError(f"Unknown task ID: {task_id}")


def get_tasks_by_site(plan: dict, site_id: int) -> list[dict]:
    """Retrieve all SQL tasks assigned to a specific site."""

    from copy import deepcopy

    if type(site_id) is not int or site_id not in (1, 2, 3):
        raise ValueError(f"Invalid site: {site_id}")

    return deepcopy([
        task
        for task in plan["tasks"]
        if task["site_id"] == site_id
    ])


def get_involved_sites(plan: dict) -> list[int]:
    """Return all sites assigned at least one SQL task."""

    return sorted({
        task["site_id"]
        for task in plan["tasks"]
    })


def get_local_tasks(plan: dict) -> list[dict]:
    """Retrieve tasks executed at the coordinator site."""

    return get_tasks_by_site(
        plan,
        plan["coordinator_site"],
    )


def get_remote_tasks(plan: dict) -> list[dict]:
    """Retrieve tasks requiring remote execution."""

    from copy import deepcopy

    coordinator_site = plan["coordinator_site"]

    return deepcopy([
        task
        for task in plan["tasks"]
        if task["site_id"] != coordinator_site
    ])


def get_accessed_fragments(plan: dict) -> list[str]:
    """Return unique physical fragments accessed by the plan."""

    return sorted({
        fragment
        for task in plan["tasks"]
        for fragment in task["fragments"]
    })


def get_plan_summary(plan: dict) -> dict:
    """Return structural execution plan statistics."""

    local_tasks = get_local_tasks(plan)
    remote_tasks = get_remote_tasks(plan)
    involved_sites = get_involved_sites(plan)
    accessed_fragments = get_accessed_fragments(plan)

    return {
        "plan_type": plan["plan_type"],
        "coordinator_site": plan["coordinator_site"],
        "total_tasks": len(plan["tasks"]),
        "local_tasks": len(local_tasks),
        "remote_tasks": len(remote_tasks),
        "involved_sites": involved_sites,
        "total_involved_sites": len(involved_sites),
        "accessed_fragments": accessed_fragments,
        "total_accessed_fragments": len(accessed_fragments),
    }
