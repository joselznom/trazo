"""Which parts of a Markdown text are code or comments, as Pandoc reads them.

The rules follow codeBlockFenced, attributes and code in Pandoc's Markdown reader.
"""

import re
from bisect import bisect_left, bisect_right
from collections.abc import Callable, Iterator
from itertools import accumulate

TABLE_ROW = re.compile(r"^\s*(\||\+[-=:+])")
# An inline code span: a run of backticks up to the same run, within a paragraph.
CODE_SPAN = re.compile(r"(?P<run>`+)(?!`)(?:(?!\n[ \t\r]*\n)[\s\S])*?(?<!`)(?P=run)(?!`)")
COMMENT = re.compile(r"<!--[\s\S]*?(?:-->|$)")
ESCAPE_CODE_OR_COMMENT = re.compile(rf"\\[^\w\s]|(?P<code>{CODE_SPAN.pattern})|(?P<comment><!--)")
# A fence takes a language and attributes, or a raw format; any other text makes it no fence.
ATTRIBUTE = r"""(?:\#[\w.:-]+|\.[^\W\d_][\w.:-]*|[^\W\d_][\w.:-]*=(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|(?:\\.|[^\s}"'\\])*)|-)(?=[\s}])\s*"""
OPENING_FENCE = re.compile(rf"^\s*(`{{3,}}|~{{3,}})(?![`~])[^\S\n]*(?:\{{\s*=[\w-]+\s*\}}|[^\s`{{}}]*[^\S\n]*(?:\{{\s*(?:{ATTRIBUTE})*\}})?)\s*$")
OPENS_ATTRIBUTES = re.compile(r"^\s*(?:`{3,}|~{3,})[^\S\n]*[^\s`{}]*[^\S\n]*\{")
CLOSING_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*$")
INDENTED = re.compile(r"^( {4}|\t)")
CONTAINER = re.compile(r"^\s*(?:[-*+:~]|\(?(?:\d+|[A-Za-z]|[ivxlcdmIVXLCDM]+|#|@[\w-]*)[.)]|\[\^[^\]]+\]:)(?:\s|$)")


def indentation(lines: list[str]) -> list[tuple[bool, bool]]:
    """For each line, whether a list item, a definition or a footnote holds it, whose text is indented,
    and whether it is code because of its own indentation."""
    held = code = False
    states = []
    for i, line in enumerate(lines):
        after_blank = i == 0 or not lines[i - 1].strip()
        if CONTAINER.match(line):
            held = True
        elif after_blank and line.strip() and not line[0].isspace():
            held = False
        code = not held and bool(INDENTED.match(line)) and (after_blank or code)
        states.append((held, code))
    return states


def opening_fence(lines: list[str], at: int) -> tuple[int, str] | None:
    """The last line and the marks of the fence that line `at` starts, whose attributes may take several lines."""
    if not OPENS_ATTRIBUTES.match(lines[at]):
        opening = OPENING_FENCE.match(lines[at])
        return (at, opening[1]) if opening else None
    text = ""
    for last in range(at, len(lines)):
        if not lines[last].strip():
            break
        text += lines[last].rstrip("\r\n") + "\n"
        if "}" in lines[last] and (opening := OPENING_FENCE.match(text)):
            return last, opening[1]
    return None


def fence_finder(lines: list[str]) -> Callable[[int], tuple[int, int] | None]:
    """A function: the first and last line of the first fenced code block from a line on, or None.
    As Pandoc reads them: a fence nothing closes is text, and one indented like code is code unless
    a list item, a definition or a footnote holds it. The lines asked for never go back."""
    openings, closings = [], []
    for i, (line, (held, _)) in enumerate(zip(lines, indentation(lines))):
        indented = bool(INDENTED.match(line))
        if closing := CLOSING_FENCE.match(line):
            closings.append((i, closing[1], indented))
        if (held or not indented) and (opening := opening_fence(lines, i)):
            openings.append((i, *opening, held))
    at = 0
    reached: dict[tuple[str, bool], int] = {}  # reached: how far the closings were read for each kind of opening

    def find(start: int) -> tuple[int, int] | None:
        nonlocal at
        while at < len(openings):
            first, opened, run, held = openings[at]
            if first >= start:
                n = reached.get((run, held), 0)
                while n < len(closings) and not (closings[n][0] > opened and closings[n][1].startswith(run)
                                                 and (held or not closings[n][2])):
                    n += 1
                reached[run, held] = n
                if n < len(closings):
                    return first, closings[n][0]
            at += 1
        return None

    return find


