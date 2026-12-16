"""Tokenizer, recursive-descent parser, AST, truth tables, and equivalence."""

from dataclasses import dataclass
from itertools import product

from src.result import ASCII_TO_CANONICAL, OPERATORS, PRECEDENCE

_KEYWORD_HINTS = {
    "AND": "'∧' or '&'",
    "OR": "'∨' or '|'",
    "NOT": "'¬' or '~'",
    "IMPLIES": "'→' or '->'",
    "IF": "'→' or '->'",
    "IFF": "'↔' or '<->'",
}


class LogicSyntaxError(ValueError):
    """Raised when a propositional logic expression has invalid syntax."""


@dataclass(frozen=True)
class Token:
    """Single lexical token produced by tokenize()."""

    kind: str  # "VAR", "OP", "LPAREN", "RPAREN"
    value: str
    pos: int


@dataclass(frozen=True)
class Var:
    """Atomic proposition variable."""

    name: str


@dataclass(frozen=True)
class Not:
    """Unary negation node."""

    operand: "Node"


@dataclass(frozen=True)
class Binary:
    """Binary connective node (∧, ∨, →, ↔)."""

    op: str
    left: "Node"
    right: "Node"


Node = Var | Not | Binary


def tokenize(expr: str) -> list[Token]:
    """Convert a propositional logic expression string into canonical tokens."""
    if not isinstance(expr, str) or not expr.strip():
        raise LogicSyntaxError("Expression cannot be empty.")

    tokens: list[Token] = []
    i = 0
    n = len(expr)

    while i < n:
        ch = expr[i]

        if ch.isspace():
            i += 1
            continue

        if ch == "(":
            tokens.append(Token("LPAREN", "(", i))
            i += 1
            continue

        if ch == ")":
            tokens.append(Token("RPAREN", ")", i))
            i += 1
            continue

        if ch in "[]{}":
            raise LogicSyntaxError(
                f"Unexpected bracket '{ch}' at position {i}; use '(' and ')' instead."
            )

        if ch in OPERATORS:
            tokens.append(Token("OP", ch, i))
            i += 1
            continue

        if expr.startswith("<->", i):
            tokens.append(Token("OP", "↔", i))
            i += 3
            continue

        if expr.startswith("->", i):
            tokens.append(Token("OP", "→", i))
            i += 2
            continue

        if ch in ASCII_TO_CANONICAL:
            tokens.append(Token("OP", ASCII_TO_CANONICAL[ch], i))
            i += 1
            continue

        if ch == "<":
            raise LogicSyntaxError(f"Unexpected '<' at position {i}; did you mean '<->'?")
        if ch == "-":
            raise LogicSyntaxError(f"Unexpected '-' at position {i}; did you mean '->'?")
        if ch == ">":
            raise LogicSyntaxError(
                f"Unexpected '>' at position {i}; did you mean '->' or '<->'?"
            )

        if "A" <= ch <= "Z":
            start = i
            while i < n and ("A" <= expr[i] <= "Z" or expr[i].isdigit() or expr[i] == "_"):
                i += 1
            name = expr[start:i]
            if name in _KEYWORD_HINTS:
                raise LogicSyntaxError(
                    f"Unexpected keyword '{name}' at position {start}; "
                    f"use {_KEYWORD_HINTS[name]} instead."
                )
            tokens.append(Token("VAR", name, start))
            continue

        if "a" <= ch <= "z":
            start = i
            while i < n and (expr[i].isalnum() or expr[i] == "_"):
                i += 1
            word = expr[start:i]
            upper = word.upper()
            if upper in _KEYWORD_HINTS:
                raise LogicSyntaxError(
                    f"Unexpected keyword '{word}' at position {start}; "
                    f"use {_KEYWORD_HINTS[upper]} instead."
                )
            raise LogicSyntaxError(
                f"Invalid symbol '{word}' at position {start}; "
                "proposition symbols must be uppercase (for example P, Q, P1)."
            )

        raise LogicSyntaxError(f"Unexpected character '{ch}' at position {i}.")

    return tokens


class _Parser:
    """Recursive-descent parser implementing ¬ > ∧ > ∨ > → (right-assoc) > ↔."""

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos = 0

    def _peek(self) -> Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _consume(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self) -> Node:
        node = self._parse_iff()
        leftover = self._peek()
        if leftover is not None:
            if leftover.kind == "RPAREN":
                raise LogicSyntaxError(f"Unmatched ')' at position {leftover.pos}.")
            if leftover.kind in ("VAR", "LPAREN") or leftover.value == "¬":
                raise LogicSyntaxError(
                    f"Unexpected '{leftover.value}' at position {leftover.pos} "
                    "(missing operator)."
                )
            raise LogicSyntaxError(
                f"Unexpected token '{leftover.value}' at position {leftover.pos}."
            )
        return node

    def _parse_iff(self) -> Node:
        node = self._parse_imp()
        while (tok := self._peek()) is not None and tok.kind == "OP" and tok.value == "↔":
            self._consume()
            node = Binary("↔", node, self._parse_imp())
        return node

    def _parse_imp(self) -> Node:
        node = self._parse_or()
        if (tok := self._peek()) is not None and tok.kind == "OP" and tok.value == "→":
            self._consume()
            # Right-associative: P → Q → R parses as P → (Q → R).
            node = Binary("→", node, self._parse_imp())
        return node

    def _parse_or(self) -> Node:
        node = self._parse_and()
        while (tok := self._peek()) is not None and tok.kind == "OP" and tok.value == "∨":
            self._consume()
            node = Binary("∨", node, self._parse_and())
        return node

    def _parse_and(self) -> Node:
        node = self._parse_not()
        while (tok := self._peek()) is not None and tok.kind == "OP" and tok.value == "∧":
            self._consume()
            node = Binary("∧", node, self._parse_not())
        return node

    def _parse_not(self) -> Node:
        tok = self._peek()
        if tok is not None and tok.kind == "OP" and tok.value == "¬":
            self._consume()
            return Not(self._parse_not())
        return self._parse_atom()

    def _parse_atom(self) -> Node:
        tok = self._peek()
        if tok is None:
            raise LogicSyntaxError(
                "Unexpected end of expression; expected a proposition or '('."
            )

        if tok.kind == "VAR":
            self._consume()
            return Var(tok.value)

        if tok.kind == "LPAREN":
            open_tok = self._consume()
            next_tok = self._peek()
            if next_tok is not None and next_tok.kind == "RPAREN":
                raise LogicSyntaxError(f"Empty brackets '()' at position {open_tok.pos}.")
            node = self._parse_iff()
            close_tok = self._peek()
            if close_tok is None or close_tok.kind != "RPAREN":
                raise LogicSyntaxError(
                    f"Unclosed '(' from position {open_tok.pos}; expected ')'."
                )
            self._consume()
            return node

        raise LogicSyntaxError(
            f"Expected a proposition or '(' at position {tok.pos}, got '{tok.value}'."
        )


