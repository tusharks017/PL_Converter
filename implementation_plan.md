# Implementation Plan: English ↔ Propositional Logic Converter

AI Assignment 19 (Batch 13)

## Rules for all agents

- Build one phase at a time. Start a phase only when its dependencies pass their "Done when" check.
- Stack: Python 3.11+, Gemini API, Streamlit, pytest.
- Keep the API key in `.env` and never commit it. Read the model name from `GEMINI_MODEL` (for example `gemini-4-hydrogen`).
- Operators: ¬ (not), ∧ (and), ∨ (or), → (if-then), ↔ (if and only if). Also accept `~ & | -> <->` as input.
- Precedence, highest first: ¬, ∧, ∨, →, ↔. → is right-associative.
- "Or" is inclusive unless the sentence says "either ... but not both".
- Never invent outputs for third-party AI tools. The student collects them by hand.
- Keep code simple enough for a student to explain in an individual demo.

**Agent:** Gemini 4 Hydrogen for every phase. For phases 3, 4, 7 and 10, use the highest thinking level available, ask for tests first, and do one module at a time.

## Dependency table

| Phase | Name | Depends on | Thinking |
|---|---|---|---|
| 1 | Setup and specification | None | Default |
| 2 | Test dataset | 1 | Default |
| 3 | Parser and truth tables | 1 | Highest |
| 4 | Rule-based English → Logic | 1, 3 | Highest |
| 5 | Gemini English → Logic | 1, 3 | Default |
| 6 | Logic → English | 3, 5 | Default |
| 7 | Evaluation engine | 2, 3, 4, 5, 6 | Highest |
| 8 | AI tool comparison | 2, 7 | Default + student |
| 9 | Streamlit interface | 4, 5, 6 | Default |
| 10 | Testing, report and demo | 7, 8, 9 | Highest |

```mermaid
graph LR
  P1 --> P2
  P1 --> P3
  P1 --> P4
  P1 --> P5
  P3 --> P4
  P3 --> P5
  P3 --> P6
  P5 --> P6
  P2 --> P7
  P3 --> P7
  P4 --> P7
  P5 --> P7
  P6 --> P7
  P2 --> P8
  P7 --> P8
  P4 --> P9
  P5 --> P9
  P6 --> P9
  P7 --> P10
  P8 --> P10
  P9 --> P10
```

Parallel work: 2 with 3, then 4 with 5, then 8 with 9.

## Phase 1: Setup and specification

**Depends on:** nothing

- Create folders `src/`, `data/`, `tests/`, `report/`.
- Add `requirements.txt`, `.env.example`, `.gitignore`, `README.md`.
- Define one result format: `{english, propositions: {P: "..."}, expression, method}`.

**Done when:** dependencies install and an empty `pytest` run starts.

## Phase 2: Test dataset

**Depends on:** 1

- `data/english.csv`: 20 statements with atomic propositions and expected expressions.
- `data/logic.csv`: 20 expressions with symbol meanings and expected English.
- Cover all five operators, plus "unless", "only if", "neither ... nor" and nested cases.
- The student checks every expected answer by hand.

**Done when:** all 40 rows are reviewed.

## Phase 3: Parser and truth tables

**Depends on:** 1

- `src/logic.py`: tokenizer, recursive-descent parser, syntax tree.
- Truth table generator and `equivalent(expr_a, expr_b)`.
- Clear errors for invalid input. Do not use `eval`.

**Done when:** tests pass for precedence, brackets, invalid input and known equivalences.

## Phase 4: Rule-based English → Logic

**Depends on:** 1, 3

- `src/rules.py`: detect connective phrases and split the sentence into atomic propositions.
- Handle: "A only if B" = A → B; "A if B" = B → A; "A unless B" = ¬B → A.
- Return "unsupported" instead of guessing.

**Done when:** simple and two-operator sentences give parseable output.

## Phase 5: Gemini English → Logic

**Depends on:** 1, 3

- `src/llm.py`: prompt Gemini to return JSON only, in the result format.
- Validate the expression with the Phase 3 parser; retry once if invalid.
- Handle missing key, rate limit and network errors.

**Done when:** 5 sample sentences give valid JSON and parseable expressions.

## Phase 6: Logic → English

**Depends on:** 3, 5

- Input: an expression and the meaning of each symbol.
- A template version walks the syntax tree (works offline).
- A Gemini version makes the sentence sound natural, reusing the Phase 5 client.

**Done when:** every operator and nested brackets produce unambiguous English.

## Phase 7: Evaluation engine

**Depends on:** 2, 3, 4, 5, 6

- Align proposition symbols by meaning, then compare with `equivalent()`, not string matching.
- Let the student confirm the symbol mapping.
- Label errors: wrong connective, reversed implication, missed negation, bad atomic split.
- For Logic → English, mark meaning correct or incorrect by hand.
- Export accuracy for the rule-based and Gemini methods to CSV.

**Done when:** `P → Q` matches `¬P ∨ Q`, and does not match `Q → P`.

## Phase 8: AI tool comparison

**Depends on:** 2, 7

- Pick at least 3 tools (for example Gemini, ChatGPT, Claude).
- The agent makes a blank CSV and one identical prompt for all tools.
- The student runs the same 20 + 20 items in each tool and pastes the real outputs, noting tool version and date.
- Score them with Phase 7 and list the incorrect translations with reasons.

**Done when:** all three tools have 40 recorded results each.

## Phase 9: Streamlit interface

**Depends on:** 4, 5, 6

- Two tabs: English → Logic and Logic → English.
- Show atomic propositions, expression, operators used and truth table.
- Switch between rule-based and Gemini; show friendly errors.

**Done when:** both directions work from `streamlit run src/app.py`.

## Phase 10: Testing, report and demo

**Depends on:** 7, 8, 9

- Run all tests, including ambiguous and invalid sentences.
- Write the report: aim, tools explored, method, 40 conversions, comparison table, error analysis, conclusion.
- Add README run steps and a 5-minute demo script with likely viva questions.

**Done when:** a fresh setup runs from the README and every number in the report comes from the CSV files.

## Prompt to paste in Antigravity

> Read implementation_plan.md. Execute Phase 1 only. Follow the rules at the top. When finished, show what you built, run its "Done when" check, and wait for my approval.
