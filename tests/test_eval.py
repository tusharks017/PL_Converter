"""Tests for Phase 7: Evaluation engine (alignment, equivalence, error labels, CSV)."""

import csv
from pathlib import Path

import pytest

from src.eval import (
    ERROR_LABELS,
    classify_error,
    compare_expressions,
    confirm_symbol_mapping,
    evaluate_predictions,
    export_accuracy_csv,
    export_details_csv,
    load_dataset,
    rename_expression,
    score_logic_to_english,
    suggest_symbol_mapping,
)


class TestSymbolAlignmentAndEquivalence:
    def test_suggest_symbol_mapping_aligns_swapped_names_by_meaning(self):
        pred_props = {"A": "the ground gets wet", "B": "it rains"}
        expected_props = {"P": "it rains", "Q": "the ground gets wet"}
        assert suggest_symbol_mapping(pred_props, expected_props) == {"A": "Q", "B": "P"}

    def test_rename_expression_handles_swapped_symbols_simultaneously(self):
        assert rename_expression("Q → P", {"P": "Q", "Q": "P"}) == "P → Q"
        assert rename_expression("B -> A", {"A": "Q", "B": "P"}) == "P → Q"
        assert rename_expression("P1 ∧ ¬P2", {"P1": "A", "P2": "B"}) == "A ∧ ¬B"

    def test_done_when_implication_equivalence_and_non_equivalence(self):
        # Done when: P → Q matches ¬P ∨ Q, and does not match Q → P.
        assert compare_expressions("P → Q", "¬P ∨ Q") is True
        assert compare_expressions("P → Q", "Q → P") is False

    def test_compare_expressions_after_symbol_alignment(self):
        assert compare_expressions("B → A", "P → Q", mapping={"A": "Q", "B": "P"}) is True
        assert compare_expressions("¬B ∨ A", "P → Q", mapping={"A": "Q", "B": "P"}) is True
        assert compare_expressions("A → B", "P → Q", mapping={"A": "Q", "B": "P"}) is False

    def test_confirm_symbol_mapping_accepts_or_overrides(self):
        proposed = {"A": "P", "B": "Q"}
        assert (
            confirm_symbol_mapping(
                proposed,
                {"A": "it rains", "B": "ground is wet"},
                {"P": "it rains", "Q": "ground is wet"},
                input_fn=lambda _: "y",
            )
            == proposed
        )

        responses = iter(["n", "A=Q, B=P"])
        overridden = confirm_symbol_mapping(
            proposed,
            {"A": "ground is wet", "B": "it rains"},
            {"P": "it rains", "Q": "ground is wet"},
            input_fn=lambda _: next(responses),
        )
        assert overridden == {"A": "Q", "B": "P"}


class TestErrorClassification:
    def test_equivalent_expression_has_no_error(self):
        label = classify_error(
            "¬P ∨ Q",
            "P → Q",
            {"P": "it rains", "Q": "ground is wet"},
            {"P": "it rains", "Q": "ground is wet"},
            {"P": "P", "Q": "Q"},
        )
        assert label == ""

    def test_reversed_implication_label(self):
        label = classify_error(
            "Q → P",
            "P → Q",
            {"P": "it rains", "Q": "ground is wet"},
            {"P": "it rains", "Q": "ground is wet"},
            {"P": "P", "Q": "Q"},
        )
        assert label == "reversed implication"
        assert label in ERROR_LABELS

    def test_missed_negation_label(self):
        label = classify_error(
            "Q → P",
            "¬Q → P",
            {"P": "we go hiking", "Q": "it rains"},
            {"P": "we go hiking", "Q": "it rains"},
            {"P": "P", "Q": "Q"},
        )
        assert label == "missed negation"
        assert label in ERROR_LABELS

    def test_wrong_connective_label(self):
        label = classify_error(
            "P ∧ Q",
            "P ∨ Q",
            {"P": "tea", "Q": "coffee"},
            {"P": "tea", "Q": "coffee"},
            {"P": "P", "Q": "Q"},
        )
        assert label == "wrong connective"
        assert label in ERROR_LABELS

    def test_bad_atomic_split_label(self):
        label = classify_error(
            "P",
            "P ∧ Q",
            {"P": "it rains and wind blows"},
            {"P": "it rains", "Q": "wind blows"},
            {"P": "P"},
        )
        assert label == "bad atomic split"
        assert label in ERROR_LABELS

    def test_unsupported_label(self):
        label = classify_error(
            "unsupported",
            "P ∧ Q",
            {},
            {"P": "it rains", "Q": "wind blows"},
            {},
        )
        assert label == "unsupported"


