
"""Global relation reconstruction using common query tree nodes."""

from .fragmentation import (
    get_fragmentation_type,
    get_horizontal_fragments,
    get_replicas,
)

from .query_tree import (
    fragment_node,
    join_node,
    union_all_node,
)


def build_reconstruction_tree(
    table_name: str,
    current_site: int,
) -> dict:
    """Build a reconstruction tree from fragmentation metadata."""

    table_name = table_name.upper()

    if type(current_site) is not int or current_site not in (1, 2, 3):
        raise ValueError(f"Invalid site: {current_site}")

    fragmentation_type = get_fragmentation_type(table_name)

    # Full replication
    if fragmentation_type == "FULL_REPLICATION":

        for replica in get_replicas(table_name):

            if replica["site_id"] == current_site:
                return fragment_node(
                    replica["table"],
                    replica["site_id"],
                )

        raise ValueError("Local replica not found.")

    # Horizontal and mixed fragmentation
    children = []

    for fragment in get_horizontal_fragments(table_name):

        if fragment.get("virtual", False):

            vertical_fragments = fragment["vertical_fragments"]

            if len(vertical_fragments) != 2:
                raise ValueError(
                    "Expected exactly two vertical fragments."
                )

            left_fragment, right_fragment = vertical_fragments

            left_node = fragment_node(
                left_fragment["name"],
                left_fragment["site_id"],
            )

            right_node = fragment_node(
                right_fragment["name"],
                right_fragment["site_id"],
            )

            join_key = fragment["join_key"]

            condition = (
                f"{left_fragment['name']}.{join_key} = "
                f"{right_fragment['name']}.{join_key}"
            )

            children.append(
                join_node(
                    left_node,
                    right_node,
                    condition,
                )
            )

        else:

            children.append(
                fragment_node(
                    fragment["name"],
                    fragment["site_id"],
                )
            )

    return union_all_node(children)
