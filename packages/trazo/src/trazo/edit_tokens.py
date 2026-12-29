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


def partners(words: list[str], seps: list[str]) -> dict[int, int]:
    """For each mark of a pair, the place of the other one. A formula and code hold no pairs of their own."""
    later: dict[int, int] = {}
    seen: dict[str, int] = {}
    for i in range(len(words) - 1, -1, -1):
        if words[i] in seen:
            later[i] = seen[words[i]]
        seen[words[i]] = i
    out: dict[int, int] = {}
    opened: list[int] = []
    i = 0
    while i < len(words):
        mark = words[i]
        end = later.get(i, i)
        if mark[0] in "`$" and _is_verbatim(words, seps, (i, end)):
            out[i], out[end] = end, i
            i = end
        elif mark in _BRACKETS or mark in _BRACKETS.values() or mark[0] in "*~\"":
            start = next((k for k in reversed(opened) if _BRACKETS.get(words[k], words[k]) == mark), None)
            if start is not None and (mark in _CLOSING or not seps[i]):
                out[start], out[i] = i, start
                opened.remove(start)
            elif mark in _BRACKETS or (mark not in _CLOSING and not seps[i + 1]):
                opened.append(i)
        i += 1
    return out


def _is_verbatim(words: list[str], seps: list[str], span: Range) -> bool:
    """Whether the text between two equal marks is a formula or code, by Pandoc's rules: `$5 and $10` are prices.
    So is the `$5` of `**$5** or **$x$**`, which Pandoc reads as a formula."""
    start, end = span
    if start == end or words[start] != "$":
        return start < end
    if seps[start + 1] or seps[end] or (end + 1 < len(words) and not seps[end + 1] and words[end + 1][0].isdigit()):
        return False
    return not words[start + 1][0].isdigit() or is_word(words[end - 1]) or words[end - 1] in _CLOSING


def closed(pairs: dict[int, int], span: Range) -> bool:
    """Whether no pair of marks has only one of them in the span."""
    return all(span[0] <= pairs.get(i, i) < span[1] for i in range(*span))


def runs(words: list[str], seps: list[str]) -> list[Range]:
    """The runs of items with no space between them."""
    cuts = [0, *(k for k in range(1, len(words)) if seps[k]), len(words)]
    return list(pairwise(cuts)) if words else []


def pieces(words: list[str], seps: list[str], pairs: dict[int, int]) -> list[Range]:
    """The runs, with a formula, a bold span or a bracket that has spaces as one."""
    parts = runs(words, seps)
    out: list[Range] = []
    at = 0
    while at < len(parts):
        start, end = parts[at]
        last = at
        reach = max(pairs.get(i, i) for i in range(start, end))
        while reach >= parts[last][1] and last + 1 < min(len(parts), at + _LONGEST_SPAN):
            last += 1
            reach = max(reach, *(pairs.get(i, i) for i in range(*parts[last])))
        if reach < parts[last][1]:
            at = last
        out.append((start, parts[at][1]))
        at += 1
    return out


def _atoms(words: list[str], pairs: dict[int, int]) -> list[Range]:
    """The formulas, code, links and citations: what is one thing whatever its spaces."""
    out: list[Range] = []
    for start, end in pairs.items():
        if start > end:
            continue
        if words[start][0] in "`$" or words[start] in ("\\(", "\\[") or (words[start] == "[" and "@" in words[start:end]):
            out.append((start, end + 1))
        elif words[end : end + 2] == ["]", "("] and end + 1 in pairs:
            out.append((start, pairs[end + 1] + 1))
    return out


def units(words: list[str], seps: list[str]) -> list[tuple[Range, bool]]:
    """What an author writes as one, and whether it is several words of text: each pair of marks with its text,
    and each run without the marks of a longer pair."""
    pairs = partners(words, seps)
    atoms = _atoms(words, pairs)
    tight = list(seps)
    inside: set[int] = set()
    for start, end in atoms:
        tight[start + 1 : end] = [""] * (end - start - 1)
        inside.update(range(start + 1, end - 1))
    spans = [*atoms, *((start, end + 1) for start, end in pairs.items() if start < end and start not in inside)]
    for start, end in runs(words, tight):
        if not closed(pairs, (start, end)):
            while start < end and not start <= pairs.get(start, start) < end:
                start += 1
            while start < end and (words[end - 1] in _CLOSING or not start <= pairs.get(end - 1, end - 1) < end):
                end -= 1
        if start < end and closed(pairs, (start, end)):
            spans.append((start, end))
    return [((start, end), any(tight[start + 1 : end])) for start, end in spans]


def ends_text(words: list[str], seps: list[str], pairs: dict[int, int]) -> list[bool]:
    """For each item, whether a space may follow it: not after an opening mark, nor after a sign inside a word."""
    out: list[bool] = []
    ended = True
    for i in range(len(words) - 1, -1, -1):
        mark = words[i]
        last = i + 1 == len(words) or bool(seps[i + 1]) or (ended and not is_word(words[i + 1]))
        ended = is_word(mark) or mark in _CLOSING or (pairs[i] < i if i in pairs else i > 0 and not seps[i] and last)
        out.append(ended)
    return out[::-1]


def opens(mark: str, ends: bool) -> bool:
    return mark in _BRACKETS or (not ends and (mark[0] in _PAIRED or mark == "'"))
