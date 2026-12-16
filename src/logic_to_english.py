"""Logic -> English converter (offline template tree-walker and Gemini version)."""

import json
from typing import Any

from src.llm import (
    GeminiError,
    _call_gemini,
    _extract_json_text,
    get_client,
    get_model_name,
)
from src.logic import Binary, Node, Not, Var, format_expr, get_variables, parse
from src.result import ConversionResult, make_result

_GEMINI_LOGIC_TO_ENGLISH_PROMPT = """Convert the following propositional logic expression into a clear, natural, unambiguous English sentence using the given proposition meanings.
Return ONLY a single valid JSON object with no markdown fences and no extra text.

Required JSON format:
{{
  "english": "<natural unambiguous English sentence>",
  "propositions": {propositions_json},
  "expression": "{expression}",
  "method": "gemini"
}}

Rules:
- Preserve exact logical meaning and operator grouping (including nested brackets).
- For inclusive OR, use "or"; for exclusive OR ((P ∨ Q) ∧ ¬(P ∧ Q)), use "either ... or ..., but not both".
- End the English sentence with a period.

Expression: {expression}
Propositions: {propositions_json}
"""


def _validate_inputs(expression: str, propositions: dict[str, str]) -> tuple[Node, dict[str, str]]:
    if not isinstance(propositions, dict):
        raise ValueError("'propositions' must be a dictionary mapping symbols to meanings.")

    node = parse(expression)
    used_vars = get_variables(node)
    cleaned_props: dict[str, str] = {}

    for sym in used_vars:
        meaning = propositions.get(sym)
        if not isinstance(meaning, str) or not meaning.strip():
            raise ValueError(f"Missing or empty meaning for proposition '{sym}'.")
        cleaned_props[sym] = meaning.strip().rstrip(".")

    # Keep any extra provided propositions cleanly formatted as well.
    for sym, meaning in propositions.items():
        if sym not in cleaned_props and isinstance(meaning, str) and meaning.strip():
            cleaned_props[sym] = meaning.strip().rstrip(".")

    return node, cleaned_props


def _render_node(node: Node, propositions: dict[str, str], is_root: bool = False) -> str:
    if isinstance(node, Var):
        return propositions[node.name]

    if isinstance(node, Not):
        inner = _render_node(node.operand, propositions, is_root=False)
        return f"it is not the case that {inner}"

    left_text = _render_node(node.left, propositions, is_root=False)
    right_text = _render_node(node.right, propositions, is_root=False)

    if node.op == "∧":
        if not is_root or isinstance(node.left, Binary) or isinstance(node.right, Binary):
            return f"both {left_text} and {right_text}"
        return f"{left_text} and {right_text}"

    if node.op == "∨":
        if not is_root or isinstance(node.left, Binary) or isinstance(node.right, Binary):
            return f"either {left_text} or {right_text}"
        return f"{left_text} or {right_text}"

    if node.op == "→":
        if isinstance(node.left, Binary) and node.left.op in ("→", "↔"):
            left_text = f"it is the case that {left_text}"
        return f"if {left_text}, then {right_text}"

    if node.op == "↔":
        if isinstance(node.left, Binary) and node.left.op in ("→", "↔"):
            left_text = f"it is the case that {left_text}"
        if isinstance(node.right, Binary) and node.right.op in ("→", "↔"):
            right_text = f"it is the case that {right_text}"
        return f"{left_text} if and only if {right_text}"

    raise ValueError(f"Unsupported operator: {node.op}")


def _finalize_sentence(text: str) -> str:
    text = text.strip()
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    if not text.endswith("."):
        text += "."
    return text


def logic_to_english_template(
    expression: str,
    propositions: dict[str, str],
) -> ConversionResult:
    """Convert a propositional logic expression to unambiguous English using AST templates."""
    node, cleaned_props = _validate_inputs(expression, propositions)
    english = _finalize_sentence(_render_node(node, cleaned_props, is_root=True))
    return make_result(
        english=english,
        propositions=cleaned_props,
        expression=format_expr(node),
        method="template",
    )


def logic_to_english_gemini(
    expression: str,
    propositions: dict[str, str],
    client: Any = None,
    model: str | None = None,
) -> ConversionResult:
    """Convert a propositional logic expression to natural English using the Gemini client."""
    node, cleaned_props = _validate_inputs(expression, propositions)
    canonical_expr = format_expr(node)
    props_json = json.dumps(cleaned_props, ensure_ascii=False)

    active_client = client if client is not None else get_client()
    active_model = model if model is not None else get_model_name()
    prompt = _GEMINI_LOGIC_TO_ENGLISH_PROMPT.format(
        expression=canonical_expr,
        propositions_json=props_json,
    )

    last_error = ""
    for attempt in range(2):
        current_prompt = (
            prompt
            if attempt == 0
            else f"{prompt}\nYour previous response was invalid ({last_error}). Return valid JSON only."
        )
        try:
            raw_text = _call_gemini(active_client, active_model, current_prompt)
            data = json.loads(_extract_json_text(raw_text))
            if not isinstance(data, dict):
                raise ValueError("JSON response must be an object.")
            english = data.get("english")
            if not isinstance(english, str) or not english.strip():
                raise ValueError("'english' must be a non-empty string.")
            return make_result(
                english=_finalize_sentence(english),
                propositions=cleaned_props,
                expression=canonical_expr,
                method="gemini",
            )
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = str(exc)

    raise GeminiError(f"Gemini returned an invalid Logic -> English result after retry: {last_error}")
