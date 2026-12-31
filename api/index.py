"""Vercel serverless Python API for English <-> Propositional Logic conversion."""

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.llm import GeminiError, english_to_logic_gemini
from src.logic import (
    LogicSyntaxError,
    format_expr,
    get_operators,
    get_variables,
    parse,
    truth_table,
)
from src.logic_to_english import logic_to_english_gemini, logic_to_english_template
from src.rules import english_to_logic


def handle_api_request(path: str, payload: dict) -> tuple[int, dict]:
    """Pure request handler for /api/* routes (easy to unit-test without sockets)."""
    if path == "/api/variables":
        expr = str(payload.get("expression", ""))
        if not expr.strip():
            return 200, {"variables": [], "expression": ""}
        try:
            node = parse(expr)
            return 200, {
                "variables": get_variables(node),
                "expression": format_expr(node),
            }
        except LogicSyntaxError as exc:
            return 400, {"error": f"Invalid expression: {exc}"}

    if path == "/api/english-to-logic":
        sentence = str(payload.get("sentence", ""))
        method = str(payload.get("method", "rule_based"))
        if not sentence.strip():
            return 400, {"error": "Please enter an English sentence."}

        if method == "rule_based":
            res = english_to_logic(sentence)
            if res["expression"] == "unsupported":
                return 200, {
                    "unsupported": True,
                    "message": (
                        "This sentence is unsupported by the deterministic rule-based parser "
                        "(for example, ambiguous grouping or non-propositional phrasing). "
                        "Try switching to the Gemini method."
                    ),
                    **res,
                }
        elif method == "gemini":
            try:
                res = english_to_logic_gemini(sentence)
            except (GeminiError, ValueError) as exc:
                return 400, {"error": f"Could not convert with Gemini: {exc}"}
        else:
            return 400, {"error": f"Unknown method: {method}"}

        return 200, {
            **res,
            "unsupported": False,
            "operators": get_operators(res["expression"]),
            "truth_table": truth_table(res["expression"]),
        }

    if path == "/api/logic-to-english":
        expr = str(payload.get("expression", ""))
        propositions = payload.get("propositions", {})
        method = str(payload.get("method", "template"))
        if not expr.strip():
            return 400, {"error": "Please enter a propositional logic expression."}

        try:
            if method == "template":
                res = logic_to_english_template(expr, propositions)
            elif method == "gemini":
                res = logic_to_english_gemini(expr, propositions)
            else:
                return 400, {"error": f"Unknown method: {method}"}
        except (LogicSyntaxError, GeminiError, ValueError) as exc:
            return 400, {"error": f"Could not convert expression: {exc}"}

        return 200, {
            **res,
            "operators": get_operators(res["expression"]),
            "truth_table": truth_table(res["expression"]),
        }

    return 404, {"error": f"Unknown endpoint: {path}"}


def _resolve_route(raw_path: str) -> str:
    parsed = urlparse(raw_path)
    params = parse_qs(parsed.query)
    if "route" in params and params["route"]:
        return params["route"][0]
    return parsed.path


class handler(BaseHTTPRequestHandler):
    """Vercel Python serverless entrypoint."""

    def _send_json(self, status: int, body: dict) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if _resolve_route(self.path) == "/api/health":
            self._send_json(200, {"ok": True})
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        route = _resolve_route(self.path)
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw_body = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw_body.decode("utf-8"))
            if not isinstance(payload, dict):
                payload = {}
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Invalid JSON request body."})
            return

        status, body = handle_api_request(route, payload)
        self._send_json(status, body)
