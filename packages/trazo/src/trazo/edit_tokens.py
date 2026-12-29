"""The words and marks of a Markdown line, and which of them belong together."""

from __future__ import annotations

import re
from itertools import pairwise

WORD_RE = re.compile(r"\\(?:[A-Za-z]+|\S)|[\w\u0300-\u036f]+(?:['’][\w\u0300-\u036f]+)*|\*+|~+|`+|\$+|[^\w\s]")
LINE_RE = re.compile(r"[^\r\n]*\S[^\r\n]*")

_BRACKETS = {"(": ")", "[": "]", "{": "}", "\\(": "\\)", "\\[": "\\]", "\\{": "\\}", "“": "”", "«": "»"}
_PAIRS = {**_BRACKETS, "‘": "’"}
PUNCTUATION = frozenset(",.;:!?")
_CLOSING = frozenset([*_BRACKETS.values(), *PUNCTUATION, "%"])
_SAME_MARK = frozenset("*~`$\"'")
_LONGEST_SPAN = 40

Range = tuple[int, int]


def is_word(token: str) -> bool:
    return token[0].isalnum() or token[0] == "_" or (token[0] == "\\" and token[1:].isalpha())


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
        elif mark in _PAIRS or mark in _PAIRS.values() or mark[0] in "*~\"'":
            start = next((k for k in reversed(opened) if _PAIRS.get(words[k], words[k]) == mark), None)
            if start is not None and (mark in _CLOSING or not _starts(words, seps, i)):
                out[start], out[i] = i, start
                opened.remove(start)
            elif mark in _PAIRS or (mark not in _PAIRS.values() and not seps[i + 1] and (mark != "'" or _starts(words, seps, i))):
                opened.append(i)
        i += 1
    return out


def _starts(words: list[str], seps: list[str], at: int) -> bool:
    """Whether the item starts a word: after a space, or after marks that open there."""
    while at > 0 and not seps[at] and words[at - 1][0] in _SAME_MARK:
        at -= 1
    return at == 0 or bool(seps[at]) or words[at - 1] in _PAIRS


def _is_verbatim(words: list[str], seps: list[str], span: Range) -> bool:
    """Whether the text between two equal marks is a formula or code, by Pandoc's rules: `$5 and $10` are prices.
    So is the `$5` of `**$5** or **$x$**`, which Pandoc reads as a formula."""
    start, end = span
    if start == end or words[start] != "$":
        return start < end
    if seps[start + 1] or seps[end] or (end + 1 < len(words) and not seps[end + 1] and words[end + 1][0].isdigit()):
        return False
    return not words[start + 1][0].isdigit() or not _starts(words, seps, end)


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


def _atoms(words: list[str], seps: list[str], pairs: dict[int, int]) -> list[Range]:
    """The formulas, code, links and citations: what is one thing whatever its spaces."""
    out: list[Range] = []
    for start, end in pairs.items():
        if start > end:
            continue
        if words[start][0] in "`$" or words[start] in ("\\(", "\\[") or (words[start] == "[" and "@" in words[start:end] and "[" not in words[start + 1 : end]):
            out.append((start, end + 1))
        elif words[end : end + 2] == ["]", "("] and not seps[end + 1] and end + 1 in pairs:
            out.append((start, pairs[end + 1] + 1))
    return out


def units(words: list[str], seps: list[str]) -> list[tuple[Range, bool]]:
    """What an author writes as one, and whether it is several words of text: each pair of marks with its text,
    and each run, cut at the marks of a longer pair."""
    pairs = partners(words, seps)
    atoms = _atoms(words, seps, pairs)
    tight = list(seps)
    inside: set[int] = set()
    for start, end in atoms:
        tight[start + 1 : end] = [""] * (end - start - 1)
        inside.update(range(start + 1, end - 1))
    spans = [*atoms, *((start, end + 1) for start, end in pairs.items() if start < end and start not in inside)]
    for start, end in runs(words, tight):
        cuts = [k for k in range(start, end) if not start <= pairs.get(k, k) < end]
        for left, right in pairwise([start - 1, *cuts, end]):
            while cuts and left + 1 < right and words[right - 1] in PUNCTUATION:
                right -= 1
            if left + 1 < right:
                spans.append((left + 1, right))
    return [((start, end), any(tight[start + 1 : end])) for start, end in spans]


def without_punctuation(words: list[str]) -> tuple[str, ...]:
    end = len(words)
    while end > 1 and words[end - 1] in PUNCTUATION:
        end -= 1
    return tuple(words[:end])


def shape(words: list[str], pairs: dict[int, int], span: Range) -> list[str]:
    """The marks around the text of a piece, without those inside them."""
    out: list[str] = []
    at = span[0]
    while at < span[1]:
        end = pairs.get(at, at)
        if end > at:
            out.append(words[at])
        at = max(at, end) + 1
    return out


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


def joins_left(words: list[str], seps: list[str], pairs: dict[int, int]) -> list[bool]:
    """For each item, whether it goes right after the text before it: a closing mark, or a sign written so."""
    ends = ends_text(words, seps, pairs)
    return [
        not is_word(mark) and mark not in _BRACKETS and pairs.get(i, i) <= i
        and (mark in _CLOSING or i in pairs or (i > 0 and not seps[i] and ends[i - 1]))
        for i, mark in enumerate(words)
    ]
