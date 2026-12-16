"""Gemini API client and English -> Propositional Logic converter."""

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from src.logic import LogicSyntaxError, format_expr, get_variables, parse
from src.result import ConversionResult, make_result, validate_result

DEFAULT_MODEL = "gemini-4-hydrogen"

_PROMPT_TEMPLATE = """Convert the following English sentence into propositional logic.
Return ONLY a single valid JSON object with no markdown fences and no extra text.

Required JSON format:
{{
  "english": "<original sentence>",
  "propositions": {{"P": "<atomic proposition>", "Q": "<atomic proposition>"}},
  "expression": "<propositional logic expression>",
  "method": "gemini"
}}

Rules:
- Use ONLY these operators: ¬ (not), ∧ (and), ∨ (or), → (if-then), ↔ (if and only if).
- Precedence (highest first): ¬, ∧, ∨, → (right-associative), ↔. Use parentheses whenever needed.
- "Or" is inclusive unless the sentence says "either ... but not both".
- "A only if B" means A → B; "A if B" means B → A; "A unless B" means ¬B → A.
- Use uppercase proposition symbols (P, Q, R, ...) and include every symbol used in "expression" inside "propositions".

Sentence: {sentence}
"""


class GeminiError(RuntimeError):
    """Raised when the Gemini API cannot be reached or returns invalid output."""


def get_model_name() -> str:
    """Read the Gemini model name from GEMINI_MODEL in environment / .env."""
    load_dotenv()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip()
    return model or DEFAULT_MODEL


def get_client() -> genai.Client:
    """Create a Gemini API client using GEMINI_API_KEY from environment / .env."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise GeminiError(
            "GEMINI_API_KEY is missing. Copy .env.example to .env and set your API key."
        )
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=60000),
    )


def _extract_json_text(raw_text: str) -> str:
    text = raw_text.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()
    return text


def _parse_and_validate_response(raw_text: str, original_sentence: str) -> ConversionResult:
    cleaned = _extract_json_text(raw_text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON response must be an object.")

    # Normalize fixed metadata fields before validating structure.
    candidate = make_result(
        english=original_sentence,
        propositions=data.get("propositions") if isinstance(data.get("propositions"), dict) else {},
        expression=data.get("expression") if isinstance(data.get("expression"), str) else "",
        method="gemini",
    )
    ok, err = validate_result(candidate)
    if not ok:
        raise ValueError(err)

    if not candidate["propositions"]:
        raise ValueError("'propositions' cannot be empty.")

    try:
        node = parse(candidate["expression"])
    except LogicSyntaxError as exc:
        raise ValueError(f"Invalid logic expression: {exc}") from exc

    used_vars = set(get_variables(node))
    defined_vars = set(candidate["propositions"].keys())
    missing = sorted(used_vars - defined_vars)
    if missing:
        raise ValueError(f"Missing proposition definitions for: {', '.join(missing)}")

    candidate["expression"] = format_expr(node)
    return candidate


def _call_gemini(client: Any, model: str, prompt: str) -> str:
    config_kwargs: dict[str, Any] = {
        "response_mime_type": "application/json",
        "temperature": 0.0,
    }
    if "gemini-4" in model or "gemini-3" in model:
        config_kwargs["thinking_config"] = types.ThinkingConfig(
            thinking_level=types.ThinkingLevel.LOW
        )
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
    except errors.APIError as exc:
        msg = str(exc)
        code = getattr(exc, "code", None)
        if code == 429 or "RESOURCE_EXHAUSTED" in msg or "rate" in msg.lower() or "quota" in msg.lower():
            raise GeminiError("Gemini API rate limit exceeded. Please wait and try again.") from exc
        if code in (401, 403) or "API_KEY_INVALID" in msg or "permission" in msg.lower():
            raise GeminiError("Gemini API key is invalid or unauthorized.") from exc
        raise GeminiError(f"Gemini API error: {msg}") from exc
    except (OSError, TimeoutError, ConnectionError) as exc:
        raise GeminiError(
            "Network error while contacting Gemini API. Check your internet connection."
        ) from exc
    except Exception as exc:
        raise GeminiError(
            f"Network or client error while contacting Gemini API: {exc}"
        ) from exc

    text = getattr(response, "text", None)
    if not text or not isinstance(text, str):
        raise ValueError("Gemini returned an empty response.")
    return text


def english_to_logic_gemini(
    sentence: str,
    client: Any = None,
    model: str | None = None,
) -> ConversionResult:
    """Convert an English sentence to propositional logic using Gemini, retrying once if invalid."""
    if not isinstance(sentence, str) or not sentence.strip():
        raise ValueError("Input sentence cannot be empty.")

    active_client = client if client is not None else get_client()
    active_model = model if model is not None else get_model_name()
    prompt = _PROMPT_TEMPLATE.format(sentence=sentence.strip())

    last_error = ""
    for attempt in range(2):
        current_prompt = (
            prompt
            if attempt == 0
            else (
                f"{prompt}\nYour previous response was invalid ({last_error}). "
                "Fix it and return valid JSON only."
            )
        )
        try:
            raw_text = _call_gemini(active_client, active_model, current_prompt)
            return _parse_and_validate_response(raw_text, sentence)
        except ValueError as exc:
            last_error = str(exc)

    raise GeminiError(f"Gemini returned an invalid result after retry: {last_error}")
