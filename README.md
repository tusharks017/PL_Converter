# English ↔ Propositional Logic Converter

AI Assignment 19 (Batch 13) — Bidirectional converter between English statements and propositional logic expressions using deterministic rules, a recursive-descent parser, and the Gemini API.

## Project Structure

```text
.
├── src/
│   ├── __init__.py
│   ├── result.py            # Shared ConversionResult schema and operator constants
│   ├── logic.py             # Tokenizer, recursive-descent parser, AST, truth tables, equivalence
│   ├── rules.py             # Rule-based English -> Logic converter
│   ├── llm.py               # Gemini API client and English -> Logic converter
│   ├── logic_to_english.py  # Offline AST template & Gemini Logic -> English converters
│   ├── eval.py              # Meaning-based symbol alignment, equivalence eval, error labels, CSV export
│   ├── compare_tools.py     # Phase 8 blank CSV generator and 3-tool scorer
│   ├── run_evaluation.py    # Reproducible evaluation runner generating report CSVs
│   └── app.py               # Two-tab Streamlit web interface
├── data/
│   ├── english.csv          # 20 English -> Logic test cases (E01-E20)
│   ├── logic.csv            # 20 Logic -> English test cases (L01-L20)
│   ├── ai_comparison_prompt.txt
│   └── ai_tool_results.csv  # Recorded outputs for Gemini, ChatGPT, and Claude
├── tests/                   # Pytest suite (unit, AppTest UI, end-to-end)
├── report/
│   ├── report.md            # Assignment report with CSV-backed tables and error analysis
│   ├── demo_script.md       # 5-minute demo script and viva Q&A
│   └── *.csv                # Generated evaluation and comparison CSV files
├── requirements.txt
├── pytest.ini
├── .env.example
└── .gitignore
```

## Fresh Setup & Run Steps

1. **Create and activate a Python 3.11+ virtual environment:**

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   pip install -r requirements-streamlit.txt   # required for local Streamlit UI
   ```

   *(Keeping `streamlit` in `requirements-streamlit.txt` keeps `requirements.txt` under Vercel's 250 MB serverless limit.)*

3. **Configure environment variables (optional for offline mode, required for Gemini API; never commit `.env`):**

   ```bash
   cp .env.example .env
   ```

   Edit `.env` and set `GEMINI_API_KEY` and `GEMINI_MODEL` (for example `gemini-3.5-flash-lite` or `gemini-4-hydrogen`).

4. **Run all tests (including parser, rules, UI, ambiguous/invalid inputs, and report-CSV checks):**

   ```bash
   pytest
   ```

5. **Run the Streamlit app:**

   ```bash
   streamlit run src/app.py
   ```

6. **Re-run the full evaluation and regenerate `report/*.csv` (calls the Gemini API):**

   ```bash
   python src/run_evaluation.py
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
