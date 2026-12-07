
"""Generate distributed execution plans from localized trees."""

from copy import deepcopy

from .execution_plan import (
    PlanType,
    create_sql_task,
    build_execution_plan,
    task_result_node,
    result_union_all_node,
    result_join_node,
    result_selection_node,
    result_projection_node,
    result_empty_node,
)

from .execution_plan_validator import (
    validate_execution_plan,
)

from .physical_sql_builder import (
    build_physical_sql,
    collect_fragments,
    get_output_columns,
    normalize_predicate,
    resolve_attribute,
)

from .vertical_reducer import (
    is_vertical_reconstruction_join,
)

from .query_tree import (
    projection_node,
    validate_tree,
)


def distribute_operators(tree: dict) -> dict:
    """Distribute selections and projections over UNION ALL."""

    node = deepcopy(tree)

    if "children" in node:

        node["children"] = [
            distribute_operators(child)
            for child in node["children"]
        ]

    if node["type"] not in (
        "SELECTION",
        "PROJECTION",
    ):
        return node

    child = node["children"][0]

    if child["type"] != "UNION_ALL":
        return node

    result = deepcopy(child)
    children = []

    for branch in child["children"]:

        operator = deepcopy(node)
        operator["children"] = [branch]

        children.append(
            distribute_operators(operator)
        )

    result["children"] = children

    return result


def contains_node(tree: dict, node_type: str) -> bool:

    if tree["type"] == node_type:
        return True

    return any(
        contains_node(child, node_type)
        for child in tree.get("children", [])
    )


def can_compile_locally(tree: dict) -> bool:

    fragments = collect_fragments(tree)

    sites = {
        fragment["site_id"]
        for fragment in fragments
    }

    return (
        len(sites) == 1
        and not contains_node(tree, "UNION_ALL")
        and not contains_node(tree, "EMPTY")
        and not contains_node(tree, "RELATION")
    )


class ExecutionPlanGenerator:

    def __init__(
        self,
        plan_type: PlanType | str,
        coordinator_site: int,
    ):

        self.plan_type = PlanType(plan_type)
        self.coordinator_site = coordinator_site
        self.tasks = []

    def create_task(self, tree: dict) -> dict:

        physical = build_physical_sql(tree)

        task_id = f"T{len(self.tasks) + 1:03d}"

        task = create_sql_task(
            task_id=task_id,
            site_id=physical["site_id"],
            sql=physical["sql"],
            fragments=physical["fragments"],
            output_columns=physical["output_columns"],
            parameters=physical["parameters"],
        )

        self.tasks.append(task)

        return task_result_node(task_id)

    def build_result_tree(self, tree: dict) -> dict:

        node_type = tree["type"]

        # Empty relations require no SQL task.
        if node_type == "EMPTY":
            return result_empty_node(
                tree["columns"]
            )

        # Compile optimized single-site operations.
        if (
            self.plan_type == PlanType.OPTIMIZED
            and can_compile_locally(tree)
        ):
            return self.create_task(tree)

        # Both plans can scan physical fragments.
        if node_type == "FRAGMENT":
            return self.create_task(tree)

        # Both plans reconstruct Site 3 locally.
        if is_vertical_reconstruction_join(tree):
            return self.create_task(tree)

        if node_type == "UNION_ALL":

            # Verify that branches return compatible columns.
            get_output_columns(tree)

            return result_union_all_node([
                self.build_result_tree(child)
                for child in tree["children"]
            ])

        if node_type == "SELECTION":

            child = tree["children"][0]

            columns = get_output_columns(child)

            condition = normalize_predicate(
                tree["condition"],
                columns,
            )

            return result_selection_node(
                condition,
                self.build_result_tree(child),
            )

        if node_type == "PROJECTION":

            child = tree["children"][0]

            columns = get_output_columns(child)

            attributes = [
                resolve_attribute(attribute, columns)
                for attribute in tree["attributes"]
            ]

            return result_projection_node(
                attributes,
                self.build_result_tree(child),
            )

        if node_type == "JOIN":

            left, right = tree["children"]

            columns = get_output_columns(tree)

            condition = normalize_predicate(
                tree["condition"],
                columns,
            )

            return result_join_node(
                self.build_result_tree(left),
                self.build_result_tree(right),
                condition,
            )

        raise ValueError(
            f"Unsupported execution node: {node_type}"
        )

    def generate(self, tree: dict) -> dict:

        self.tasks = []

        errors = validate_tree(tree)

        if errors:
            raise ValueError(
                "Invalid query tree: "
                + "; ".join(errors)
            )

        if contains_node(tree, "RELATION"):
            raise ValueError(
                "Global relations must be localized."
            )

        tree = deepcopy(tree)

        if tree["type"] != "PROJECTION":
            raise ValueError(
                "Query tree must have a final projection."
            )

        final_attributes = tree["attributes"]

        child = tree["children"][0]

        if self.plan_type == PlanType.OPTIMIZED:

            child = distribute_operators(child)

            available = get_output_columns(child)

            required = list(dict.fromkeys([
                resolve_attribute(attribute, available)
                for attribute in final_attributes
            ]))

            # Push required output columns toward execution sites.
            child = projection_node(required, child)

            child = distribute_operators(child)

        available = get_output_columns(child)

        final_columns = [
            resolve_attribute(attribute, available)
            for attribute in final_attributes
        ]

        result_tree = result_projection_node(
            final_columns,
            self.build_result_tree(child),
        )

        plan = build_execution_plan(
            self.plan_type,
            self.coordinator_site,
            self.tasks,
            result_tree,
        )

        errors = validate_execution_plan(plan)

        if errors:
            raise ValueError(
                "Invalid generated execution plan: "
                + "; ".join(errors)
            )

        return plan


def generate_execution_plan(
    tree: dict,
    current_site: int,
    plan_type: PlanType | str,
) -> dict:

    generator = ExecutionPlanGenerator(
        plan_type,
        current_site,
    )

    return generator.generate(tree)
