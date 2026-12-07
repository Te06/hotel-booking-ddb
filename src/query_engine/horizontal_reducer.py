
"""Conservative horizontal fragmentation reduction."""

from copy import deepcopy

from sqlglot import exp

from .fragmentation import get_horizontal_fragments
from .global_schema import get_columns
from .general_optimizer import parse_expression


TRUE = "TRUE"
FALSE = "FALSE"
UNKNOWN = "UNKNOWN"

ALL_TRUTH_VALUES = {TRUE, FALSE, UNKNOWN}

OTHER_COUNTRY = object()


def sql_not(value):
    if value == UNKNOWN:
        return UNKNOWN
    return FALSE if value == TRUE else TRUE


def sql_and(left, right):
    if FALSE in (left, right):
        return FALSE

    if UNKNOWN in (left, right):
        return UNKNOWN

    return TRUE


def sql_or(left, right):
    if TRUE in (left, right):
        return TRUE

    if UNKNOWN in (left, right):
        return UNKNOWN

    return FALSE


def is_country_column(node, alias):

    return (
        isinstance(node, exp.Column)
        and node.name.lower() == "country"
        and (
            not node.table
            or node.table.lower() == alias
        )
    )


def is_supported_country_literal(node):

    if not isinstance(node, exp.Literal):
        return False

    if not node.is_string:
        return False

    # Restrict pruning to ordinary uppercase country codes.
    value = node.this

    return (
        len(value) == 3
        and value.isascii()
        and value.isalpha()
        and value.isupper()
    )


def evaluate_possible_truth(node, country, alias):
    """Return possible SQL truth values for a predicate."""

    if isinstance(node, exp.Paren):
        return evaluate_possible_truth(
            node.this, country, alias
        )

    if isinstance(node, exp.Not):
        values = evaluate_possible_truth(
            node.this, country, alias
        )

        return {sql_not(value) for value in values}

    if isinstance(node, (exp.And, exp.Or)):

        left_values = evaluate_possible_truth(
            node.this, country, alias
        )

        right_values = evaluate_possible_truth(
            node.expression, country, alias
        )

        operator = (
            sql_and
            if isinstance(node, exp.And)
            else sql_or
        )

        return {
            operator(left, right)
            for left in left_values
            for right in right_values
        }

    if isinstance(node, exp.Is):

        if (
            is_country_column(node.this, alias)
            and isinstance(node.expression, exp.Null)
        ):
            return {
                TRUE if country is None else FALSE
            }

    if isinstance(node, (exp.EQ, exp.NEQ)):

        left = node.this
        right = node.expression

        if (
            is_country_column(right, alias)
            and not is_country_column(left, alias)
        ):
            left, right = right, left

        if is_country_column(left, alias):

            if isinstance(right, exp.Null):
                return {UNKNOWN}

            if isinstance(right, exp.Literal):

                if right.is_string and right.this == "":
                    return {UNKNOWN}

                if not is_supported_country_literal(right):
                    return ALL_TRUTH_VALUES.copy()

                if country is None:
                    return {UNKNOWN}

                matches = (
                    country is not OTHER_COUNTRY
                    and country == right.this
                )

                if isinstance(node, exp.NEQ):
                    matches = not matches

                return {TRUE if matches else FALSE}

    # Unsupported predicates are deliberately conservative.
    return ALL_TRUTH_VALUES.copy()


def collect_country_literals(expression, alias):

    values = set()

    for node in expression.walk():

        if not isinstance(node, (exp.EQ, exp.NEQ)):
            continue

        left = node.this
        right = node.expression

        if (
            is_country_column(left, alias)
            and is_supported_country_literal(right)
        ):
            values.add(right.this)

        elif (
            is_country_column(right, alias)
            and is_supported_country_literal(left)
        ):
            values.add(left.this)

    return values


def get_fragment_candidates(fragment, literals):

    if "countries" in fragment:
        candidates = list(fragment["countries"])

    else:

        excluded = set(
            fragment.get("excluded_countries", [])
        )

        candidates = list(literals - excluded)

        candidates.append(OTHER_COUNTRY)

    if fragment.get("includes_null", False):
        candidates.append(None)

    return candidates


def fragment_can_match(fragment, expression, alias):
    """Determine whether a fragment may satisfy a predicate."""

    literals = collect_country_literals(
        expression, alias
    )

    candidates = get_fragment_candidates(
        fragment, literals
    )

    for country in candidates:

        possible = evaluate_possible_truth(
            expression,
            country,
            alias,
        )

        if TRUE in possible:
            return True

    return False


def reduce_horizontal_fragments(tree: dict) -> dict:
    """Prune provably irrelevant BOOKING fragments."""

    tree = deepcopy(tree)

    def reduce(node, predicates):

        node_type = node["type"]

        if node_type == "SELECTION":

            expression = parse_expression(
                node["condition"]
            )

            node["children"] = [
                reduce(
                    node["children"][0],
                    predicates + [expression],
                )
            ]

            return node

        if (
            node_type == "UNION_ALL"
            and node.get("logical_relation") == "BOOKING"
        ):

            alias = node["relation_alias"]

            fragments = get_horizontal_fragments(
                "BOOKING"
            )

            if len(fragments) != len(node["children"]):
                return node

            combined = None

            for predicate in predicates:

                if combined is None:
                    combined = predicate.copy()

                else:
                    combined = exp.And(
                        this=combined,
                        expression=predicate.copy(),
                    )

            if combined is None:
                return node

            retained = []

            for fragment, child in zip(
                fragments,
                node["children"],
            ):

                if fragment_can_match(
                    fragment,
                    combined,
                    alias,
                ):
                    retained.append(child)

            if not retained:

                return {
                    "type": "EMPTY",
                    "columns": [
                        f"{alias}.{column}"
                        for column in get_columns("BOOKING")
                    ],
                    "logical_relation": "BOOKING",
                    "relation_alias": alias,
                }

            if len(retained) == 1:

                result = retained[0]

                result["logical_relation"] = "BOOKING"
                result["relation_alias"] = alias

                return result

            node["children"] = retained

            return node

        if "children" in node:

            # Do not propagate predicates across joins.
            # General optimization handles safe pushdown.
            child_predicates = (
                []
                if node_type == "JOIN"
                else predicates
            )

            node["children"] = [
                reduce(child, child_predicates)
                for child in node["children"]
            ]

        return node

    return reduce(tree, [])
