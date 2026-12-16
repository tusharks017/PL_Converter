"""Rule-based English -> Propositional Logic converter."""

import re

from src.logic import Binary, Node, Not, Var, format_expr, parse
from src.result import ConversionResult, make_result

_SYMBOLS = (
    "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z",
    "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O",
)

# Common sentence starters lowercased when stored as atomic propositions.
_LOWERCASE_STARTERS = {
    "a", "an", "the", "it", "you", "we", "they", "he", "she",
    "there", "this", "that", "these", "those", "my", "our", "your",
    "his", "her", "their", "its",
}

# Non-propositional quantifiers, causal/temporal connectors, and modals.
_UNSUPPORTED_PATTERN = re.compile(
    r"\b(all|every|everyone|everybody|everything|some|someone|somebody|something|"
    r"because|since|although|though|while|whereas|after|before|whenever|"
    r"maybe|perhaps|might|probably)\b",
    re.IGNORECASE,
)

# Inline negation replacements applied inside an atomic clause: (pattern, replacement).
_ATOMIC_NEGATIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bthere\s+(is|are)\s+no\s+", re.IGNORECASE), r"there \1 "),
    (re.compile(r"\bcan(?:\s*not|'t)\s+", re.IGNORECASE), "can "),
    (re.compile(r"\bwon't\s+", re.IGNORECASE), "will "),
    (re.compile(r"\bisn't\s+", re.IGNORECASE), "is "),
    (re.compile(r"\baren't\s+", re.IGNORECASE), "are "),
    (re.compile(r"\bwasn't\s+", re.IGNORECASE), "was "),
    (re.compile(r"\bweren't\s+", re.IGNORECASE), "were "),
    (re.compile(r"\b(?:don't|doesn't|didn't)\s+", re.IGNORECASE), ""),
    (re.compile(r"\bhaven't\s+", re.IGNORECASE), "have "),
    (re.compile(r"\bhasn't\s+", re.IGNORECASE), "has "),
    (re.compile(r"\bshouldn't\s+", re.IGNORECASE), "should "),
    (re.compile(r"\bcouldn't\s+", re.IGNORECASE), "could "),
    (re.compile(r"\bmustn't\s+", re.IGNORECASE), "must "),
    (re.compile(r"\b(?:do|does|did)\s+not\s+", re.IGNORECASE), ""),
    (
        re.compile(
            r"\b(is|are|was|were|will|would|could|should|must|may|has|have|had)\s+not\s+",
            re.IGNORECASE,
        ),
        r"\1 ",
    ),
    (re.compile(r"^\s*not\s+", re.IGNORECASE), ""),
)


class _UnsupportedSentence(Exception):
    """Raised internally when a sentence cannot be parsed reliably by rules."""


class _PropTable:
    """Assigns proposition symbols (P, Q, R, ...) to unique atomic clauses."""

    def __init__(self) -> None:
        self.propositions: dict[str, str] = {}
        self._by_key: dict[str, str] = {}

    def add(self, text: str) -> Var:
        cleaned = _normalize_atom_text(text)
        if not cleaned:
            raise _UnsupportedSentence("Empty atomic proposition.")
        key = cleaned.lower()
        if key in self._by_key:
            return Var(self._by_key[key])

        idx = len(self.propositions)
        symbol = _SYMBOLS[idx] if idx < len(_SYMBOLS) else f"P{idx + 1}"
        self.propositions[symbol] = cleaned
        self._by_key[key] = symbol
        return Var(symbol)


