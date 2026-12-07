
"""Replace global relations with physical reconstruction trees."""

from copy import deepcopy

from .reconstruction import build_reconstruction_tree
from .query_tree import validate_tree


def localize_query_tree(
    tree: dict,
    current_site: int,
) -> dict:
    """Localize every global relation in a query tree."""

    if type(current_site) is not int or current_site not in (1, 2, 3):
        raise ValueError(f"Invalid site: {current_site}")

    errors = validate_tree(tree)

    if errors:
        raise ValueError(
            "Invalid input tree: " + "; ".join(errors)
        )

    def localize(node):

        if node["type"] == "RELATION":

            relation_name = node["name"]

            alias = node.get(
                "alias",
                relation_name,
            ).lower()

            reconstructed = build_reconstruction_tree(
                relation_name,
                current_site,
            )

            reconstructed["logical_relation"] = relation_name
            reconstructed["relation_alias"] = alias

            def annotate(fragment):

                if fragment["type"] == "FRAGMENT":
                    fragment["logical_relation"] = relation_name
                    fragment["relation_alias"] = alias

                for child in fragment.get("children", []):
                    annotate(child)

            annotate(reconstructed)

            return reconstructed

        result = deepcopy(node)

        if "children" in node:
            result["children"] = [
                localize(child)
                for child in node["children"]
            ]

        return result

    localized = localize(tree)

    errors = validate_tree(localized)

    if errors:
        raise ValueError(
            "Invalid localized tree: " + "; ".join(errors)
        )

    return localized
