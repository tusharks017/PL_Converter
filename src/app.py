"""Phase 9: Streamlit interface for English <-> Propositional Logic conversion."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

from src.llm import GeminiError, english_to_logic_gemini
from src.logic import LogicSyntaxError, format_expr, get_operators, get_variables, parse, truth_table
from src.logic_to_english import logic_to_english_gemini, logic_to_english_template
from src.rules import english_to_logic


def _render_result_details(expression: str, propositions: dict[str, str]) -> None:
    """Display canonical expression, operators used, atomic propositions, and truth table."""
    st.markdown("**Expression**")
    st.code(expression, language=None)

    ops = get_operators(expression)
    st.markdown("**Operators used**")
    st.write(", ".join(ops) if ops else "None (atomic proposition)")

    st.markdown("**Atomic propositions**")
    if propositions:
        prop_rows = [{"Symbol": sym, "Meaning": meaning} for sym, meaning in propositions.items()]
        st.table(prop_rows)
    else:
        st.info("No atomic propositions.")

    st.markdown("**Truth table**")
    table_rows = truth_table(expression)
    formatted_rows = [
        {k: ("T" if v else "F") for k, v in row.items()}
        for row in table_rows
    ]
    st.dataframe(formatted_rows, use_container_width=True, hide_index=True)


def _render_english_to_logic_tab() -> None:
    st.subheader("English → Propositional Logic")
    method = st.radio(
        "Conversion method",
        options=["Rule-based", "Gemini"],
        horizontal=True,
        key="e2l_method",
    )
    sentence = st.text_input(
        "Enter an English statement",
        value="If it rains, then the match is cancelled.",
        key="e2l_input",
    )

    if st.button("Convert to Logic", key="e2l_submit", type="primary"):
        if not sentence.strip():
            st.error("Please enter an English sentence.")
            return

        if method == "Rule-based":
            res = english_to_logic(sentence)
            if res["expression"] == "unsupported":
                st.warning(
                    "This sentence is unsupported by the deterministic rule-based parser "
                    "(for example, ambiguous grouping or non-propositional phrasing). "
                    "Try switching to the Gemini method."
                )
                return
            _render_result_details(res["expression"], res["propositions"])
        else:
            try:
                res = english_to_logic_gemini(sentence)
            except (GeminiError, ValueError) as exc:
                st.error(f"Could not convert with Gemini: {exc}")
                return
            _render_result_details(res["expression"], res["propositions"])


def _render_logic_to_english_tab() -> None:
    st.subheader("Propositional Logic → English")
    method = st.radio(
        "Conversion method",
        options=["Rule-based (Template)", "Gemini"],
        horizontal=True,
        key="l2e_method",
    )
    expr_input = st.text_input(
        "Enter a propositional logic expression (supports ¬ ∧ ∨ → ↔ and ~ & | -> <->)",
        value="(P ∧ Q) → R",
        key="l2e_expr",
    )

    variables: list[str] = []
    canonical_expr = ""
    if expr_input.strip():
        try:
            node = parse(expr_input)
            variables = get_variables(node)
            canonical_expr = format_expr(node)
        except LogicSyntaxError as exc:
            st.error(f"Invalid expression: {exc}")

    propositions: dict[str, str] = {}
    if variables:
        st.markdown("**Meaning of each symbol**")
        cols = st.columns(min(len(variables), 3))
        for idx, sym in enumerate(variables):
            with cols[idx % len(cols)]:
                propositions[sym] = st.text_input(
                    f"Meaning of {sym}",
                    value=f"proposition {sym}",
                    key=f"l2e_prop_{sym}",
                )

    if st.button("Convert to English", key="l2e_submit", type="primary"):
        if not expr_input.strip():
            st.error("Please enter a propositional logic expression.")
            return
        if not canonical_expr:
            return

        try:
            if method == "Rule-based (Template)":
                res = logic_to_english_template(expr_input, propositions)
            else:
                res = logic_to_english_gemini(expr_input, propositions)
        except (LogicSyntaxError, GeminiError, ValueError) as exc:
            st.error(f"Could not convert expression: {exc}")
            return

        st.markdown("**English sentence**")
        st.success(res["english"])
        _render_result_details(res["expression"], res["propositions"])


def main() -> None:
    st.set_page_config(page_title="English ↔ Propositional Logic Converter", layout="centered")
    st.title("English ↔ Propositional Logic Converter")
    st.caption(
        "Operators: ¬ (~), ∧ (&), ∨ (|), → (->), ↔ (<->) · Precedence: ¬ > ∧ > ∨ > → > ↔"
    )

    tab_e2l, tab_l2e = st.tabs(["English → Logic", "Logic → English"])
    with tab_e2l:
        _render_english_to_logic_tab()
    with tab_l2e:
        _render_logic_to_english_tab()


if __name__ == "__main__":
    main()
