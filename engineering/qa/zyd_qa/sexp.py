"""Exact S-expression parser for KiCad files (.kicad_sch, .kicad_pcb, .kicad_dru, .kicad_mod)."""
from __future__ import annotations

from typing import Any, List, Optional, Tuple, Union

SExpAtom = str
SExpNode = Union[SExpAtom, List["SExpNode"]]


class SExpParseError(ValueError):
    """Raised when KiCad S-expression input is syntactically malformed."""


def tokenize(text: str) -> List[Tuple[str, str]]:
    """Tokenize S-expression text into (kind, value) tuples: 'LP', 'RP', 'STR', 'ATOM'."""
    tokens: List[Tuple[str, str]] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch in " \t\r\n":
            i += 1
            continue
        if ch == "#":
            # Line comment (used in .kicad_dru)
            nl = text.find("\n", i)
            if nl == -1:
                break
            i = nl + 1
            continue
        if ch == "(":
            tokens.append(("LP", "("))
            i += 1
            continue
        if ch == ")":
            tokens.append(("RP", ")"))
            i += 1
            continue
        if ch == '"':
            i += 1
            buf: List[str] = []
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    nxt = text[i + 1]
                    if nxt == "n":
                        buf.append("\n")
                    elif nxt == "r":
                        buf.append("\r")
                    elif nxt == "t":
                        buf.append("\t")
                    else:
                        buf.append(nxt)
                    i += 2
                elif c == '"':
                    i += 1
                    break
                else:
                    buf.append(c)
                    i += 1
            else:
                raise SExpParseError("Unterminated quoted string in S-expression")
            tokens.append(("STR", "".join(buf)))
            continue
        start = i
        while i < n and text[i] not in " \t\r\n()\"#":
            i += 1
        tokens.append(("ATOM", text[start:i]))
    return tokens


def parse_sexp_all(text: str) -> List[SExpNode]:
    """Parse one or more top-level S-expression forms (e.g. .kicad_dru files)."""
    tokens = tokenize(text)
    stack: List[List[SExpNode]] = [[]]
    for kind, val in tokens:
        if kind == "LP":
            new_list: List[SExpNode] = []
            stack[-1].append(new_list)
            stack.append(new_list)
        elif kind == "RP":
            if len(stack) == 1:
                raise SExpParseError("Unexpected closing parenthesis ')'")
            stack.pop()
        else:
            stack[-1].append(val)
    if len(stack) != 1:
        raise SExpParseError(f"Unclosed parenthesis in S-expression (depth={len(stack) - 1})")
    return stack[0]


def parse_sexp(text: str) -> List[Any]:
    """Parse a single root S-expression form (e.g. .kicad_sch or .kicad_pcb)."""
    forms = parse_sexp_all(text)
    if not forms or not isinstance(forms[0], list):
        raise SExpParseError("Expected a root S-expression list")
    return forms[0]


def is_tag(node: Any, tag: str) -> bool:
    return isinstance(node, list) and len(node) > 0 and node[0] == tag


def find_children(node: List[Any], tag: str) -> List[List[Any]]:
    return [c for c in node[1:] if is_tag(c, tag)]


def find_first(node: List[Any], tag: str) -> Optional[List[Any]]:
    for c in node[1:]:
        if is_tag(c, tag):
            return c
    return None


def get_scalar(node: List[Any], tag: str, default: Optional[str] = None) -> Optional[str]:
    child = find_first(node, tag)
    if child is not None and len(child) >= 2 and isinstance(child[1], str):
        return child[1]
    return default


def get_properties(node: List[Any]) -> dict:
    props = {}
    for p in find_children(node, "property"):
        if len(p) >= 3 and isinstance(p[1], str) and isinstance(p[2], str):
            props[p[1]] = p[2]
    return props


def parse_xy(node: Optional[List[Any]]) -> Optional[Tuple[float, float]]:
    if node is None or len(node) < 3:
        return None
    try:
        return (float(node[1]), float(node[2]))
    except (TypeError, ValueError):
        return None


def parse_at(node: Optional[List[Any]]) -> Optional[Tuple[float, float, float]]:
    if node is None or len(node) < 3:
        return None
    try:
        x = float(node[1])
        y = float(node[2])
        rot = float(node[3]) if len(node) >= 4 and isinstance(node[3], str) else 0.0
        return (x, y, rot)
    except (TypeError, ValueError):
        return None
