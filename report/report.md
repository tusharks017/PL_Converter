# Assignment 19 Report: English ↔ Propositional Logic Converter

**Batch 13** · Automated & Manual Evaluation Report

---

## 1. Aim

Design and implement a bidirectional **English ↔ Propositional Logic Converter** in Python 3.11+ that:
1. Parses and validates propositional logic expressions (`¬`, `∧`, `∨`, `→`, `↔` and ASCII aliases `~`, `&`, `|`, `->`, `<->`) with a custom recursive-descent parser (without `eval`) and truth-table equivalence checker.
2. Converts English sentences to propositional logic using both a deterministic **rule-based parser** and the **Gemini API** (structured JSON output with parser validation and retry).
3. Converts propositional logic expressions back to unambiguous English using an offline **AST template walker** and a natural-language **Gemini** mode.
4. Evaluates outputs using semantic equivalence rather than string matching, and compares our system against third-party AI tools on 40 test items.

---

## 2. Tools Explored

1. **Custom Python Rule-Based & AST System (`src/rules.py`, `src/logic.py`, `src/logic_to_english.py`)**:
   - Deterministic phrase-splitting rules (`if ... then`, `only if`, `if`, `unless`, `neither ... nor`, `either ... or ..., but not both`, `if and only if`) paired with a recursive-descent parser and offline AST template renderer.
2. **Gemini API (`src/llm.py`, `gemini-3.5-flash-lite`)**:
   - Official `google-genai` SDK returning JSON in `{english, propositions, expression, method}` format, validated with `src.logic.parse()` with one automatic retry.
3. **Third-Party AI Tools (Manual Evaluation via identical prompt in `data/ai_comparison_prompt.txt`, recorded in `data/ai_tool_results.csv` on `2026-12-16`)**:
   - **Gemini** (web interface)
   - **ChatGPT** (web interface)
   - **Claude** (web interface)
4. **Streamlit (`src/app.py`) & Pytest (`tests/`)**:
   - Interactive two-tab web UI displaying expressions, operators used, atomic propositions, and truth tables, plus automated unit/integration tests.

---

## 3. Method

- **Canonical Operators & Precedence:** Highest to lowest `¬` > `∧` > `∨` > `→` (right-associative) > `↔`. Inclusive `"or"` unless `"either ... but not both"` is stated. `"A only if B"` → `A → B`, `"A if B"` → `B → A`, `"A unless B"` → `¬B → A`.
- **Parser & Equivalence (`src/logic.py`):** Tokenizes Unicode and ASCII operators, builds a 3-node AST (`Var`, `Not`, `Binary`), generates $2^n$ truth tables, and checks logical equivalence across all truth assignments.
- **Evaluation Engine (`src/eval.py`):** Aligns predicted and expected proposition symbols by meaning similarity (`suggest_symbol_mapping`), supports student confirmation (`confirm_symbol_mapping`), renames symbols simultaneously on the AST, checks `equivalent()`, and labels mismatches as `wrong connective`, `reversed implication`, `missed negation`, or `bad atomic split`.
- **Data Sources for All Numbers Below:**
  - `report/method_accuracy.csv` and `report/method_details.csv`
  - `report/logic_template_outputs.csv`
  - `report/tool_comparison_summary.csv` and `report/tool_comparison_errors.csv`

---

## 4. 40 Conversions

### Part A: English → Propositional Logic (`E01`–`E20`, from `report/method_details.csv`)

