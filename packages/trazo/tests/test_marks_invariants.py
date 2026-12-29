"""The preview's marks never change how Pandoc reads a page, on random Markdown.

The seeds are fixed, so a failure repeats; it prints the first block that reads differently.
"""

import json
import random
import re
import subprocess
import unittest
from collections.abc import Iterator
from itertools import zip_longest
from typing import Any

import _support  # noqa: F401

from trazo import edit_diff, preview_blocks

SEEDS = range(40)
PARAGRAPHS = 40
HEADING_ATTRIBUTES = ("data-file", "data-h", "data-auto")
READER = ("pandoc", "--from=markdown", "--to=json")
ITEMS = ("- ", "* ", "+ ", "1. ", "2) ", "(3) ", "#. ", "a. ", "A.  ", "iv. ", "II. ", "A.\t", "(@) ", "(@eq) ", "(@foo-bar) ", "@eq. ", "> ", "- [ ] ", "- [x] ", "E. ")
MARKERS = ("# ", "## ", ":   ", "| ", "    ", "  ", "	", *ITEMS, *ITEMS)
STARTS = ("<div>\n- a\n</div>", "<!-- a note -->", "<!-- a\n- note -->", "<?php x ?>", "\\begin{equation}\nx = 1\n\\end{equation}",
          "\\begin{tabular}{l}\n- a\n1. b\n\\end{tabular}", "$$ x = 1 $$", "< 5", "<br>", "* * *", "---", "| a | b |", "|---|---|",
          "Table: Counts", "::: {.box}\na\n:::", "[^n]: Note", "![Flow](a.png)",
          "<pre>\nraw one\n\n# raw two\n\nraw three\n</pre>", "\\begin{center}\nraw one\n\nraw two\n\nraw three\n\\end{center}",
          "<pre>\n  - raw one\n  + raw two</pre>", "Words <pre>\n  - raw\n  </pre>", "<5% of samples were lost.",
          "The model is:\n  \\begin{equation}\n  y\n  + a\n  \\end{equation}",
          "\\begin{equation}\n  \\begin{aligned}\n  x\n  \\end{aligned}\n  + z\n  \\end{equation}")
WORDS = ("cohort", "patients", "E. coli", "3 < 5", "*risk*", "**major**", "_it_", "`x_1`", "$x_1$", "[@smith2020]", "@smith2020",
         "[-@smith2020]", "\\*", "\\\\", "H~2~O", "[a link](b_c)", "<sub>2</sub>", "<b>coli</b>", "`\\begin{a}`", "(n=12)",
         "p<0.05", "3.5", "10%", "it's", "2 - 3", "\\LaTeX{}")
EDITS = ("new", "two words", "(n=12)", "3.5", "10%", "\\*", "it's")


def line(rng: random.Random) -> str:
    many = rng.choice((0, 0, 0, 1, 1, 2, 3))
    start = "".join(rng.choices(ITEMS, k=many) if many > 1 else rng.choices(MARKERS, k=many))
    if "#" not in start and rng.random() < 0.25:
        return start + rng.choice(STARTS)
    text = start + " ".join(rng.choices(WORDS, k=rng.randint(1, 7)))
    # Pandoc takes a bracket on the next line as the locator of a citation that ends a heading.
    return f"{text} end" if "#" in start else text


def paragraph(rng: random.Random) -> str:
    return "\n".join(line(rng) for _ in range(rng.choice((1, 1, 1, 2, 2, 3))))


def edited(rng: random.Random, paragraphs: list[str]) -> list[str]:
    """New paragraphs, and words changed in the others."""
    out = []
    for text in paragraphs:
        if rng.random() < 0.3:
            words = re.split(r"(?<=[ \n])", text)
            at = rng.randrange(len(words))
            word, space = words[at].rstrip(), words[at][len(words[at].rstrip()):]
            kinds = (f"{rng.choice(EDITS)}{space}", f"{word} {rng.choice(EDITS)}{space}", "")
            words[at] = rng.choice(kinds if space == " " else kinds[:2])
            text = "".join(words)
        out.append(text)
        if rng.random() < 0.1:
            out.append(paragraph(rng))
    return out


def pandoc(text: str) -> list[Any]:
    run = subprocess.run(READER, input=text, capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    return json.loads(run.stdout)["blocks"]


def without_marks(node: Any) -> Any:
    """The tree as if no mark had been written, with the text between spaces in one piece."""
    if isinstance(node, dict):
        if node.get("t") == "Header":
            level, (name, classes, attributes), text = node["c"]
            attributes = [pair for pair in attributes if pair[0] not in HEADING_ATTRIBUTES]
            node = {"t": "Header", "c": [level, [name, [c for c in classes if c != "pv-head"], attributes], text]}
        return {key: without_marks(value) for key, value in node.items()}
    if not isinstance(node, list):
        return node
    out: list[Any] = []
    for item in unwrapped(node):
        item = without_marks(item)
        if item == {"t": "Para", "c": []}:
            continue
        if isinstance(item, dict) and item.get("t") == "Str" and out and isinstance(out[-1], dict) and out[-1].get("t") == "Str":
            out[-1] = {"t": "Str", "c": out[-1]["c"] + item["c"]}
        else:
            out.append(item)
    return out


def unwrapped(items: list[Any]) -> Iterator[Any]:
    for item in items:
        kind = item.get("t") if isinstance(item, dict) else None
        classes = item["c"][0][1] if kind == "Span" else []
        if any(name.startswith("pv-") for name in classes):
            if "pv-edit-del" not in classes:
                yield from unwrapped(item["c"][1])
        else:
            yield item


class MarksInvariants(unittest.TestCase):
    def assert_reads_the_same(self, text: str, marked: str) -> None:
        plain, page = without_marks(pandoc(text)), without_marks(pandoc(marked))
        for before, after in zip_longest(plain, page):
            self.assertEqual(before, after)

    def test_writing_marks_leave_the_page_as_it_was(self) -> None:
        for seed in SEEDS:
            rng = random.Random(seed)
            text = "\n\n".join(paragraph(rng) for _ in range(PARAGRAPHS)) + "\n"
            with self.subTest(seed=seed):
                self.assert_reads_the_same(text, edit_diff.with_marks(text, preview_blocks.marks(text, "a.md")))

    def test_edit_marks_leave_the_page_as_it_was(self) -> None:
        for seed in SEEDS:
            rng = random.Random(seed)
            reviewed = [paragraph(rng) for _ in range(PARAGRAPHS)]
            text = "\n\n".join(edited(rng, reviewed)) + "\n"
            with self.subTest(seed=seed):
                self.assert_reads_the_same(text, edit_diff.marked(text, edit_diff.edits("\n\n".join(reviewed) + "\n", text)))


if __name__ == "__main__":
    unittest.main()
