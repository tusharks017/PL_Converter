"""Shared result format and operator specification for conversions."""

from typing import TypedDict

# Canonical propositional logic operators (highest to lowest precedence).
OPERATORS = ("¬", "∧", "∨", "→", "↔")

# Accepted ASCII aliases mapped to canonical operators.
ASCII_TO_CANONICAL = {
    "~": "¬",
    "&": "∧",
    "|": "∨",
    "->": "→",
    "<->": "↔",
}

# Operator precedence (higher number binds tighter); '→' is right-associative.
PRECEDENCE = {
    "¬": 5,
    "∧": 4,
    "∨": 3,
    "→": 2,
    "↔": 1,
}

RESULT_KEYS = ("english", "propositions", "expression", "method")


class ConversionResult(TypedDict):
    """Standard dictionary returned by all English <-> Logic converters."""

    english: str
    propositions: dict[str, str]
    expression: str
    method: str


def make_result(
    english: str,
    propositions: dict[str, str],
    expression: str,
    method: str,
) -> ConversionResult:
    """Build a conversion result dictionary in the standard format."""
    return {
        "english": english,
        "propositions": dict(propositions),
        "expression": expression,
        "method": method,
    }


def validate_result(data: object) -> tuple[bool, str]:
    """Check whether `data` matches the standard ConversionResult shape."""
    if not isinstance(data, dict):
        return False, "Result must be a dictionary."

    for key in RESULT_KEYS:
        if key not in data:
            return False, f"Missing required key: {key}"

    if not isinstance(data["english"], str):
        return False, "'english' must be a string."
    if not isinstance(data["expression"], str):
        return False, "'expression' must be a string."
    if not isinstance(data["method"], str):
        return False, "'method' must be a string."

    props = data["propositions"]
    if not isinstance(props, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in props.items()
    ):
        return False, "'propositions' must map symbol strings to description strings."

    return True, ""
