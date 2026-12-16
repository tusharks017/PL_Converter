# 5-Minute Demo Script & Viva Preparation

## 5-Minute Live Demo Plan

### 0:00 – 0:45 · Problem & Project Overview
- State the goal: bidirectional **English ↔ Propositional Logic** converter with truth-table verification and evaluation against AI tools.
- Show the clean modular layout:
  - `src/logic.py`: tokenizer, recursive-descent parser, AST, truth tables, equivalence (no `eval`).
  - `src/rules.py`: deterministic rule-based English → Logic converter (`"unsupported"` fallback).
  - `src/llm.py`: Gemini API JSON converter with parser validation and retry-once.
  - `src/logic_to_english.py`: offline AST template walker + Gemini natural-language converter.
  - `src/eval.py`: symbol alignment by meaning, equivalence checking, error classification, CSV export.
  - `src/app.py`: two-tab Streamlit interface.

### 0:45 – 2:00 · Live Streamlit Demo: English → Logic
Run:
```bash
.venv/bin/streamlit run src/app.py
```
1. **Rule-based tab test (`only if` / `unless`):**
   - Enter: `We will go hiking unless it rains.`
   - Show output: `¬Q → P` (`P: we will go hiking`, `Q: it rains`), operators `¬, →`, and 4-row truth table.
2. **Unsupported fallback demo:**
   - Enter: `Every student passed the exam.` (or `It rains and it is cold or it is windy.`)
   - Show that `Rule-based` safely returns `"unsupported"` instead of guessing, then switch to `Gemini` to show LLM handling.

### 2:00 – 3:15 · Live Streamlit Demo: Logic → English & Precedence
1. Switch to the **Logic → English** tab.
2. Enter `(P ∨ Q) ∧ R` (or `P -> Q -> R`), fill symbol meanings, and toggle between **Rule-based (Template)** and **Gemini** to compare unambiguous AST wording vs. natural English.
3. Enter invalid syntax `P ∧` to demonstrate friendly `LogicSyntaxError` handling.

### 3:15 – 4:15 · Equivalence, Evaluation & CSV Results
Run in terminal:
```bash
.venv/bin/pytest -q
```
- Highlight that Phase 7 compares truth tables (`equivalent`), not raw strings: `P → Q` matches `¬P ∨ Q`, and `P ∧ Q → R` matches `(P ∧ Q) → R`, while `P → Q` does **not** match `Q → P`.
- Show `report/method_accuracy.csv` (`rule_based`: 100.00%, `gemini` API: 100.00%) and `report/tool_comparison_summary.csv` (Gemini 100.00%, Claude 100.00%, ChatGPT 97.50% with `E08` `missed negation`).

### 4:15 – 5:00 · Wrap-up & Key Takeaway
- Summarize trade-offs: rule-based is offline and deterministic, template Logic → English guarantees unambiguous brackets, and Gemini handles natural/elliptical English once paired with strict parser validation.

---

## Likely Viva Questions & Answers

1. **Why did you write a recursive-descent parser instead of using Python `eval()`?**
   - `eval()` executes arbitrary Python code (security risk) and does not enforce propositional logic precedence (`¬ > ∧ > ∨ > → > ↔`) or right-associativity of `→`. Recursive descent builds an explicit AST (`Var`, `Not`, `Binary`) that we can evaluate safely, format back into canonical Unicode, and walk for Logic → English templates.

2. **How do you enforce operator precedence and right-associativity of `→`?**
   - Each precedence level is its own parser method from lowest to highest (`_parse_iff` → `_parse_imp` → `_parse_or` → `_parse_and` → `_parse_not` → `_parse_atom`). Because `_parse_imp` calls `_parse_imp()` on the right-hand side instead of looping, `P → Q → R` parses as `P → (Q → R)`.

3. **What is the difference between `"A if B"`, `"A only if B"`, and `"A unless B"`?**
   - `"A if B"` means `B` is sufficient for `A`: `B → A`.
   - `"A only if B"` means `B` is necessary for `A`: `A → B`.
   - `"A unless B"` means if `B` does not happen then `A` happens: `¬B → A`.

4. **How is `"or"` handled in your system?**
   - Inclusive disjunction (`∨`) by default. It only translates to exclusive OR `(P ∨ Q) ∧ ¬(P ∧ Q)` when the sentence explicitly says `"either ... or ..., but not both"`.

5. **Why does Phase 7 evaluate expressions using `equivalent()` instead of string matching?**
   - Different tools/methods may assign different letters (`A, B` vs `P, Q`), include or omit redundant parentheses (`(P ∧ Q) → R` vs `P ∧ Q → R`), or output an equivalent form (`¬P ∨ Q` vs `P → Q`). Aligning proposition symbols by meaning and comparing all $2^n$ truth-table rows tests true logical equivalence.

6. **How do you ensure Gemini doesn't return broken syntax or markdown noise?**
   - We request `response_mime_type="application/json"`, validate the JSON schema against `ConversionResult`, run `src.logic.parse()` on the expression, verify all variables exist in `propositions`, and automatically retry once with the error message if validation fails.

7. **What error did you observe in the 3-tool comparison?**
   - On `E08` (`"The program compiles only if there are no syntax errors."`), ChatGPT defined `Q = "There are no syntax errors"` and output `P → Q` instead of keeping `Q` positive and outputting `P → ¬Q`, which Phase 7 labeled as `missed negation`.
