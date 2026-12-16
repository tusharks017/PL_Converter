"""Tests for Phase 10: ambiguous/invalid sentences, report CSV consistency, and deliverables."""

import csv
import re
from pathlib import Path

import pytest

from src.logic import LogicSyntaxError, parse
from src.rules import english_to_logic

ROOT = Path(__file__).resolve().parent.parent


class TestAmbiguousAndInvalidSentences:
    @pytest.mark.parametrize(
        "sentence",
        [
            "",
            "   ",
            "What time is the meeting?",
            "Every student in the class passed.",
            "Some programmers drink coffee.",
            "All servers are online.",
            "The server stopped because the power failed.",
            "The alarm rings while the door is open.",
            "It might rain tomorrow.",
            "It is raining and the wind is blowing or the sun is shining.",
            "If it rains we cancel the match.",
            "Unless the fog clears the flight is delayed.",
            "Neither the lights are on.",
            "Either the switch is on.",
        ],
    )
    def test_ambiguous_or_unsupported_english_returns_unsupported(self, sentence):
        res = english_to_logic(sentence)
        assert res["expression"] == "unsupported"
        assert res["propositions"] == {}

    @pytest.mark.parametrize(
        "expr",
        [
            "",
            "P -> -> Q",
            "() -> Q",
            "P & | Q",
            "P ->",
            "123",
            "P iff Q",
            "¬",
        ],
    )
    def test_invalid_logic_expressions_raise_syntax_error(self, expr):
        with pytest.raises(LogicSyntaxError):
            parse(expr)


class TestDeliverablesAndCsvConsistency:
    def test_required_report_and_readme_files_exist(self):
        assert (ROOT / "README.md").is_file()
        assert (ROOT / "report" / "report.md").is_file()
        assert (ROOT / "report" / "demo_script.md").is_file()
        assert (ROOT / "report" / "method_accuracy.csv").is_file()
        assert (ROOT / "report" / "method_details.csv").is_file()
        assert (ROOT / "report" / "tool_comparison_summary.csv").is_file()
        assert (ROOT / "report" / "tool_comparison_errors.csv").is_file()

    def test_readme_contains_setup_and_run_steps(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        assert "pip install -r requirements.txt" in readme
        assert "pytest" in readme
        assert "streamlit run src/app.py" in readme

    def test_report_numbers_match_csv_files(self):
        report_text = (ROOT / "report" / "report.md").read_text(encoding="utf-8")

        for section in (
            "Aim",
            "Tools Explored",
            "Method",
            "40 Conversions",
            "Comparison Table",
            "Error Analysis",
            "Conclusion",
        ):
            assert section in report_text, f"Missing report section: {section}"

        with open(ROOT / "report" / "method_accuracy.csv", newline="", encoding="utf-8") as f:
            method_rows = list(csv.DictReader(f))
        assert len(method_rows) == 2
        for row in method_rows:
            pct = f"{float(row['accuracy']) * 100:.2f}%"
            assert row["method"] in report_text
            assert f"{row['correct']} / {row['total']}" in report_text
            assert pct in report_text

        with open(
            ROOT / "report" / "tool_comparison_summary.csv",
            newline="",
            encoding="utf-8",
        ) as f:
            tool_rows = list(csv.DictReader(f))
        assert len(tool_rows) == 3
        for row in tool_rows:
            pct = f"{float(row['overall_accuracy']) * 100:.2f}%"
            assert row["tool"] in report_text
            assert f"{row['e2l_correct']} / {row['e2l_total']}" in report_text
            assert f"{row['l2e_correct']} / {row['l2e_total']}" in report_text
            assert pct in report_text

        # Every dataset ID E01..E20 and L01..L20 should appear in the 40 conversions section.
        for i in range(1, 21):
            assert re.search(rf"\bE{i:02d}\b", report_text)
            assert re.search(rf"\bL{i:02d}\b", report_text)
