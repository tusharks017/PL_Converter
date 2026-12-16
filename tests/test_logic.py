"""Tests for Phase 3: tokenizer, recursive-descent parser, truth tables, equivalence."""

import ast
import csv
from pathlib import Path

import pytest

from src.logic import (
    Binary,
    LogicSyntaxError,
    Not,
    Var,
    equivalent,
    evaluate,
    format_expr,
    get_operators,
    get_variables,
    parse,
    tokenize,
    truth_table,
)


class TestTokenizerAndAliases:
    def test_unicode_tokens(self):
        tokens = tokenize("¬P ∧ (Q ∨ R) → S ↔ T")
        assert [(t.kind, t.value) for t in tokens] == [
            ("OP", "¬"),
            ("VAR", "P"),
            ("OP", "∧"),
            ("LPAREN", "("),
            ("VAR", "Q"),
            ("OP", "∨"),
            ("VAR", "R"),
            ("RPAREN", ")"),
            ("OP", "→"),
            ("VAR", "S"),
            ("OP", "↔"),
            ("VAR", "T"),
        ]

    def test_ascii_aliases_normalized_to_canonical(self):
        tokens = tokenize("~P & (Q | R) -> S <-> T")
        assert [(t.kind, t.value) for t in tokens] == [
            ("OP", "¬"),
            ("VAR", "P"),
            ("OP", "∧"),
            ("LPAREN", "("),
            ("VAR", "Q"),
            ("OP", "∨"),
            ("VAR", "R"),
            ("RPAREN", ")"),
            ("OP", "→"),
            ("VAR", "S"),
            ("OP", "↔"),
            ("VAR", "T"),
        ]

    def test_multi_char_and_numbered_variables(self):
        tree = parse("P1 ∧ P2")
        assert tree == Binary("∧", Var("P1"), Var("P2"))


class TestPrecedenceAndBrackets:
    def test_not_binds_tighter_than_and(self):
        assert parse("¬P ∧ Q") == Binary("∧", Not(Var("P")), Var("Q"))
        assert parse("P ∧ ¬Q") == Binary("∧", Var("P"), Not(Var("Q")))

    def test_double_negation(self):
        assert parse("¬¬P") == Not(Not(Var("P")))

    def test_and_binds_tighter_than_or(self):
        assert parse("P ∨ Q ∧ R") == Binary("∨", Var("P"), Binary("∧", Var("Q"), Var("R")))
        assert parse("P ∧ Q ∨ R") == Binary("∨", Binary("∧", Var("P"), Var("Q")), Var("R"))

    def test_or_binds_tighter_than_implies(self):
        assert parse("P ∨ Q → R") == Binary("→", Binary("∨", Var("P"), Var("Q")), Var("R"))
        assert parse("P → Q ∨ R") == Binary("→", Var("P"), Binary("∨", Var("Q"), Var("R")))

    def test_implies_binds_tighter_than_iff(self):
        assert parse("P → Q ↔ R") == Binary("↔", Binary("→", Var("P"), Var("Q")), Var("R"))
        assert parse("P ↔ Q → R") == Binary("↔", Var("P"), Binary("→", Var("Q"), Var("R")))

    def test_implies_is_right_associative(self):
        assert parse("P → Q → R") == Binary("→", Var("P"), Binary("→", Var("Q"), Var("R")))
        assert equivalent("P → Q → R", "P → (Q → R)")
        assert not equivalent("P → Q → R", "(P → Q) → R")

    def test_brackets_override_precedence(self):
        assert parse("(P ∨ Q) ∧ R") == Binary("∧", Binary("∨", Var("P"), Var("Q")), Var("R"))
        assert parse("¬(P ∧ Q)") == Not(Binary("∧", Var("P"), Var("Q")))
        assert parse("((P))") == Var("P")
        assert not equivalent("P ∨ Q ∧ R", "(P ∨ Q) ∧ R")

    def test_format_expr_roundtrip(self):
        for expr in ["¬P", "¬(P ∧ Q)", "(P ∨ Q) ∧ R", "(P → Q) → R", "P → Q → R"]:
            assert equivalent(expr, format_expr(parse(expr)))


