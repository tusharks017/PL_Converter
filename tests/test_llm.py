"""Tests for Phase 5: Gemini English -> Propositional Logic converter."""

import json
from types import SimpleNamespace

import pytest
from google.genai import errors

from src.llm import GeminiError, english_to_logic_gemini, get_client, get_model_name
from src.logic import parse
from src.result import validate_result


class _FakeModels:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(text=item)


class _FakeClient:
    def __init__(self, responses):
        self.models = _FakeModels(responses)


def test_valid_json_response():
    payload = json.dumps(
        {
            "english": "If it rains, then the match is cancelled.",
            "propositions": {"P": "it rains", "Q": "the match is cancelled"},
            "expression": "P -> Q",
            "method": "gemini",
        }
    )
    client = _FakeClient([payload])
    res = english_to_logic_gemini(
        "If it rains, then the match is cancelled.",
        client=client,
        model="gemini-4-hydrogen",
    )
    ok, err = validate_result(res)
    assert ok, err
    assert res["expression"] == "P → Q"
    assert res["method"] == "gemini"
    parse(res["expression"])
    assert len(client.models.calls) == 1


def test_retries_once_when_first_response_has_invalid_expression():
    bad_payload = json.dumps(
        {
            "english": "It rains and it is cold.",
            "propositions": {"P": "it rains", "Q": "it is cold"},
            "expression": "P + Q",
            "method": "gemini",
        }
    )
    good_payload = json.dumps(
        {
            "english": "It rains and it is cold.",
            "propositions": {"P": "it rains", "Q": "it is cold"},
            "expression": "P ∧ Q",
            "method": "gemini",
        }
    )
    client = _FakeClient([bad_payload, good_payload])
    res = english_to_logic_gemini("It rains and it is cold.", client=client, model="gemini-4-hydrogen")
    assert res["expression"] == "P ∧ Q"
    assert len(client.models.calls) == 2


def test_raises_after_second_invalid_response():
    client = _FakeClient(["not json", "still not json"])
    with pytest.raises(GeminiError, match="after retry"):
        english_to_logic_gemini("It rains.", client=client, model="gemini-4-hydrogen")
    assert len(client.models.calls) == 2


def test_missing_api_key_raises_clear_error(monkeypatch):
    monkeypatch.setattr("src.llm.load_dotenv", lambda: None)
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(GeminiError, match="GEMINI_API_KEY is missing"):
        get_client()


def test_rate_limit_error_handled(monkeypatch):
    err = errors.APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}}, None)
    client = _FakeClient([err])
    with pytest.raises(GeminiError, match="rate limit"):
        english_to_logic_gemini("It rains.", client=client, model="gemini-4-hydrogen")


def test_network_error_handled():
    client = _FakeClient([ConnectionError("offline")])
    with pytest.raises(GeminiError, match="Network error"):
        english_to_logic_gemini("It rains.", client=client, model="gemini-4-hydrogen")


def test_get_model_name_reads_env(monkeypatch):
    monkeypatch.setattr("src.llm.load_dotenv", lambda: None)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-4-hydrogen")
    assert get_model_name() == "gemini-4-hydrogen"


def test_empty_sentence_raises():
    with pytest.raises(ValueError, match="empty"):
        english_to_logic_gemini("   ", client=_FakeClient([]), model="gemini-4-hydrogen")


def test_503_falls_back_to_next_gemini_model():
    err_503 = errors.APIError(503, {"error": {"message": "UNAVAILABLE"}}, None)
    ok_payload = json.dumps(
        {
            "english": "It rains.",
            "propositions": {"P": "it rains"},
            "expression": "P",
            "method": "gemini",
        }
    )
    client = _FakeClient([err_503, ok_payload])
    res = english_to_logic_gemini("It rains.", client=client, model="gemini-3.5-flash-lite")
    assert res["expression"] == "P"
    assert len(client.models.calls) == 2
    assert client.models.calls[1]["model"] == "gemini-3.5-flash"
