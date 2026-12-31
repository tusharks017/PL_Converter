"""Tests for Vercel serverless API handler (api/index.py)."""

from api.index import _resolve_route, handle_api_request


def test_resolve_route_supports_vercel_rewrite_query():
    assert _resolve_route("/api/index.py?route=/api/english-to-logic") == "/api/english-to-logic"
    assert _resolve_route("/api/variables") == "/api/variables"


def test_api_variables_endpoint():
    status, body = handle_api_request("/api/variables", {"expression": "P & Q -> R"})
    assert status == 200
    assert body["variables"] == ["P", "Q", "R"]
    assert body["expression"] == "P ∧ Q → R"

    status, err = handle_api_request("/api/variables", {"expression": "P ∧"})
    assert status == 400
    assert "Invalid expression" in err["error"]


def test_api_english_to_logic_rule_based_and_unsupported():
    status, body = handle_api_request(
        "/api/english-to-logic",
        {"sentence": "We will go hiking unless it rains.", "method": "rule_based"},
    )
    assert status == 200
    assert body["unsupported"] is False
    assert body["expression"] == "¬Q → P"
    assert len(body["truth_table"]) == 4

    status, unsup = handle_api_request(
        "/api/english-to-logic",
        {"sentence": "Some students are intelligent.", "method": "rule_based"},
    )
    assert status == 200
    assert unsup["unsupported"] is True
    assert unsup["expression"] == "unsupported"


def test_api_logic_to_english_template_and_errors():
    status, body = handle_api_request(
        "/api/logic-to-english",
        {
            "expression": "(P ∧ Q) → R",
            "propositions": {"P": "it rains", "Q": "it is cold", "R": "we stay home"},
            "method": "template",
        },
    )
    assert status == 200
    assert "if both it rains and it is cold, then we stay home." in body["english"].lower()
    assert len(body["truth_table"]) == 8

    status, err = handle_api_request(
        "/api/logic-to-english",
        {"expression": "P ∧", "propositions": {"P": "it rains"}, "method": "template"},
    )
    assert status == 400
    assert "Could not convert expression" in err["error"]