| ID | English Input | Expected | `rule_based` Output | `gemini` API Output | Match |
|---|---|---|---|---|---|
| E01 | The server is not running. | `¬P` | `¬P` | `¬P` | True |
| E02 | It is raining and the wind is blowing. | `P ∧ Q` | `P ∧ Q` | `P ∧ Q` | True |
| E03 | You can have tea or coffee. | `P ∨ Q` | `P ∨ Q` | `P ∨ Q` | True |
| E04 | Either the door is locked or the alarm is off, but not both. | `(P ∨ Q) ∧ ¬(P ∧ Q)` | `(P ∨ Q) ∧ ¬(P ∧ Q)` | `(P ∨ Q) ∧ ¬(P ∧ Q)` | True |
| E05 | If it rains, then the match is cancelled. | `P → Q` | `P → Q` | `P → Q` | True |
| E06 | The alarm rings if smoke is detected. | `Q → P` | `Q → P` | `Q → P` | True |
| E07 | You can enter the lab only if you have a badge. | `P → Q` | `P → Q` | `P → Q` | True |
| E08 | The program compiles only if there are no syntax errors. | `P → ¬Q` | `P → ¬Q` | `P → ¬Q` | True |
| E09 | We will go hiking unless it rains. | `¬Q → P` | `¬Q → P` | `¬Q → P` | True |
| E10 | The flight will be delayed unless the fog clears. | `¬Q → P` | `¬Q → P` | `¬Q → P` | True |
| E11 | Neither the lights nor the heater is on. | `¬P ∧ ¬Q` | `¬P ∧ ¬Q` | `¬P ∧ ¬Q` | True |
| E12 | Neither John passed the exam nor Mary attended the class. | `¬P ∧ ¬Q` | `¬P ∧ ¬Q` | `¬P ∧ ¬Q` | True |
| E13 | A number is even if and only if it is divisible by two. | `P ↔ Q` | `P ↔ Q` | `P ↔ Q` | True |
| E14 | The backup starts if and only if it is midnight. | `P ↔ Q` | `P ↔ Q` | `P ↔ Q` | True |
| E15 | If you study hard and get enough rest, then you will pass the test. | `(P ∧ Q) → R` | `P ∧ Q → R` | `P ∧ Q → R` | True |
| E16 | If the network is down or the password is wrong, then login fails. | `(P ∨ Q) → R` | `P ∨ Q → R` | `P ∨ Q → R` | True |
| E17 | It is not the case that both the file is saved and the disk is full. | `¬(P ∧ Q)` | `¬(P ∧ Q)` | `¬(P ∧ Q)` | True |
| E18 | If it rains, then if you do not take an umbrella, you will get wet. | `P → (¬Q → R)` | `P → ¬Q → R` | `P → ¬Q → R` | True |
| E19 | You get a discount if and only if you are a student or a senior citizen. | `P ↔ (Q ∨ R)` | `P ↔ Q ∨ R` | `P ↔ Q ∨ R` | True |
| E20 | The system alerts you if and only if the temperature is high and the fan is not running. | `P ↔ (Q ∧ ¬R)` | `P ↔ Q ∧ ¬R` | `P ↔ Q ∧ ¬R` | True |

### Part B: Propositional Logic → English (`L01`–`L20`, from `report/logic_template_outputs.csv`)

| ID | Expression | Expected English | Offline Template Output |
|---|---|---|---|
| L01 | `¬P` | The door is not open. | It is not the case that the door is open. |
| L02 | `P ∧ Q` | The sun is shining and the sky is clear. | The sun is shining and the sky is clear. |
| L03 | `P ∨ Q` | The train is late or the bus is cancelled. | The train is late or the bus is cancelled. |
| L04 | `P → Q` | If the temperature drops below zero, then water freezes. | If the temperature drops below zero, then water freezes. |
| L05 | `P ↔ Q` | The switch is on if and only if the light is glowing. | The switch is on if and only if the light is glowing. |
| L06 | `¬(P ∧ Q)` | It is not the case that both the printer has paper and the printer has ink. | It is not the case that both the printer has paper and the printer has ink. |
| L07 | `¬(P ∨ Q)` | Neither the store is open nor the café is open. | It is not the case that either the store is open or the café is open. |
| L08 | `¬P ∧ ¬Q` | It is not snowing and it is not sleeting. | It is not the case that it is snowing and it is not the case that it is sleeting. |
| L09 | `¬P → Q` | If you do not submit the form, then your request is ignored. | If it is not the case that you submit the form, then your request is ignored. |
| L10 | `P → ¬Q` | If the file is locked, then you cannot edit the file. | If the file is locked, then it is not the case that you can edit the file. |
| L11 | `(P ∨ Q) ∧ ¬(P ∧ Q)` | Either you choose the red path or you choose the blue path, but not both. | Both either you choose the red path or you choose the blue path and it is not the case that both you choose the red path and you choose the blue path. |
| L12 | `(P ∧ Q) → R` | If the key is inserted and the engine is healthy, then the car starts. | If both the key is inserted and the engine is healthy, then the car starts. |
| L13 | `(P ∨ Q) → R` | If the sensor fails or the wire is cut, then the alarm triggers. | If either the sensor fails or the wire is cut, then the alarm triggers. |
| L14 | `P → (Q ∧ R)` | If you win the race, then you receive a medal and you qualify for the finals. | If you win the race, then both you receive a medal and you qualify for the finals. |
| L15 | `P → (Q ∨ R)` | If the server crashes, then the admin is notified or the backup node takes over. | If the server crashes, then either the admin is notified or the backup node takes over. |
| L16 | `P → (Q → R)` | If it is a weekday, then if the manager is present, the office is open. | If it is a weekday, then if the manager is present, then the office is open. |
| L17 | `(P → Q) → R` | If it is the case that if it rains then the game is postponed, then fans receive a refund. | If it is the case that if it rains, then the game is postponed, then fans receive a refund. |
| L18 | `P ∨ (Q ∧ R)` | The meeting is online, or both the projector works and the room is booked. | Either the meeting is online or both the projector works and the room is booked. |
| L19 | `(P ∨ Q) ∧ R` | Either you pay by card or you pay by cash, and you get a receipt. | Both either you pay by card or you pay by cash and you get a receipt. |
| L20 | `(P ∧ ¬Q) ↔ R` | The user is authenticated and the account is not suspended if and only if access is granted. | Both the user is authenticated and it is not the case that the account is suspended if and only if access is granted. |