def _normalize_atom_text(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip(" ,.")
    if not cleaned:
        return ""
    first_word = cleaned.split(" ", 1)[0]
    if first_word.lower() in _LOWERCASE_STARTERS:
        return first_word.lower() + cleaned[len(first_word) :]
    return cleaned


def _clean_sentence(sentence: str) -> str:
    text = re.sub(r"\s+", " ", sentence).strip()
    if text.endswith("."):
        text = text[:-1].strip()
    return text


def _split_leading_if(clause: str) -> tuple[str, str]:
    body = clause[3:].strip()  # strip leading "if "
    for sep in (", then ", " then ", ", "):
        match = re.search(re.escape(sep), body, re.IGNORECASE)
        if match:
            antecedent = body[: match.start()].strip(" ,")
            consequent = body[match.end() :].strip(" ,")
            if antecedent and consequent:
                return antecedent, consequent
            raise _UnsupportedSentence("Incomplete if-then clause.")
    raise _UnsupportedSentence("Ambiguous 'if' without ', then' or comma.")


def _split_leading_unless(clause: str) -> tuple[str, str]:
    body = clause[7:].strip()  # strip leading "unless "
    match = re.search(r",\s*", body)
    if not match:
        raise _UnsupportedSentence("Ambiguous leading 'unless' without comma.")
    condition = body[: match.start()].strip(" ,")
    main = body[match.end() :].strip(" ,")
    if not condition or not main:
        raise _UnsupportedSentence("Incomplete 'unless' clause.")
    return condition, main


def _parse_atomic(clause: str, table: _PropTable) -> Node:
    text = re.sub(r"\s+", " ", clause).strip(" ,")
    if not text:
        raise _UnsupportedSentence("Empty atomic clause.")

    # Reject stray connective fragments that were not part of a valid pair.
    if re.search(r"\b(neither|nor|either|but not both)\b", text, re.IGNORECASE):
        raise _UnsupportedSentence("Unmatched connective phrase.")

    negated = False
    for pattern, replacement in _ATOMIC_NEGATIONS:
        if pattern.search(text):
            text = pattern.sub(replacement, text, count=1)
            text = re.sub(r"\s+", " ", text).strip(" ,")
            negated = True
            break

    if re.search(r"\bnot\b", text, re.IGNORECASE):
        raise _UnsupportedSentence("Unhandled negation pattern.")

    var = table.add(text)
    return Not(var) if negated else var


def _parse_clause(clause: str, table: _PropTable) -> Node:
    clause = re.sub(r"\s+", " ", clause).strip(" ,")
    if not clause:
        raise _UnsupportedSentence("Empty clause.")

    lower = clause.lower()

    # 0. Outer negation prefix: "It is not the case that ..."
    neg_prefix = re.match(
        r"^(?:it is not the case that|it is not true that|it is false that)\s+(.+)$",
        clause,
        re.IGNORECASE,
    )
    if neg_prefix:
        return Not(_parse_clause(neg_prefix.group(1), table))

    # 1. Leading "if ..." or "unless ..."
    if lower.startswith("if "):
        antecedent, consequent = _split_leading_if(clause)
        return Binary("→", _parse_clause(antecedent, table), _parse_clause(consequent, table))

    if lower.startswith("unless "):
        condition, main = _split_leading_unless(clause)
        return Binary("→", Not(_parse_clause(condition, table)), _parse_clause(main, table))

    # 2. Biconditional: "A if and only if B" / "A iff B"
    iff_parts = re.split(r"\s+(?:if and only if|iff)\s+", clause, flags=re.IGNORECASE)
    if len(iff_parts) > 2:
        raise _UnsupportedSentence("Multiple biconditionals in one clause.")
    if len(iff_parts) == 2:
        return Binary("↔", _parse_clause(iff_parts[0], table), _parse_clause(iff_parts[1], table))

    # 3. Trailing conditionals: "only if", "unless", "if"
    cond_matches = list(re.finditer(r"\b(only if|unless|if)\b", clause, re.IGNORECASE))
    if len(cond_matches) > 1:
        raise _UnsupportedSentence("Multiple conditional keywords in one clause.")
    if len(cond_matches) == 1:
        match = cond_matches[0]
        left = clause[: match.start()].strip(" ,")
        right = clause[match.end() :].strip(" ,")
        if not left or not right:
            raise _UnsupportedSentence("Incomplete conditional clause.")
        keyword = match.group(1).lower()
        left_node = _parse_clause(left, table)
        right_node = _parse_clause(right, table)
        if keyword == "only if":
            return Binary("→", left_node, right_node)
        if keyword == "if":
            return Binary("→", right_node, left_node)
        return Binary("→", Not(right_node), left_node)

    # 4. Exclusive OR: "Either A or B, but not both"
    xor_match = re.match(
        r"^either\s+(.+?)\s+or\s+(.+?)(?:,?\s+but not both)$",
        clause,
        re.IGNORECASE,
    )
    if xor_match:
        left_node = _parse_clause(xor_match.group(1), table)
        right_node = _parse_clause(xor_match.group(2), table)
        return Binary(
            "∧",
            Binary("∨", left_node, right_node),
            Not(Binary("∧", left_node, right_node)),
        )

    # 5. Neither ... nor: "Neither A nor B"
    neither_match = re.match(r"^neither\s+(.+?)\s+nor\s+(.+)$", clause, re.IGNORECASE)
    if neither_match:
        left_text, right_text = neither_match.group(1), neither_match.group(2)
        if re.search(r"\bnor\b", left_text, re.IGNORECASE) or re.search(
            r"\bnor\b", right_text, re.IGNORECASE
        ):
            raise _UnsupportedSentence("Multiple 'nor' clauses.")
        return Binary(
            "∧",
            Not(_parse_clause(left_text, table)),
            Not(_parse_clause(right_text, table)),
        )

    # 6. Bracketed "Either A or B, and C" / "Both A and B, or C"
    grouped_and = re.match(r"^(either\s+.+?\s+or\s+.+?),\s+and\s+(.+)$", clause, re.IGNORECASE)
    if grouped_and:
        return Binary(
            "∧",
            _parse_clause(grouped_and.group(1), table),
            _parse_clause(grouped_and.group(2), table),
        )

    grouped_or = re.match(r"^(both\s+.+?\s+and\s+.+?),\s+or\s+(.+)$", clause, re.IGNORECASE)
    if grouped_or:
        return Binary(
            "∨",
            _parse_clause(grouped_or.group(1), table),
            _parse_clause(grouped_or.group(2), table),
        )

    # 7. Grouped "both A and B" / inclusive "either A or B"
    both_match = re.match(r"^both\s+(.+?)\s+and\s+(.+)$", clause, re.IGNORECASE)
    if both_match:
        return Binary(
            "∧",
            _parse_clause(both_match.group(1), table),
            _parse_clause(both_match.group(2), table),
        )

    either_match = re.match(r"^either\s+(.+?)\s+or\s+(.+)$", clause, re.IGNORECASE)
    if either_match:
        return Binary(
            "∨",
            _parse_clause(either_match.group(1), table),
            _parse_clause(either_match.group(2), table),
        )

    # 8. Flat "and" / "or" (reject mixing both without explicit grouping)
    has_and = bool(re.search(r"\band\b", clause, re.IGNORECASE))
    has_or = bool(re.search(r"\bor\b", clause, re.IGNORECASE))
    if has_and and has_or:
        raise _UnsupportedSentence("Ambiguous mix of 'and' and 'or' without grouping.")

    if has_and:
        parts = [p.strip(" ,") for p in re.split(r"\s*,\s*and\s+|\s+and\s+", clause, flags=re.IGNORECASE)]
        if any(not p for p in parts):
            raise _UnsupportedSentence("Incomplete 'and' clause.")
        node = _parse_clause(parts[0], table)
        for part in parts[1:]:
            node = Binary("∧", node, _parse_clause(part, table))
        return node

    if has_or:
        parts = [p.strip(" ,") for p in re.split(r"\s*,\s*or\s+|\s+or\s+", clause, flags=re.IGNORECASE)]
        if any(not p for p in parts):
            raise _UnsupportedSentence("Incomplete 'or' clause.")
        node = _parse_clause(parts[0], table)
        for part in parts[1:]:
            node = Binary("∨", node, _parse_clause(part, table))
        return node

    return _parse_atomic(clause, table)


def english_to_logic(sentence: str) -> ConversionResult:
    """Convert an English sentence to propositional logic using deterministic rules."""
    if not isinstance(sentence, str):
        return make_result("", {}, "unsupported", "rule_based")

    cleaned = _clean_sentence(sentence)
    if not cleaned or cleaned.endswith("?") or ";" in cleaned or '"' in cleaned:
        return make_result(sentence, {}, "unsupported", "rule_based")

    if _UNSUPPORTED_PATTERN.search(cleaned):
        return make_result(sentence, {}, "unsupported", "rule_based")

    table = _PropTable()
    try:
        ast_node = _parse_clause(cleaned, table)
        expression = format_expr(ast_node)
        parse(expression)
    except Exception:
        return make_result(sentence, {}, "unsupported", "rule_based")

    return make_result(sentence, table.propositions, expression, "rule_based")
