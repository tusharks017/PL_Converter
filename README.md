# English ↔ Propositional Logic Converter

AI Assignment 19 (Batch 13) — Bidirectional converter between English statements and propositional logic expressions using rule-based parsing and the Gemini API.

## Project Structure

```text
.
├── src/                # Application source modules
│   ├── __init__.py
│   └── result.py       # Shared result format and operator constants
├── data/               # Evaluation datasets (English & Logic CSVs)
├── tests/              # Pytest test suite
├── report/             # Assignment report and comparison outputs
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
├── .gitignore
└── README.md
```

## Setup

1. Create and activate a Python 3.11+ virtual environment:

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables (never commit `.env`):

   ```bash
   cp .env.example .env
   ```

   Set `GEMINI_API_KEY` and `GEMINI_MODEL` (for example `gemini-4-hydrogen`) in `.env`.

4. Run the test suite:

   ```bash
   pytest
   ```

## Logic Specification

- **Operators:** `¬` (not), `∧` (and), `∨` (or), `→` (if-then), `↔` (if and only if)
- **Accepted ASCII aliases:** `~`, `&`, `|`, `->`, `<->`
- **Precedence (highest to lowest):** `¬`, `∧`, `∨`, `→`, `↔` (`→` is right-associative)
- **"Or" semantics:** Inclusive unless the sentence states `"either ... but not both"`.

## Standard Result Format

All conversion modules produce and consume one shared dictionary format (defined in `src/result.py`):

```json
{
  "english": "If it rains, then the ground gets wet.",
  "propositions": {
    "P": "it rains",
    "Q": "the ground gets wet"
  },
  "expression": "P → Q",
  "method": "rule_based"
}
```
