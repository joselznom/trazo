"""What must hold for the figures, tables and equations of a file under review, on random papers.

The seeds are fixed, so a failure repeats; it prints the texts that broke the rule.
"""

import random
import unittest

import _support  # noqa: F401  (points trazo at the test project before it is imported)
from _random_prose import sentence

from trazo import edit_diff
from trazo.edit_blocks import take_blocks

SEEDS = range(400)
CAPTIONS = ("Old flow of patients.", "Set {A, B}", "Counts per arm", "Risk [95% CI]")


class Block:
    """A figure, table or equation: its source around a caption that is reviewed as text."""

    def __init__(self, rng: random.Random, n: int) -> None:
        self.kind = rng.choice(("figure", "table", "caption-in-table", "math"))
        self.caption, self.version = f"{rng.choice(CAPTIONS)} cap{n}", 0
        self.label = f"id{n}" if rng.random() < 0.7 else ""
        self.name = f"b{n}"

    def text(self) -> str:
        prefix = {"figure": "fig", "math": "eq"}.get(self.kind, "tbl")
        label = f"{{#{prefix}:{self.label}}}" if self.label else ""
        body = f"{self.name}v{self.version}"
        if self.kind == "figure":
            return f"![{self.caption}]({body}.png){label}"
        if self.kind == "math":
            return f"$$ {body} = 1 $$ {label}".rstrip()
        gap = "\n" if self.kind == "table" else ""
        return f"| a | b |\n|---|---|\n| {body} | 2 |\n{gap}Table: {self.caption} {label}".rstrip()

    def body(self) -> str:
        return f"{self.name}v{self.version}"


class BlockInvariants(unittest.TestCase):
    def each_paper(self, check) -> None:
        for seed in SEEDS:
            rng = random.Random(seed)
            prose = [sentence(rng, f"tag{n}") if rng.random() < 0.7 else f"```\nprint(tag{n})\n\nmore(tag{n})\n```"
                     for n in range(rng.randint(1, 4))]
            blocks = [Block(rng, n) for n in range(rng.randint(1, 3))]
            order: list = [*prose, *blocks]
            rng.shuffle(order)
            before = "\n\n".join(p if isinstance(p, str) else p.text() for p in order) + "\n"
            captions = {b.name: b.caption for b in blocks}
            touched = [b for b in blocks if rng.random() < 0.6]
            for block in touched:
                block.version += 1
                if block.kind != "math" and rng.random() < 0.5:
                    block.caption = f"Changed {block.caption}"
            after = "\n\n".join(p if isinstance(p, str) else p.text() for p in order) + "\n"
            with self.subTest(seed=seed, before=before, after=after):
                check(prose, blocks, captions, before, after)

    def test_blocks_come_from_the_file_and_prose_and_code_from_the_review(self):
        def check(prose, blocks, _captions, before, after):
            taken = take_blocks(before, after)
            for block in blocks:
                self.assertIn(block.body(), taken)
            places = [taken.find(part) for part in sorted(prose, key=after.find)]
            self.assertNotIn(-1, places)
            self.assertEqual(places, sorted(places))
            for part in prose:
                changed = after.replace(part, part.replace("tag", "agent"))
                self.assertIn(part, take_blocks(before, changed))
        self.each_paper(check)

    def test_a_changed_caption_stays_pending_and_nothing_else_does(self):
        def check(_prose, blocks, captions, before, after):
            found = edit_diff.edits(take_blocks(before, after), after)
            pending = sorted(b.name for b in blocks if b.caption != captions[b.name])
            self.assertEqual([(e.old, e.new.strip()) for e in found], [("", "Changed")] * len(pending))
        self.each_paper(check)

    def test_only_an_edit_of_code_or_prose_is_pending_when_no_block_changed(self):
        def check(prose, _blocks, _captions, before, _after):
            for part in prose:
                changed = before.replace(part, part.replace("tag", "agent"))
                taken = take_blocks(before, changed)
                self.assertEqual(taken, before)
        self.each_paper(check)


if __name__ == "__main__":
    unittest.main()