class TestInvalidInput:
    @pytest.mark.parametrize(
        "bad_expr",
        [
            "",
            "   ",
            "()",
            "(P ∧ Q",
            "P ∧ Q)",
            ")(",
            "¬",
            "∧",
            "P ∧",
            "∧ Q",
            "P →",
            "→ Q",
            "P ∧ ∨ Q",
            "P → ↔ Q",
            "P Q",
            "(P)(Q)",
            "P (Q)",
            "P ¬Q",
            "P + Q",
            "P - Q",
            "P > Q",
            "P <- Q",
            "[P ∧ Q]",
            "P and Q",
            "P AND Q",
            "if it rains",
        ],
    )
    def test_invalid_expressions_raise_clear_error(self, bad_expr):
        with pytest.raises(LogicSyntaxError) as exc_info:
            parse(bad_expr)
        assert str(exc_info.value).strip() != ""

    def test_evaluate_missing_variable_raises(self):
        with pytest.raises(ValueError):
            evaluate("P ∧ Q", {"P": True})


class TestTruthTablesAndEvaluation:
    def test_single_var_negation_table(self):
        rows = truth_table("¬P")
        assert rows == [
            {"P": True, "result": False},
            {"P": False, "result": True},
        ]

    @pytest.mark.parametrize(
        ("expr", "expected_results"),
        [
            ("P ∧ Q", [True, False, False, False]),
            ("P ∨ Q", [True, True, True, False]),
            ("P → Q", [True, False, True, True]),
            ("P ↔ Q", [True, False, False, True]),
            ("(P ∨ Q) ∧ ¬(P ∧ Q)", [False, True, True, False]),
        ],
    )
    def test_binary_operator_truth_tables(self, expr, expected_results):
        rows = truth_table(expr)
        assert [(r["P"], r["Q"]) for r in rows] == [
            (True, True),
            (True, False),
            (False, True),
            (False, False),
        ]
        assert [r["result"] for r in rows] == expected_results

    def test_three_variable_table_has_8_rows(self):
        rows = truth_table("(P ∧ Q) → R")
        assert len(rows) == 8
        assert get_variables("(P ∧ Q) → R") == ["P", "Q", "R"]

    def test_get_operators(self):
        assert get_operators("P") == []
        assert get_operators("~P & (Q -> R)") == ["¬", "∧", "→"]


class TestKnownEquivalences:
    @pytest.mark.parametrize(
        ("expr_a", "expr_b"),
        [
            ("P → Q", "¬P ∨ Q"),
            ("P → Q", "¬Q → ¬P"),
            ("¬¬P", "P"),
            ("¬(P ∧ Q)", "¬P ∨ ¬Q"),
            ("¬(P ∨ Q)", "¬P ∧ ¬Q"),
            ("P ↔ Q", "(P → Q) ∧ (Q → P)"),
            ("P ∧ (Q ∨ R)", "(P ∧ Q) ∨ (P ∧ R)"),
            ("P ∨ (Q ∧ R)", "(P ∨ Q) ∧ (P ∨ R)"),
            ("(P ∨ Q) ∧ ¬(P ∧ Q)", "(P ∧ ¬Q) ∨ (¬P ∧ Q)"),
            ("~P | Q", "P -> Q"),
            ("P", "P ∧ (Q ∨ ¬Q)"),
        ],
    )
    def test_equivalent_pairs(self, expr_a, expr_b):
        assert equivalent(expr_a, expr_b)

    @pytest.mark.parametrize(
        ("expr_a", "expr_b"),
        [
            ("P → Q", "Q → P"),
            ("P ∧ Q", "P ∨ Q"),
            ("P → Q", "P ↔ Q"),
            ("¬(P ∧ Q)", "¬P ∧ ¬Q"),
            ("P ∨ Q", "(P ∨ Q) ∧ ¬(P ∧ Q)"),
        ],
    )
    def test_non_equivalent_pairs(self, expr_a, expr_b):
        assert not equivalent(expr_a, expr_b)


class TestDatasetAndSafetyChecks:
    def test_all_dataset_expressions_parse(self):
        root = Path(__file__).resolve().parent.parent
        for filename, col in [("english.csv", "expected_expression"), ("logic.csv", "expression")]:
            with open(root / "data" / filename, newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    node = parse(row[col])
                    assert get_variables(node)

    def test_logic_module_does_not_use_eval_or_exec(self):
        logic_path = Path(__file__).resolve().parent.parent / "src" / "logic.py"
        tree = ast.parse(logic_path.read_text(encoding="utf-8"))
        called_names = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert "eval" not in called_names
        assert "exec" not in called_names
