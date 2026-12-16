"""Phase 8: AI tool comparison template generator and Phase 7 scorer."""

import csv
import json
from pathlib import Path
from typing import Any

from src.eval import ERROR_LABELS, classify_error, load_dataset, suggest_symbol_mapping

DEFAULT_TOOLS = ("Gemini", "ChatGPT", "Claude")

COMPARISON_FIELDS = [
    "tool",
    "tool_version",
    "date_collected",
    "id",
    "direction",
    "input_text",
    "input_propositions",
    "expected",
    "output_propositions",
    "output_expression",
    "output_english",
    "manual_correct",
    "notes",
]


def create_blank_comparison_csv(
    english_csv: str | Path,
    logic_csv: str | Path,
    output_csv: str | Path,
    tools: tuple[str, ...] = DEFAULT_TOOLS,
) -> Path:
    """Create a blank comparison CSV with 20 + 20 items for each AI tool."""
    e_rows = load_dataset(english_csv)
    l_rows = load_dataset(logic_csv)
    out_path = Path(output_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COMPARISON_FIELDS)
        writer.writeheader()
        for tool in tools:
            for row in e_rows:
                writer.writerow(
                    {
                        "tool": tool,
                        "tool_version": "",
                        "date_collected": "",
                        "id": row["id"],
                        "direction": "english_to_logic",
                        "input_text": row["english"],
                        "input_propositions": json.dumps(row["propositions"], ensure_ascii=False),
                        "expected": row["expected_expression"],
                        "output_propositions": "",
                        "output_expression": "",
                        "output_english": "",
                        "manual_correct": "",
                        "notes": "",
                    }
                )
            for row in l_rows:
                writer.writerow(
                    {
                        "tool": tool,
                        "tool_version": "",
                        "date_collected": "",
                        "id": row["id"],
                        "direction": "logic_to_english",
                        "input_text": row["expression"],
                        "input_propositions": json.dumps(row["propositions"], ensure_ascii=False),
                        "expected": row["expected_english"],
                        "output_propositions": "",
                        "output_expression": "",
                        "output_english": "",
                        "manual_correct": "",
                        "notes": "",
                    }
                )
    return out_path


def _is_recorded(row: dict[str, str]) -> bool:
    if row["direction"] == "english_to_logic":
        return bool(row.get("output_expression", "").strip())
    return bool(row.get("output_english", "").strip())


def check_completion(
    csv_path: str | Path,
    tools: tuple[str, ...] = DEFAULT_TOOLS,
) -> dict[str, int]:
    """Return the count of recorded results (out of 40) for each tool."""
    counts = {tool: 0 for tool in tools}
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tool = row.get("tool", "")
            if tool in counts and _is_recorded(row):
                counts[tool] += 1
    return counts


def _parse_json_dict(raw: str) -> dict[str, str]:
    text = raw.strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return {}
    if isinstance(data, dict):
        return {str(k): str(v) for k, v in data.items()}
    return {}


def score_tool_comparison(
    csv_path: str | Path,
    tools: tuple[str, ...] = DEFAULT_TOOLS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Score recorded tool outputs with Phase 7 and list incorrect translations."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        all_rows = list(csv.DictReader(f))

    summary_rows: list[dict[str, Any]] = []
    incorrect_rows: list[dict[str, Any]] = []

    for tool in tools:
        tool_rows = [r for r in all_rows if r.get("tool") == tool]
        e2l_total = 0
        e2l_correct = 0
        l2e_total = 0
        l2e_correct = 0
        error_counts = {label: 0 for label in ERROR_LABELS}

        for row in tool_rows:
            if not _is_recorded(row):
                continue

            if row["direction"] == "english_to_logic":
                e2l_total += 1
                expected_props = _parse_json_dict(row["input_propositions"])
                pred_props = _parse_json_dict(row["output_propositions"]) or expected_props
                pred_expr = row["output_expression"].strip()
                mapping = suggest_symbol_mapping(pred_props, expected_props)
                label = classify_error(
                    pred_expr,
                    row["expected"],
                    pred_props,
                    expected_props,
                    mapping,
                )
                if label == "":
                    e2l_correct += 1
                else:
                    if label in error_counts:
                        error_counts[label] += 1
                    incorrect_rows.append(
                        {
                            "tool": tool,
                            "tool_version": row.get("tool_version", ""),
                            "date_collected": row.get("date_collected", ""),
                            "id": row["id"],
                            "direction": row["direction"],
                            "input_text": row["input_text"],
                            "expected": row["expected"],
                            "actual_output": pred_expr,
                            "reason": label if not row.get("notes") else f"{label}: {row['notes']}",
                        }
                    )
            else:
                l2e_total += 1
                mark = row.get("manual_correct", "").strip().lower()
                if mark in ("y", "yes", "true", "1"):
                    l2e_correct += 1
                else:
                    reason = row.get("notes", "").strip() or (
                        "marked incorrect" if mark in ("n", "no", "false", "0") else "unscored"
                    )
                    incorrect_rows.append(
                        {
                            "tool": tool,
                            "tool_version": row.get("tool_version", ""),
                            "date_collected": row.get("date_collected", ""),
                            "id": row["id"],
                            "direction": row["direction"],
                            "input_text": row["input_text"],
                            "expected": row["expected"],
                            "actual_output": row["output_english"].strip(),
                            "reason": reason,
                        }
                    )

        total_recorded = e2l_total + l2e_total
        total_correct = e2l_correct + l2e_correct
        summary_rows.append(
            {
                "tool": tool,
                "total_recorded": total_recorded,
                "e2l_correct": e2l_correct,
                "e2l_total": e2l_total,
                "l2e_correct": l2e_correct,
                "l2e_total": l2e_total,
                "overall_accuracy": (total_correct / total_recorded) if total_recorded else 0.0,
                "wrong_connective": error_counts["wrong connective"],
                "reversed_implication": error_counts["reversed implication"],
                "missed_negation": error_counts["missed negation"],
                "bad_atomic_split": error_counts["bad atomic split"],
            }
        )

    return summary_rows, incorrect_rows


def export_comparison_results(
    summary_rows: list[dict[str, Any]],
    incorrect_rows: list[dict[str, Any]],
    summary_path: str | Path,
    errors_path: str | Path,
) -> tuple[Path, Path]:
    """Export tool comparison summary and incorrect translations to CSV files."""
    s_path = Path(summary_path)
    e_path = Path(errors_path)
    s_path.parent.mkdir(parents=True, exist_ok=True)
    e_path.parent.mkdir(parents=True, exist_ok=True)

    summary_fields = [
        "tool",
        "total_recorded",
        "e2l_correct",
        "e2l_total",
        "l2e_correct",
        "l2e_total",
        "overall_accuracy",
        "wrong_connective",
        "reversed_implication",
        "missed_negation",
        "bad_atomic_split",
    ]
    with open(s_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=summary_fields)
        writer.writeheader()
        for row in summary_rows:
            formatted = dict(row)
            formatted["overall_accuracy"] = f"{float(row.get('overall_accuracy', 0.0)):.4f}"
            writer.writerow(formatted)

    error_fields = [
        "tool",
        "tool_version",
        "date_collected",
        "id",
        "direction",
        "input_text",
        "expected",
        "actual_output",
        "reason",
    ]
    with open(e_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=error_fields)
        writer.writeheader()
        writer.writerows(incorrect_rows)

    return s_path, e_path