---

## 5. Comparison Table

### Implemented Methods (English → Logic, from `report/method_accuracy.csv`)

| Method | Correct / Total | Unsupported | Accuracy | Wrong Connective | Reversed Implication | Missed Negation | Bad Atomic Split |
|---|---:|---:|---:|---:|---:|---:|---:|
| `rule_based` | 20 / 20 | 0 | 100.00% | 0 | 0 | 0 | 0 |
| `gemini` | 20 / 20 | 0 | 100.00% | 0 | 0 | 0 | 0 |

### Third-Party AI Tools (40 Items Each, from `report/tool_comparison_summary.csv`)

| Tool | Total Recorded | English → Logic | Logic → English | Overall Accuracy | Wrong Connective | Reversed Implication | Missed Negation | Bad Atomic Split |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gemini | 40 | 20 / 20 | 20 / 20 | 100.00% | 0 | 0 | 0 | 0 |
| ChatGPT | 40 | 19 / 20 | 20 / 20 | 97.50% | 0 | 0 | 1 | 0 |
| Claude | 40 | 20 / 20 | 20 / 20 | 100.00% | 0 | 0 | 0 | 0 |

---

## 6. Error Analysis

1. **Third-Party Tool Error (`report/tool_comparison_errors.csv`):**
   - **ChatGPT — `E08`** (`"The program compiles only if there are no syntax errors."`):
     - **Expected:** `P → ¬Q` (`P`: `"the program compiles"`, `Q`: `"there are syntax errors"`).
     - **Actual Output:** `P → Q` (`Q`: `"There are no syntax errors"`).
     - **Label & Reason:** `missed negation`. ChatGPT absorbed `"no"` inside the atomic proposition `Q` rather than extracting the positive atomic proposition and applying `¬`.
2. **Strengths & Limitations of `rule_based` vs. `gemini`:**
   - On well-structured 1- and 2-operator sentences (`E01`–`E20`), `rule_based` achieved `20 / 20` (`100.00%`) structural equivalence. Notice that canonical formatting omits redundant brackets (`P ∧ Q → R` instead of `(P ∧ Q) → R`, `P → ¬Q → R` instead of `P → (¬Q → R)`), which Phase 7 correctly matches via `equivalent()` rather than string equality.
   - However, on elliptical phrasing (`E03` splitting `"coffee"`, `E11` splitting `"the lights"`, `E15` `"get enough rest"`, `E19` `"a senior citizen"`), the rule-based splitter keeps partial clauses while Gemini reconstructs full grammatical propositions.
   - For ambiguous or non-propositional sentences (quantifiers like `"Every student passed."`, causal/temporal connectives like `"because"`/`"while"`, ungrouped mixed `"and"` + `"or"`, or questions), `rule_based` safely returns `"unsupported"` instead of guessing.
3. **Offline Template vs. Natural English (`report/logic_template_outputs.csv`):**
   - The offline template walker guarantees unambiguous grouping for nested brackets (e.g., `L18` vs `L19`, `L16` vs `L17`), at the cost of verbose phrasing (`"Both either ... or ... and ..."`), whereas Gemini produces concise natural English.

---

## 7. Conclusion

- Building a recursive-descent parser and truth-table equivalence engine (`src/logic.py`) eliminates brittle string-matching evaluation and enables reliable automated scoring (`P → Q ≡ ¬P ∨ Q` and `P → Q ≢ Q → P`).
- Deterministic rules (`src/rules.py`) are fast, offline, and predictable on standard connective patterns while safely returning `"unsupported"` on ambiguous inputs.
- Combining strict JSON prompting with parser validation and a single retry (`src/llm.py`) yields `20 / 20` (`100.00%`) accuracy on the English → Logic benchmark and natural Logic → English phrasing.
- Across the 3 external AI tools evaluated on 40 items each, Gemini and Claude scored `100.00%` (`40 / 40`), while ChatGPT scored `97.50%` (`39 / 40`) due to one `missed negation` error (`E08`).