def parse(expr: str) -> Node:
    """Tokenize and parse a propositional logic expression into an AST."""
    tokens = tokenize(expr)
    return _Parser(tokens).parse()


def _to_node(expr_or_node: str | Node) -> Node:
    if isinstance(expr_or_node, str):
        return parse(expr_or_node)
    return expr_or_node


def format_expr(node: Node) -> str:
    """Format an AST back into canonical Unicode logic notation."""
    if isinstance(node, Var):
        return node.name

    if isinstance(node, Not):
        inner = format_expr(node.operand)
        if isinstance(node.operand, Binary):
            return f"¬({inner})"
        return f"¬{inner}"

    left_str = format_expr(node.left)
    if isinstance(node.left, Binary) and (
        PRECEDENCE[node.left.op] < PRECEDENCE[node.op]
        or (node.op == "→" and node.left.op == "→")
    ):
        left_str = f"({left_str})"

    right_str = format_expr(node.right)
    if isinstance(node.right, Binary) and (
        PRECEDENCE[node.right.op] < PRECEDENCE[node.op]
        or (PRECEDENCE[node.right.op] == PRECEDENCE[node.op] and node.op != "→")
    ):
        right_str = f"({right_str})"

    return f"{left_str} {node.op} {right_str}"


def _collect_vars(node: Node, out: set[str]) -> None:
    if isinstance(node, Var):
        out.add(node.name)
    elif isinstance(node, Not):
        _collect_vars(node.operand, out)
    else:
        _collect_vars(node.left, out)
        _collect_vars(node.right, out)


def get_variables(expr_or_node: str | Node) -> list[str]:
    """Return sorted unique proposition symbols in an expression or AST."""
    out: set[str] = set()
    _collect_vars(_to_node(expr_or_node), out)
    return sorted(out)


def _collect_ops(node: Node, out: set[str]) -> None:
    if isinstance(node, Not):
        out.add("¬")
        _collect_ops(node.operand, out)
    elif isinstance(node, Binary):
        out.add(node.op)
        _collect_ops(node.left, out)
        _collect_ops(node.right, out)


def get_operators(expr_or_node: str | Node) -> list[str]:
    """Return canonical operators present in an expression, ordered by precedence."""
    out: set[str] = set()
    _collect_ops(_to_node(expr_or_node), out)
    return [op for op in OPERATORS if op in out]


def _eval_node(node: Node, assignment: dict[str, bool]) -> bool:
    if isinstance(node, Var):
        if node.name not in assignment:
            raise ValueError(f"Missing truth value for proposition '{node.name}'.")
        return bool(assignment[node.name])

    if isinstance(node, Not):
        return not _eval_node(node.operand, assignment)

    left_val = _eval_node(node.left, assignment)
    right_val = _eval_node(node.right, assignment)

    if node.op == "∧":
        return left_val and right_val
    if node.op == "∨":
        return left_val or right_val
    if node.op == "→":
        return (not left_val) or right_val
    if node.op == "↔":
        return left_val == right_val

    raise ValueError(f"Unsupported operator: {node.op}")


def evaluate(expr_or_node: str | Node, assignment: dict[str, bool]) -> bool:
    """Evaluate a propositional logic expression under a truth assignment."""
    return _eval_node(_to_node(expr_or_node), assignment)


def truth_table(expr_or_node: str | Node) -> list[dict[str, bool]]:
    """Generate the full truth table in standard True-before-False row order."""
    node = _to_node(expr_or_node)
    variables = get_variables(node)
    rows: list[dict[str, bool]] = []
    for values in product([True, False], repeat=len(variables)):
        assignment = dict(zip(variables, values))
        row = dict(assignment)
        row["result"] = _eval_node(node, assignment)
        rows.append(row)
    return rows


def equivalent(expr_a: str | Node, expr_b: str | Node) -> bool:
    """Return True iff expr_a and expr_b have identical truth values for all assignments."""
    node_a = _to_node(expr_a)
    node_b = _to_node(expr_b)
    variables = sorted(set(get_variables(node_a)) | set(get_variables(node_b)))
    for values in product([True, False], repeat=len(variables)):
        assignment = dict(zip(variables, values))
        if _eval_node(node_a, assignment) != _eval_node(node_b, assignment):
            return False
    return True