class TestEvaluationAndExports:
    def test_load_dataset_parses_propositions_json(self):
        root = Path(__file__).resolve().parent.parent
        rows = load_dataset(root / "data" / "english.csv")
        assert len(rows) == 20
        assert isinstance(rows[0]["propositions"], dict)

    def test_score_logic_to_english_by_hand(self):
        items = [
            {"id": "L01", "expression": "¬P", "english": "The door is not open."},
            {"id": "L02", "expression": "P ∧ Q", "english": "Wrong meaning."},
        ]
        answers = iter(["y", "n"])
        scored = score_logic_to_english(items, input_fn=lambda _: next(answers))
        assert [r["correct"] for r in scored] == [True, False]

    def test_evaluate_predictions_and_export_csvs(self, tmp_path):
        dataset = [
            {
                "id": "E01",
                "english": "The server is not running.",
                "propositions": {"P": "the server is running"},
                "expected_expression": "¬P",
            },
            {
                "id": "E02",
                "english": "If it rains, then the match is cancelled.",
                "propositions": {"P": "it rains", "Q": "the match is cancelled"},
                "expected_expression": "P → Q",
            },
        ]
        rule_preds = [
            {
                "english": "The server is not running.",
                "propositions": {"P": "the server is running"},
                "expression": "¬P",
                "method": "rule_based",
            },
            {
                "english": "If it rains, then the match is cancelled.",
                "propositions": {"P": "it rains", "Q": "the match is cancelled"},
                "expression": "Q → P",
                "method": "rule_based",
            },
        ]
        gemini_preds = [
            {
                "english": "The server is not running.",
                "propositions": {"P": "the server is running"},
                "expression": "¬P",
                "method": "gemini",
            },
            {
                "english": "If it rains, then the match is cancelled.",
                "propositions": {"A": "it rains", "B": "the match is cancelled"},
                "expression": "¬A ∨ B",
                "method": "gemini",
            },
        ]

        rule_summary, rule_details = evaluate_predictions(dataset, rule_preds, method="rule_based")
        gem_summary, gem_details = evaluate_predictions(dataset, gemini_preds, method="gemini")

        assert rule_summary["correct"] == 1
        assert rule_summary["total"] == 2
        assert rule_summary["accuracy"] == pytest.approx(0.5)
        assert rule_details[1]["error_label"] == "reversed implication"

        assert gem_summary["correct"] == 2
        assert gem_summary["accuracy"] == pytest.approx(1.0)
        assert gem_details[1]["error_label"] == ""

        acc_csv = tmp_path / "accuracy.csv"
        export_accuracy_csv([rule_summary, gem_summary], acc_csv)
        with open(acc_csv, newline="", encoding="utf-8") as f:
            acc_rows = list(csv.DictReader(f))
        assert [(r["method"], r["accuracy"]) for r in acc_rows] == [
            ("rule_based", "0.5000"),
            ("gemini", "1.0000"),
        ]

        details_csv = tmp_path / "details.csv"
        export_details_csv(rule_details + gem_details, details_csv)
        with open(details_csv, newline="", encoding="utf-8") as f:
            det_rows = list(csv.DictReader(f))
        assert len(det_rows) == 4
        assert det_rows[1]["error_label"] == "reversed implication"

