"""Tests for Phase 4: rule-based English -> Propositional Logic converter."""

import pytest

from src.logic import equivalent, get_variables, parse
from src.result import validate_result
from src.rules import english_to_logic


def _assert_valid_conversion(sentence: str, expected_expr: str) -> dict:
    res = english_to_logic(sentence)
    ok, err = validate_result(res)
    assert ok, err
    assert res["english"] == sentence
    assert res["method"] == "rule_based"
    assert res["expression"] != "unsupported"
    # Must be parseable by the Phase 3 parser.
    node = parse(res["expression"])
    assert set(get_variables(node)) == set(res["propositions"].keys())
    assert equivalent(res["expression"], expected_expr)
    return res


class TestSimpleSentences:
    def test_negation(self):
        res = _assert_valid_conversion("The server is not running.", "¬P")
        assert res["propositions"] == {"P": "the server is running"}

    def test_conjunction(self):
        res = _assert_valid_conversion(
            "It is raining and the wind is blowing.",
            "P ∧ Q",
        )
        assert res["propositions"] == {"P": "it is raining", "Q": "the wind is blowing"}

    def test_inclusive_disjunction(self):
        res = _assert_valid_conversion(
            "The train is late or the bus is cancelled.",
            "P ∨ Q",
        )
        assert res["propositions"] == {"P": "the train is late", "Q": "the bus is cancelled"}

    def test_if_then_implication(self):
        res = _assert_valid_conversion(
            "If it rains, then the match is cancelled.",
            "P → Q",
        )
        assert res["propositions"] == {"P": "it rains", "Q": "the match is cancelled"}

    def test_a_if_b_reverses_implication(self):
        res = _assert_valid_conversion(
            "The alarm rings if smoke is detected.",
            "Q → P",
        )
        assert res["propositions"] == {"P": "the alarm rings", "Q": "smoke is detected"}
        assert not equivalent(res["expression"], "P → Q")

    def test_a_only_if_b(self):
        res = _assert_valid_conversion(
            "You can enter the lab only if you have a badge.",
            "P → Q",
        )
        assert res["propositions"] == {"P": "you can enter the lab", "Q": "you have a badge"}
        assert not equivalent(res["expression"], "Q → P")

    def test_a_unless_b(self):
        res = _assert_valid_conversion(
            "We will go hiking unless it rains.",
            "¬Q → P",
        )
        assert res["propositions"] == {"P": "we will go hiking", "Q": "it rains"}

    def test_leading_unless(self):
        res = _assert_valid_conversion(
            "Unless it rains, we will go hiking.",
            "¬P → Q",
        )
        assert res["propositions"] == {"P": "it rains", "Q": "we will go hiking"}

    def test_neither_nor(self):
        res = _assert_valid_conversion(
            "Neither John passed the exam nor Mary attended the class.",
            "¬P ∧ ¬Q",
        )
        assert res["propositions"] == {
            "P": "John passed the exam",
            "Q": "Mary attended the class",
        }

    def test_biconditional(self):
        res = _assert_valid_conversion(
            "The backup starts if and only if it is midnight.",
            "P ↔ Q",
        )
        assert res["propositions"] == {"P": "the backup starts", "Q": "it is midnight"}


class TestTwoOperatorAndNestedSentences:
    def test_only_if_with_negation(self):
        res = _assert_valid_conversion(
            "The program compiles only if there are no syntax errors.",
            "P → ¬Q",
        )
        assert res["propositions"] == {
            "P": "the program compiles",
            "Q": "there are syntax errors",
        }

    def test_exclusive_or_but_not_both(self):
        res = _assert_valid_conversion(
            "Either the door is locked or the alarm is off, but not both.",
            "(P ∨ Q) ∧ ¬(P ∧ Q)",
        )
        assert res["propositions"] == {"P": "the door is locked", "Q": "the alarm is off"}

    def test_it_is_not_the_case_that_both(self):
        res = _assert_valid_conversion(
            "It is not the case that both the file is saved and the disk is full.",
            "¬(P ∧ Q)",
        )
        assert res["propositions"] == {"P": "the file is saved", "Q": "the disk is full"}

    def test_if_conjunction_then(self):
        res = _assert_valid_conversion(
            "If it rains and the wind blows, then the match is cancelled.",
            "(P ∧ Q) → R",
        )
        assert len(res["propositions"]) == 3

    def test_if_disjunction_then(self):
        res = _assert_valid_conversion(
            "If the network is down or the password is wrong, then login fails.",
            "(P ∨ Q) → R",
        )
        assert res["propositions"] == {
            "P": "the network is down",
            "Q": "the password is wrong",
            "R": "login fails",
        }

    def test_if_negated_antecedent_then(self):
        res = _assert_valid_conversion(
            "If you do not submit the form, then your request is ignored.",
            "¬P → Q",
        )
        assert res["propositions"] == {
            "P": "you submit the form",
            "Q": "your request is ignored",
        }

    def test_biconditional_with_conjunction_and_negation(self):
        res = _assert_valid_conversion(
            "The system alerts you if and only if the temperature is high and the fan is not running.",
            "P ↔ (Q ∧ ¬R)",
        )
        assert res["propositions"] == {
            "P": "the system alerts you",
            "Q": "the temperature is high",
            "R": "the fan is running",
        }

    def test_nested_implications(self):
        res = _assert_valid_conversion(
            "If it rains, then if you do not take an umbrella, you will get wet.",
            "P → (¬Q → R)",
        )
        assert res["propositions"] == {
            "P": "it rains",
            "Q": "you take an umbrella",
            "R": "you will get wet",
        }

    def test_repeated_proposition_reuses_same_symbol(self):
        res = _assert_valid_conversion("If it rains, then it rains.", "P → P")
        assert res["propositions"] == {"P": "it rains"}

    def test_negated_implication_prefix(self):
        res = _assert_valid_conversion(
            "It is not the case that if it rains, then we stay home.",
            "¬(P → Q)",
        )
        assert res["propositions"] == {"P": "it rains", "Q": "we stay home"}

    def test_either_or_comma_and_grouping(self):
        res = _assert_valid_conversion(
            "Either you pay by card or you pay by cash, and you get a receipt.",
            "(P ∨ Q) ∧ R",
        )
        assert res["propositions"] == {
            "P": "you pay by card",
            "Q": "you pay by cash",
            "R": "you get a receipt",
        }


class TestQuantifierAndGeneralStatements:
    @pytest.mark.parametrize(
        "sentence",
        [
            "some students are lazy",
            "All students passed the exam.",
            "Every dog barks.",
            "The ground is wet because it rained.",
        ],
    )
    def test_general_statements_convert_as_propositions(self, sentence):
        res = _assert_valid_conversion(sentence, "P")
        assert len(res["propositions"]) == 1


class TestUnsupportedCases:
    @pytest.mark.parametrize(
        "sentence",
        [
            "",
            "   ",
            "Is the server running?",
            "The server crashes and the lights flicker or the alarm rings.",
            "If it rains we stay inside.",
            "Unless it rains we stay inside.",
            "Neither the lights are on.",
            "The lights nor the heater is on.",
        ],
    )
    def test_returns_unsupported_instead_of_guessing(self, sentence):
        res = english_to_logic(sentence)
        ok, err = validate_result(res)
        assert ok, err
        assert res["english"] == sentence
        assert res["expression"] == "unsupported"
        assert res["propositions"] == {}
        assert res["method"] == "rule_based"
