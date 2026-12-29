"""Where Pandoc does not read a line of Markdown as prose: list markers, rules and raw content."""

import re

# One capital, a period and one space are prose to Pandoc: `E. coli`, and not `II. Next`.
# A marker has one reading here, so a pattern that repeats it cannot backtrack.
MARKER = (r"(?![A-Z]\. \S)(?:[-*+]|\(?\d+[.)]|\(?#[.)]|\(?@(?:[\w-]*\w)?[.)]|\(?[A-Za-z][.)]"
          r"|\(?[ivxlcdmIVXLCDM]{2,}[.)])")
RULE = re.compile(r"[ \t]{0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})\r?")
NO_BLOCK_MARK = re.compile(rf"!\[|<[A-Za-z!/?]|\\begin\{{|:::|Table:|:\s|\[\^|\$\$|(?:{MARKER}|\[[ xX]\])(?:\s|$)|(?:[-*_][ \t]*){{3,}}\r?$")
SETEXT = re.compile(r"[ \t]*(?:=+|-+)[ \t\r]*")
# A figure alone in its paragraph, which text beside it would make an image in a line.
FIGURE = re.compile(r"!\[.*\]\([^()]*\)(?:\{[^{}]*\})?[ \t\r]*")
OPENING = re.compile(r"<(pre|script|style|textarea)\b|\\begin\{([^{}\n]*)\}", re.I)


def raw_spans(text: str) -> list[tuple[int, int]]:
    """Each TeX environment and tag like <pre> of `text`, to where it closes. Pandoc
    reads one that never closes as prose, so it has no span."""
    found: list[tuple[int, int]] = []
    for opening in OPENING.finditer(text):
        if found and opening.start() < found[-1][1]:
            continue
        tag, environment = opening.groups()
        name = re.escape(tag or environment)
        edges = (re.compile(rf"(<{name}\b)|</{name}\s*>", re.I) if tag
                 else re.compile(rf"(\\begin\{{{name}\}})|\\end\{{{name}\}}"))
        depth = 0
        for edge in edges.finditer(text, opening.start()):
            depth += 1 if edge[1] else -1
            if not depth:
                found.append((opening.start(), edge.end()))
                break
    return found
