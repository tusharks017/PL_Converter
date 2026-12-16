"""Tests for Phase 6: Logic -> English (template and Gemini)."""

import csv
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.llm import GeminiError
from src.logic import LogicSyntaxError
from src.logic_to_english import logic_to_english_gemini, logic_to_english_template
from src.result import validate_result


class _FakeModels:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(text=item)


class _FakeClient:
    def __init__(self, responses):
        self.models = _FakeModels(responses)


class TestTemplateLogicToEnglish:
    def test_all_five_operators(self):
        props = {"P": "it rains", "Q": "the ground gets wet"}
        assert logic_to_english_template("¬P", {"P": "it rains"})["english"] == (
            "It is not the case that it rains."
        )
        assert logic_to_english_template("P ∧ Q", props)["english"] == (
            "It rains and the ground gets wet."
        )
        assert logic_to_english_template("P ∨ Q", props)["english"] == (
            "It rains or the ground gets wet."
        )
        assert logic_to_english_template("P → Q", props)["english"] == (
            "If it rains, then the ground gets wet."
        )
        assert logic_to_english_template("P ↔ Q", props)["english"] == (
            "It rains if and only if the ground gets wet."
        )

    def test_ascii_aliases_work(self):
        res = logic_to_english_template("~P -> Q", {"P": "it rains", "Q": "we stay inside"})
        ok, err = validate_result(res)
        assert ok, err
        assert res["expression"] == "¬P → Q"
        assert res["method"] == "template"
        assert res["english"] == "If it is not the case that it rains, then we stay inside."

    def test_nested_and_or_brackets_are_unambiguous(self):
        props = {"P": "A", "Q": "B", "R": "C"}
        e1 = logic_to_english_template("P ∨ (Q ∧ R)", props)["english"]
        e2 = logic_to_english_template("(P ∨ Q) ∧ R", props)["english"]
        assert e1 != e2
        assert e1 == "Either A or both B and C."
        assert e2 == "Both either A or B and C."

    def test_nested_implications_are_unambiguous(self):
        props = {"P": "A", "Q": "B", "R": "C"}
        e1 = logic_to_english_template("P → (Q → R)", props)["english"]
        e2 = logic_to_english_template("(P → Q) → R", props)["english"]
        assert e1 != e2
        assert e1 == "If A, then if B, then C."
        assert e2 == "If it is the case that if A, then B, then C."

    def test_negated_compound_vs_conjunction_of_negations(self):
        props = {"P": "the printer has paper", "Q": "the printer has ink"}
        e1 = logic_to_english_template("¬(P ∧ Q)", props)["english"]
        e2 = logic_to_english_template("¬P ∧ ¬Q", props)["english"]
        assert e1 != e2
        assert e1 == (
            "It is not the case that both the printer has paper and the printer has ink."
        )
        assert e2 == (
            "It is not the case that the printer has paper and "
            "it is not the case that the printer has ink."
        )

    def test_all_logic_dataset_rows_convert_cleanly(self):
        root = Path(__file__).resolve().parent.parent
        with open(root / "data" / "logic.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 20
        for row in rows:
            props = json.loads(row["propositions"])
            res = logic_to_english_template(row["expression"], props)
            ok, err = validate_result(res)
            assert ok, err
            assert res["english"].endswith(".")
            assert res["method"] == "template"

    def test_missing_proposition_meaning_raises(self):
        with pytest.raises(ValueError, match="Missing or empty"):
            logic_to_english_template("P ∧ Q", {"P": "it rains"})

    def test_invalid_expression_raises(self):
        with pytest.raises(LogicSyntaxError):
            logic_to_english_template("P ∧", {"P": "it rains"})


class TestGeminiLogicToEnglish:
    def test_valid_gemini_response(self):
        payload = json.dumps(
            {
                "english": "If it rains, then the match is cancelled.",
                "propositions": {"P": "it rains", "Q": "the match is cancelled"},
                "expression": "P → Q",
                "method": "gemini",
            }
        )
        client = _FakeClient([payload])
        res = logic_to_english_gemini(
            "P -> Q",
            {"P": "it rains", "Q": "the match is cancelled"},
            client=client,
            model="gemini-3.5-flash-lite",
        )
        ok, err = validate_result(res)
        assert ok, err
        assert res["expression"] == "P → Q"
        assert res["method"] == "gemini"
        assert res["english"] == "If it rains, then the match is cancelled."

    def test_retries_once_on_invalid_json(self):
        good = json.dumps({"english": "The door is not open."})
        client = _FakeClient(["not json", good])
        res = logic_to_english_gemini(
            "¬P",
            {"P": "the door is open"},
            client=client,
            model="gemini-3.5-flash-lite",
        )
        assert res["english"] == "The door is not open."
        assert len(client.models.calls) == 2

    def test_raises_after_second_failure(self):
        client = _FakeClient(["{}", "{}"])
        with pytest.raises(GeminiError, match="after retry"):
            logic_to_english_gemini(
                "¬P",
                {"P": "the door is open"},
                client=client,
                model="gemini-3.5-flash-lite",
            )
