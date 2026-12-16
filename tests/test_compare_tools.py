"""Tests for Phase 8: AI tool comparison blank CSV, completion check, and scoring."""

import csv
from pathlib import Path

import pytest

from src.compare_tools import (
    DEFAULT_TOOLS,
    check_completion,
    create_blank_comparison_csv,
    export_comparison_results,
    score_tool_comparison,
)


def test_create_blank_comparison_csv_has_120_blank_rows(tmp_path):
    root = Path(__file__).resolve().parent.parent
    out_csv = tmp_path / "ai_tool_results.csv"
    create_blank_comparison_csv(
        root / "data" / "english.csv",
        root / "data" / "logic.csv",
        out_csv,
    )
    with open(out_csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 120
    assert check_completion(out_csv) == {tool: 0 for tool in DEFAULT_TOOLS}


def test_score_tool_comparison_with_phase_7_and_export(tmp_path):
    root = Path(__file__).resolve().parent.parent
    csv_path = tmp_path / "ai_tool_results.csv"
    create_blank_comparison_csv(
        root / "data" / "english.csv",
        root / "data" / "logic.csv",
        csv_path,
        tools=("Gemini",),
    )

    # Simulate 2 recorded rows for Gemini: 1 equivalent, 1 reversed implication, 1 L2E incorrect.
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for r in rows:
        r["tool_version"] = "test-v1"
        r["date_collected"] = "2026-12-16"
        if r["id"] == "E05":
            r["output_propositions"] = '{"A": "it rains", "B": "the match is cancelled"}'
            r["output_expression"] = "¬A ∨ B"
        elif r["id"] == "E06":
            r["output_propositions"] = '{"P": "the alarm rings", "Q": "smoke is detected"}'
            r["output_expression"] = "P → Q"
        elif r["id"] == "L01":
            r["output_english"] = "The door is open."
            r["manual_correct"] = "n"
            r["notes"] = "missed negation"

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    assert check_completion(csv_path, tools=("Gemini",)) == {"Gemini": 3}

    summary, incorrect = score_tool_comparison(csv_path, tools=("Gemini",))
    assert summary[0]["total_recorded"] == 3
    assert summary[0]["e2l_correct"] == 1
    assert summary[0]["e2l_total"] == 2
    assert summary[0]["l2e_correct"] == 0
    assert summary[0]["l2e_total"] == 1
    assert summary[0]["reversed_implication"] == 1
    assert len(incorrect) == 2

    s_path, e_path = export_comparison_results(
        summary,
        incorrect,
        tmp_path / "summary.csv",
        tmp_path / "errors.csv",
    )
    assert s_path.is_file() and e_path.is_file()
