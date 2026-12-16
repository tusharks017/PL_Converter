"""Run Phase 7 evaluation on rule-based and Gemini methods and export CSV reports."""

import csv
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.compare_tools import export_comparison_results, score_tool_comparison
from src.eval import (
    evaluate_predictions,
    export_accuracy_csv,
    export_details_csv,
    load_dataset,
)
from src.llm import english_to_logic_gemini, get_model_name
from src.logic_to_english import logic_to_english_template
from src.rules import english_to_logic


def run_all() -> None:
    e_rows = load_dataset(_ROOT / "data" / "english.csv")
    l_rows = load_dataset(_ROOT / "data" / "logic.csv")

    # 1. Rule-based English -> Logic
    rule_preds = [english_to_logic(r["english"]) for r in e_rows]
    rule_summary, rule_details = evaluate_predictions(e_rows, rule_preds, method="rule_based")

    # 2. Gemini API English -> Logic
    model = get_model_name()
    print(f"Running Gemini API ({model}) on {len(e_rows)} English sentences...", flush=True)
    gemini_preds = []
    for idx, row in enumerate(e_rows):
        if idx > 0:
            time.sleep(0.3)
        res = english_to_logic_gemini(row["english"])
        gemini_preds.append(res)
        print(f"  [{row['id']}] {res['expression']}", flush=True)
    gemini_summary, gemini_details = evaluate_predictions(e_rows, gemini_preds, method="gemini")

    export_accuracy_csv([rule_summary, gemini_summary], _ROOT / "report" / "method_accuracy.csv")
    export_details_csv(rule_details + gemini_details, _ROOT / "report" / "method_details.csv")

    # 3. Offline Template Logic -> English
    l2e_path = _ROOT / "report" / "logic_template_outputs.csv"
    with open(l2e_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["id", "expression", "expected_english", "template_english"],
        )
        writer.writeheader()
        for row in l_rows:
            out = logic_to_english_template(row["expression"], row["propositions"])
            writer.writerow(
                {
                    "id": row["id"],
                    "expression": row["expression"],
                    "expected_english": row["expected_english"],
                    "template_english": out["english"],
                }
            )

    # 4. Third-party AI tool comparison (Phase 8 CSV)
    tool_summary, tool_errors = score_tool_comparison(_ROOT / "data" / "ai_tool_results.csv")
    export_comparison_results(
        tool_summary,
        tool_errors,
        _ROOT / "report" / "tool_comparison_summary.csv",
        _ROOT / "report" / "tool_comparison_errors.csv",
    )

    print("Rule-based accuracy:", rule_summary)
    print("Gemini API accuracy:", gemini_summary)


if __name__ == "__main__":
    run_all()
