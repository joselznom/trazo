"""The width of a text in a Pandoc grid table, whose columns are places in a line."""

from __future__ import annotations

import re
import unicodedata

# Code (closed by as many ` as opened it), an escaped character, math as Pandoc
# recognizes it, or a character outside ASCII and Latin-1.
SPAN_OR_CHARACTER = re.compile(
    r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|\\[!-~]|\$\$.+?\$\$|\$(?=\S)(?:\\.|[^$\\])*(?<=\S)\$(?!\d)|[^\x00-\xff]")


def grid_text(text: str) -> str:
    """The text with a character reference for each character whose width depends on the version
    of Unicode: Python and Pandoc may know different ones. Code and math keep their characters."""
    def reference(found: re.Match[str]) -> str:
        part = found[0]
        if len(part) > 1 or (part <= "\uffff" and unicodedata.category(part) != "Cn"):
            return part
        return f"&#x{ord(part):X};"
    return SPAN_OR_CHARACTER.sub(reference, text)


def display_width(text: str) -> int:
    """Columns the text takes in the grid (wide characters count 2)."""
    return sum(0 if unicodedata.category(ch) in ("Mn", "Me", "Cf") else
               2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in grid_text(text))


def pad(text: str, width: int) -> str:
    return grid_text(text) + " " * (width - display_width(text))
