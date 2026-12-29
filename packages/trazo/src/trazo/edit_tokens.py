"""The words and marks of a Markdown line, and which of them belong together."""

from __future__ import annotations

import re
from itertools import pairwise

WORD_RE = re.compile(r"\\(?:[A-Za-z]+|\S)|[\w\u0300-\u036f]+(?:['’][\w\u0300-\u036f]+)*|\*+|~+|`+|\$+|[^\w\s]")
LINE_RE = re.compile(r"[^\r\n]*\S[^\r\n]*")

_BRACKETS = {"(": ")", "[": "]", "{": "}", "\\(": "\\)", "\\[": "\\]", "\\{": "\\}"}
_CLOSING = frozenset([*_BRACKETS.values(), *",.;:!?%"])
_PAIRED = frozenset("*~`$\"")
_LONGEST_SPAN = 40

Range = tuple[int, int]


def is_word(token: str) -> bool:
    return token[0].isalnum() or token[0] == "_" or (token[0] == "\\" and token[1:].isalpha())


def is_pair_mark(token: str) -> bool:
    return token[0] in _PAIRED or token in _BRACKETS or token in _BRACKETS.values()


def split_tokens(text: str, pattern: re.Pattern[str]) -> tuple[list[str], list[str]]:
    items: list[str] = []
    seps: list[str] = []
    at = 0
    for match in pattern.finditer(text):
        seps.append(text[at : match.start()])
        items.append(match.group(0))
        at = match.end()
    seps.append(text[at:])
    return items, seps


def _left_open(words: list[str], seps: list[str], span: Range) -> list[str]:
    """The marks still needed to close every pair that opens in the span, or the one that closes nothing."""
    start, end = span
    opened: list[str] = []
    for i in range(start, end):
        mark = words[i]
        verbatim = next((other for other in opened if other[0] in "`$"), mark)
        if is_word(mark) or mark != verbatim:
            continue
        loose = mark[0] == "`" or mark == "$$"
        after_text = i > start and not seps[i]
        before_text = i + 1 < end and not seps[i + 1]
        price = mark == "$" and before_text and words[i + 1][0].isdigit()
        if mark in opened and (loose or mark in _CLOSING or (after_text and not price)):
            opened.remove(mark)
        elif mark in _BRACKETS:
            opened.append(_BRACKETS[mark])
        elif mark in _BRACKETS.values():
            return [mark]
        elif mark[0] in _PAIRED and (loose or before_text):
            opened.append(mark)
    return opened


def closed(words: list[str], seps: list[str], span: Range) -> bool:
    """Whether every pair of marks that opens in the span also closes in it. The `$` of a price opens nothing."""
    opened = _left_open(words, seps, span)
    at = span[0]
    return not opened or (opened == ["$"] and words[at] == "$" and words[at + 1][0].isdigit())


def pieces(words: list[str], seps: list[str]) -> list[Range]:
    """The runs of items with no space between them; a formula, a bold span or a bracket is one run."""
    cuts = [0, *(k for k in range(1, len(words)) if seps[k]), len(words)]
    runs = list(pairwise(cuts)) if words else []
    out: list[Range] = []
    at = 0
    while at < len(runs):
        start = runs[at][0]
        ends = (k for k in range(at, min(len(runs), at + _LONGEST_SPAN)) if not _left_open(words, seps, (start, runs[k][1])))
        at = next(ends, at)
        out.append((start, runs[at][1]))
        at += 1
    return out


def ends_text(words: list[str], seps: list[str]) -> list[bool]:
    """For each item, whether a space may follow it: not after an opening mark."""
    out: list[bool] = []
    for i, mark in enumerate(words):
        attached = i > 0 and not seps[i] and out[-1]
        out.append(is_word(mark) or mark in _CLOSING or (attached and (mark[0] in _PAIRED or mark == "'")))
    return out


def opens(mark: str, ends: bool) -> bool:
    return mark in _BRACKETS or (not ends and (mark[0] in _PAIRED or mark == "'"))
