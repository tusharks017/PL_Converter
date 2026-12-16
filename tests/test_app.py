"""Tests for Phase 9: Streamlit interface (both directions and error handling)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "src" / "app.py")


def test_app_renders_both_tabs_and_english_to_logic_rule_based():
    at = AppTest.from_file(APP_PATH, default_timeout=10).run()
    assert not at.exception
    assert len(at.tabs) == 2

    # Convert default English -> Logic sentence using Rule-based.
    at.button(key="e2l_submit").click().run()
    assert not at.exception
    assert any("P → Q" in code.value for code in at.code)


def test_app_english_to_logic_unsupported_shows_friendly_warning():
    at = AppTest.from_file(APP_PATH, default_timeout=10).run()
    at.text_input(key="e2l_input").set_value("All students passed the exam.").run()
    at.button(key="e2l_submit").click().run()
    assert not at.exception
    assert len(at.warning) >= 1
    assert "unsupported" in at.warning[0].value.lower()


def test_app_logic_to_english_template_and_invalid_expr_error():
    at = AppTest.from_file(APP_PATH, default_timeout=10).run()
    at.button(key="l2e_submit").click().run()
    assert not at.exception
    assert len(at.success) >= 1
    assert "if both proposition p and proposition q, then proposition r." in at.success[0].value.lower()

    # Invalid expression shows friendly error.
    at.text_input(key="l2e_expr").set_value("P ∧").run()
    assert not at.exception
    assert len(at.error) >= 1
    assert "invalid expression" in at.error[0].value.lower()
