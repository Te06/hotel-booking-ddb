
"""Validate distributed execution plans."""

from .execution_plan import PlanType, ResultNodeType
from .fragmentation import get_fragment_location


VALID_SITES = {1, 2, 3}


def is_valid_site(value) -> bool:
    return type(value) is int and value in VALID_SITES


def is_nonempty_string(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_string_list(value) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(is_nonempty_string(item) for item in value)
    )


def validate_execution_plan(plan: dict) -> list[str]:
    """Return structural and consistency errors in an execution plan."""

    errors = []

    if not isinstance(plan, dict):
        return ["Execution plan must be a dictionary."]

    # 1. Validate plan type
    try:
        PlanType(plan.get("plan_type"))
    except (ValueError, TypeError):
        errors.append("Invalid execution plan type.")

    # 2. Validate coordinator
    if not is_valid_site(plan.get("coordinator_site")):
        errors.append("Invalid coordinator site.")

    # 3. Validate SQL tasks
    tasks = plan.get("tasks")

    if not isinstance(tasks, list):
        errors.append("Tasks must be a list.")
        return errors

    task_ids = set()

    for index, task in enumerate(tasks):

        path = f"tasks[{index}]"

        if not isinstance(task, dict):
            errors.append(f"{path}: Task must be a dictionary.")
            continue

        task_id = task.get("task_id")
        site_id = task.get("site_id")

        # Task ID
        if not is_nonempty_string(task_id):
            errors.append(f"{path}: Invalid task ID.")

        elif task_id in task_ids:
            errors.append(f"{path}: Duplicate task ID: {task_id}.")

        else:
            task_ids.add(task_id)

        # Target site
        if not is_valid_site(site_id):
            errors.append(f"{path}: Invalid task site.")

        # SQL statement
        if not is_nonempty_string(task.get("sql")):
            errors.append(f"{path}: Invalid SQL statement.")

        # Bind parameters
        if not isinstance(task.get("parameters"), dict):
            errors.append(f"{path}: Invalid SQL parameters.")

        # Output columns
        if not is_string_list(task.get("output_columns")):
            errors.append(f"{path}: Invalid output columns.")

        # Physical fragments
        fragments = task.get("fragments")

        if not is_string_list(fragments):
            errors.append(f"{path}: Invalid task fragments.")
            continue

        # Fragment allocation
        for fragment in fragments:

            try:
                locations = get_fragment_location(fragment)

            except ValueError:
                errors.append(
                    f"{path}: Unknown physical fragment: {fragment}."
                )
                continue

            if is_valid_site(site_id) and site_id not in locations:
                errors.append(
                    f"{path}: Fragment {fragment} "
                    f"is not available at site {site_id}."
                )

    # 4. Validate result assembly tree
    referenced_tasks = set()

    def visit(node, path="result_tree"):

        if not isinstance(node, dict):
            errors.append(f"{path}: Node must be a dictionary.")
            return

        try:
            node_type = ResultNodeType(node.get("type"))

        except (ValueError, TypeError):
            errors.append(f"{path}: Invalid result node type.")
            return

        children = node.get("children", [])

        if not isinstance(children, list):
            errors.append(f"{path}: Children must be a list.")
            return

        child_count = len(children)

        # TASK_RESULT
        if node_type == ResultNodeType.TASK_RESULT:

            task_id = node.get("task_id")

            if not is_nonempty_string(task_id):
                errors.append(f"{path}: Invalid task reference.")

            else:
                referenced_tasks.add(task_id)

                if task_id not in task_ids:
                    errors.append(
                        f"{path}: Unknown task reference: {task_id}."
                    )

            if child_count != 0:
                errors.append(
                    f"{path}: TASK_RESULT cannot have children."
                )

        # UNION_ALL
        elif node_type == ResultNodeType.UNION_ALL:

            if child_count < 2:
                errors.append(
                    f"{path}: UNION_ALL requires at least two children."
                )

        # JOIN
        elif node_type == ResultNodeType.JOIN:

            if node.get("join_type") != "INNER":
                errors.append(f"{path}: Unsupported join type.")

            if not is_nonempty_string(node.get("condition")):
                errors.append(f"{path}: Missing join condition.")

            if child_count != 2:
                errors.append(
                    f"{path}: JOIN requires exactly two children."
                )

        # SELECTION
        elif node_type == ResultNodeType.SELECTION:

            if not is_nonempty_string(node.get("condition")):
                errors.append(f"{path}: Missing selection condition.")

            if child_count != 1:
                errors.append(
                    f"{path}: SELECTION requires exactly one child."
                )

        # PROJECTION
        elif node_type == ResultNodeType.PROJECTION:

            if not is_string_list(node.get("attributes")):
                errors.append(
                    f"{path}: Invalid projection attributes."
                )

            if child_count != 1:
                errors.append(
                    f"{path}: PROJECTION requires exactly one child."
                )

        # EMPTY
        elif node_type == ResultNodeType.EMPTY:

            if not is_string_list(node.get("columns")):
                errors.append(f"{path}: Invalid empty result columns.")

            if child_count != 0:
                errors.append(f"{path}: EMPTY cannot have children.")

        # Recursive validation
        for index, child in enumerate(children):
            visit(child, f"{path}.children[{index}]")

    visit(plan.get("result_tree"))

    # 5. Detect unused SQL tasks
    unused_tasks = task_ids - referenced_tasks

    for task_id in sorted(unused_tasks):
        errors.append(f"Unused SQL task: {task_id}.")

    return errors
