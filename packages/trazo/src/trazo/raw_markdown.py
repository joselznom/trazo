"""Where Pandoc does not read a line of Markdown as prose: list markers, rules and raw content."""

import re

from .preview_edits import closing

# Citations: a span may hold one whole, never cut one or sit inside its brackets.
CITATION = re.compile(r"\[[^\[\]]*@[^\[\]]*\]|@[\w:.#$%&+?<>~/-]*\w(?: \[[^\[\]]*\](?![(\[{]))?")
# One capital, a period and one space are prose to Pandoc: `E. coli`, and not `II. Next`.
# A marker has one reading here, so a pattern that repeats it cannot backtrack.
MARKER = (r"(?![A-Z]\. \S)(?:[-*+]|\(?\d+[.)]|\(?#[.)]|\(?@(?:[\w-]*\w)?[.)]|\(?[A-Za-z][.)]"
          r"|\(?[ivxlcdmIVXLCDM]{2,}[.)])")
RULE = re.compile(r"[ \t]{0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})\r?")
NO_BLOCK_MARK = re.compile(rf"!\[|<[A-Za-z!/?]|\\begin[ \t]*\{{|:::|Table:|:\s|\[\^|\$\$|(?:{MARKER}|\[[ xX]\])(?:\s|$)|(?:[-*_][ \t]*){{3,}}\r?$")
SETEXT = re.compile(r"[ \t]*(?:=+|-+)[ \t\r]*")
# A figure alone in its paragraph, which text beside it would make an image in a line.
FIGURE = re.compile(r"!\[.*[)\]}][ \t\r]*")
EDGE = re.compile(r"<(/?)(pre|script|style|textarea)(?![\w-])[ \t]*>?|\\(begin|end)[ \t]*(\{[^{}\n]*\})", re.I)


def beside_figure(line: str, at: int) -> bool:
    """Whether `at` is outside the caption of a figure that is all `line` has."""
    return bool(FIGURE.fullmatch(line)) and not 0 < at <= (closing(line, 1, "[", "]") or 0)


def raw_spans(text: str) -> list[tuple[int, int]]:
    """Each TeX environment and tag like <pre> of `text`, to where it closes. Pandoc
    reads one that never closes as prose, so it has no span."""
    found: list[tuple[int, int]] = []
    opened: list[tuple[str, int]] = []
    for edge in EDGE.finditer(text):
        slash, tag, command, environment = edge.groups()
        name = tag.lower() if tag else environment
        if not slash and command != "end":
            opened.append((name, edge.start()))
        elif name in (other for other, _ in opened):
            while opened[-1][0] != name:
                opened.pop()
            start = opened.pop()[1]
            while found and found[-1][0] > start:
                found.pop()
            found.append((start, edge.end()))
    return found
