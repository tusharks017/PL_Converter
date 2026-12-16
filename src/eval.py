"""Evaluation engine: symbol alignment, equivalence checking, error labels, and CSV export."""

import csv
import difflib
import itertools
import json
import re
from pathlib import Path
from typing import Any, Callable

from src.logic import Binary, LogicSyntaxError, Node, Not, Var, equivalent, format_expr, parse

ERROR_LABELS = (
    "wrong connective",
    "reversed implication",
    "missed negation",
    "bad atomic split",
)


def _normalize_meaning(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", "", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _meaning_similarity(a: str, b: str) -> float:
    na = _normalize_meaning(a)
    nb = _normalize_meaning(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    seq = difflib.SequenceMatcher(None, na, nb).ratio()
    words_a = set(na.split())
    words_b = set(nb.split())
    jaccard = len(words_a & words_b) / len(words_a | words_b)
    return max(seq, jaccard)


def suggest_symbol_mapping(
    pred_props: dict[str, str],
    expected_props: dict[str, str],
) -> dict[str, str]:
    """Propose a 1-to-1 mapping {pred_symbol: expected_symbol} by meaning similarity."""
    if not pred_props or not expected_props:
        return {}

    pred_syms = list(pred_props.keys())
    exp_syms = list(expected_props.keys())
    scores = {
        (p, e): _meaning_similarity(pred_props[p], expected_props[e])
        for p in pred_syms
        for e in exp_syms
    }

    # Find exact maximum-weight 1-to-1 matching for small symbol counts.
    if len(pred_syms) <= 6 and len(exp_syms) <= 6:
        k = min(len(pred_syms), len(exp_syms))
        best_score = -1.0
        best_mapping: dict[str, str] = {}
        for p_subset in itertools.combinations(pred_syms, k):
            for e_perm in itertools.permutations(exp_syms, k):
                total = sum(scores[(p, e)] for p, e in zip(p_subset, e_perm))
                if total > best_score:
                    best_score = total
                    best_mapping = dict(zip(p_subset, e_perm))
        return best_mapping

    # Greedy fallback when there are more than 6 symbols.
    pairs = sorted(
        ((score, p, e) for (p, e), score in scores.items()),
        key=lambda item: item[0],
        reverse=True,
    )
    mapping: dict[str, str] = {}
    used_expected: set[str] = set()
    for _, p_sym, e_sym in pairs:
        if p_sym not in mapping and e_sym not in used_expected:
            mapping[p_sym] = e_sym
            used_expected.add(e_sym)
    return mapping


def confirm_symbol_mapping(
    proposed: dict[str, str],
    pred_props: dict[str, str],
    expected_props: dict[str, str],
    input_fn: Callable[[str], str] = input,
) -> dict[str, str]:
    """Let the student confirm or override the proposed symbol mapping."""
    lines = ["Proposed symbol mapping:"]
    for p_sym, e_sym in proposed.items():
        lines.append(
            f"  {p_sym} ('{pred_props.get(p_sym, '?')}') -> "
            f"{e_sym} ('{expected_props.get(e_sym, '?')}')"
        )
    print("\n".join(lines))

    choice = input_fn("Accept symbol mapping? [Y/n]: ").strip().lower()
    if choice in ("", "y", "yes"):
        return dict(proposed)

    raw = input_fn("Enter mapping as PRED=EXP (comma-separated): ").strip()
    updated = dict(proposed)
    for part in raw.split(","):
        if "=" in part:
            p_sym, e_sym = [s.strip() for s in part.split("=", 1)]
            if p_sym and e_sym:
                updated[p_sym] = e_sym
    return updated


def _rename_node(node: Node, mapping: dict[str, str]) -> Node:
    if isinstance(node, Var):
        return Var(mapping.get(node.name, node.name))
    if isinstance(node, Not):
        return Not(_rename_node(node.operand, mapping))
    return Binary(node.op, _rename_node(node.left, mapping), _rename_node(node.right, mapping))


def rename_expression(expr: str, mapping: dict[str, str]) -> str:
    """Rename proposition symbols in `expr` simultaneously using its AST."""
    return format_expr(_rename_node(parse(expr), mapping))


def compare_expressions(
    pred_expr: str,
    expected_expr: str,
    mapping: dict[str, str] | None = None,
) -> bool:
    """Compare two expressions using logical equivalence, not string matching."""
    aligned = rename_expression(pred_expr, mapping) if mapping else pred_expr
    return equivalent(aligned, expected_expr)


def _flip_implications(node: Node) -> list[Node]:
    if isinstance(node, Var):
        return []
    if isinstance(node, Not):
        return [Not(v) for v in _flip_implications(node.operand)]

    variants: list[Node] = []
    if node.op == "→":
        variants.append(Binary("→", node.right, node.left))
    for left_var in _flip_implications(node.left):
        variants.append(Binary(node.op, left_var, node.right))
    for right_var in _flip_implications(node.right):
        variants.append(Binary(node.op, node.left, right_var))
    return variants


def _toggle_single_negation(node: Node) -> list[Node]:
    variants: list[Node] = [node.operand if isinstance(node, Not) else Not(node)]
    if isinstance(node, Not):
        for inner_var in _toggle_single_negation(node.operand):
            variants.append(Not(inner_var))
    elif isinstance(node, Binary):
        for left_var in _toggle_single_negation(node.left):
            variants.append(Binary(node.op, left_var, node.right))
        for right_var in _toggle_single_negation(node.right):
            variants.append(Binary(node.op, node.left, right_var))
    return variants


def classify_error(
    pred_expr: str,
    expected_expr: str,
    pred_props: dict[str, str],
    expected_props: dict[str, str],
    mapping: dict[str, str],
) -> str:
    """Return '' if equivalent, or an error label describing the mismatch."""
    if pred_expr.strip().lower() == "unsupported":
        return "unsupported"

    try:
        aligned_node = _rename_node(parse(pred_expr), mapping)
        exp_node = parse(expected_expr)
    except LogicSyntaxError:
        return "invalid_syntax"

    if len(pred_props) != len(expected_props) or set(mapping.values()) != set(expected_props.keys()):
        return "bad atomic split"

    for p_sym, e_sym in mapping.items():
        if _meaning_similarity(pred_props.get(p_sym, ""), expected_props.get(e_sym, "")) < 0.25:
            return "bad atomic split"

    if equivalent(aligned_node, exp_node):
        return ""

    if any(equivalent(variant, exp_node) for variant in _flip_implications(aligned_node)):
        return "reversed implication"

    if any(equivalent(variant, exp_node) for variant in _toggle_single_negation(aligned_node)):
        return "missed negation"

    return "wrong connective"


def load_dataset(csv_path: str | Path) -> list[dict[str, Any]]:
    """Load a CSV dataset and decode its JSON `propositions` column."""
    rows: list[dict[str, Any]] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            parsed = dict(row)
            if isinstance(parsed.get("propositions"), str):
                parsed["propositions"] = json.loads(parsed["propositions"])
            rows.append(parsed)
    return rows


def score_logic_to_english(
    items: list[dict[str, Any]],
    input_fn: Callable[[str], str] = input,
) -> list[dict[str, Any]]:
    """Let the student mark each Logic -> English translation as correct or incorrect."""
    scored: list[dict[str, Any]] = []
    for item in items:
        item_id = item.get("id", "")
        expr = item.get("expression", "")
        english = item.get("english", "")
        ans = input_fn(f"[{item_id}] {expr} -> '{english}' | Correct? [y/n]: ").strip().lower()
        row = dict(item)
        row["correct"] = ans in ("y", "yes")
        scored.append(row)
    return scored


def evaluate_predictions(
    dataset_rows: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    method: str,
    confirm_mapping: bool = False,
    input_fn: Callable[[str], str] = input,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Evaluate English -> Logic predictions and return (summary, details)."""
    details: list[dict[str, Any]] = []
    counts = {label: 0 for label in ERROR_LABELS}
    correct = 0
    unsupported = 0

    for row, pred in zip(dataset_rows, predictions):
        expected_props = (
            json.loads(row["propositions"])
            if isinstance(row["propositions"], str)
            else row["propositions"]
        )
        pred_props = pred.get("propositions", {})
        pred_expr = pred.get("expression", "")
        expected_expr = row["expected_expression"]

        mapping = suggest_symbol_mapping(pred_props, expected_props)
        if confirm_mapping and pred_expr != "unsupported" and pred_props:
            mapping = confirm_symbol_mapping(mapping, pred_props, expected_props, input_fn=input_fn)

        error_label = classify_error(pred_expr, expected_expr, pred_props, expected_props, mapping)
        is_correct = error_label == ""
        if is_correct:
            correct += 1
        elif error_label == "unsupported":
            unsupported += 1
        elif error_label in counts:
            counts[error_label] += 1

        details.append(
            {
                "id": row.get("id", ""),
                "method": method,
                "english": row.get("english", ""),
                "expected_expression": expected_expr,
                "predicted_expression": pred_expr,
                "mapping": json.dumps(mapping, ensure_ascii=False),
                "correct": is_correct,
                "error_label": error_label,
            }
        )

    total = len(details)
    summary = {
        "method": method,
        "total": total,
        "correct": correct,
        "unsupported": unsupported,
        "accuracy": (correct / total) if total else 0.0,
        "wrong_connective": counts["wrong connective"],
        "reversed_implication": counts["reversed implication"],
        "missed_negation": counts["missed negation"],
        "bad_atomic_split": counts["bad atomic split"],
    }
    return summary, details


def export_accuracy_csv(summary_rows: list[dict[str, Any]], output_path: str | Path) -> Path:
    """Export method-level accuracy summary rows to CSV."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "method",
        "total",
        "correct",
        "unsupported",
        "accuracy",
        "wrong_connective",
        "reversed_implication",
        "missed_negation",
        "bad_atomic_split",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in summary_rows:
            formatted = dict(row)
            formatted["accuracy"] = f"{float(row.get('accuracy', 0.0)):.4f}"
            writer.writerow(formatted)
    return path


def export_details_csv(detail_rows: list[dict[str, Any]], output_path: str | Path) -> Path:
    """Export per-item evaluation results to CSV."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "id",
        "method",
        "english",
        "expected_expression",
        "predicted_expression",
        "mapping",
        "correct",
        "error_label",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(detail_rows)
    return path