def line_starts(lines: list[str]) -> list[int]:
    return list(accumulate(map(len, lines), initial=0))


def marked_spans(text: str, lines: list[str]) -> Iterator[tuple[int, int, str]]:
    """The (start, end, kind) of each "fence", "code" span and "comment" of `text`, whose lines are `lines`.
    Code that names a comment mark starts no comment, and a comment starts no code."""
    starts, find, states = line_starts(lines), fence_finder(lines), indentation(lines)

    def one_block(start: int, end: int) -> bool:
        """Whether no list item or table row starts between the lines of a span, and it starts in no indented code."""
        at, last = bisect_right(starts, start) - 1, bisect_left(starts, end)
        held, code = states[at]
        return last == at + 1 or not code and not any(
            TABLE_ROW.match(line) or (held and CONTAINER.match(line)) for line in lines[at + 1:last])

    at = line = 0
    match = ESCAPE_CODE_OR_COMMENT.search(text)
    while line < len(lines):
        first, last = find(line) or (len(lines), len(lines) - 1)
        # One that starts before a fence may run past it, which then is no fence.
        while match := match and (match if match.start() >= at else ESCAPE_CODE_OR_COMMENT.search(text, at)):
            if match.start() >= starts[first]:
                break
            at = match.end()
            if match["comment"]:
                closed = text.find("-->", match.start())
                at = closed + 3 if closed >= 0 else len(text)
                yield match.start(), at, "comment"
            elif match["code"]:
                if one_block(match.start(), at):
                    yield match.start(), at, "code"
                else:
                    at = match.end("run")
        if at > starts[first]:
            line = bisect_left(starts, at)
            continue
        if last >= first:
            yield starts[first], starts[last + 1], "fence"
        line, at = last + 1, starts[last + 1]


def blank(text: str, *kinds: str) -> str:
    """`text` with its spans of these kinds (see marked_spans) blanked, offsets and lines kept."""
    pieces, at = [], 0
    for start, end, kind in marked_spans(text, text.splitlines(keepends=True)):
        if kind in kinds:
            pieces += [text[at:start], re.sub(r"[^\n]", " ", text[start:end])]
            at = end
    return "".join(pieces) + text[at:]


def code_by_line(lines: list[str]) -> tuple[set[int], dict[int, list[tuple[int, int]]]]:
    """The numbers of the lines in fenced code, and line number -> the (start, end) in it of each
    code span that goes over several lines."""
    ended = lines if any(line.endswith("\n") for line in lines) else [line + "\n" for line in lines]
    text, starts = "".join(ended), line_starts(ended)
    fenced: set[int] = set()
    over_lines: dict[int, list[tuple[int, int]]] = {}
    for start, end, kind in marked_spans(text, ended):
        first, last = bisect_right(starts, start) - 1, bisect_left(starts, end)
        if kind == "fence":
            fenced.update(range(first, last))
        elif kind == "comment":  # it may hold examples too
            find, at = fence_finder(lines[first:last]), 0
            while block := find(at):
                at = block[1] + 1
                fenced.update(range(first + block[0], first + at))
        elif last > first + 1:
            for i in range(first, last):
                over_lines.setdefault(i, []).append((max(start - starts[i], 0), min(end - starts[i], len(lines[i]))))
    return fenced, over_lines


def fenced_lines(lines: list[str]) -> Iterator[tuple[str, bool]]:
    """Yield lines with whether a fenced code block holds them."""
    fenced, _ = code_by_line(lines)
    return ((line, i in fenced) for i, line in enumerate(lines))


def code_lines(lines: list[str]) -> Iterator[tuple[str, bool]]:
    """Yield lines with whether they start in code: a fenced block, or a code span from the line before."""
    fenced, over_lines = code_by_line(lines)
    inside = {i for i, parts in over_lines.items() if parts[0][0] == 0 and i - 1 in over_lines
              and over_lines[i - 1][-1][1] == len(lines[i - 1])}
    return ((line, i in fenced or i in inside) for i, line in enumerate(lines))
