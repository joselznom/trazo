"""What must hold for any two versions of a file under review, on random papers.

The seeds are fixed, so a failure repeats; it prints the texts that broke the rule.
"""

import random
import re
import unittest

import _support  # noqa: F401
from _random_prose import sentence

from trazo import edit_diff
from trazo.edit_merge import merge

SEEDS = range(400)


def squeezed(text: str) -> list[str]:
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if p.strip()]


class Prose:
    """Paragraphs, and the ways an agent or the author changes them."""

    def __init__(self, seed: int) -> None:
        self.rng, self.made = random.Random(seed), 0
        self.paragraphs = [self.paragraph() for _ in range(self.rng.randint(1, 5))]

    def paragraph(self) -> str:
        self.made += 1
        return sentence(self.rng, f"tag{self.made}")

    def text(self, paragraphs: list[str]) -> str:
        return "\n\n".join(paragraphs) + "\n"

    def changed(self, paragraphs: list[str]) -> list[str]:
        out = list(paragraphs)
        for _ in range(self.rng.randint(1, 3)):
            at = self.rng.randrange(len(out))
            words = out[at].split(" ")
            spot = self.rng.randrange(len(words))
            kind = self.rng.choice(("replace", "insert", "delete", "add"))
            self.made += 1
            if kind == "add":
                out.insert(at + self.rng.randint(0, 1), self.paragraph())
                continue
            if kind == "delete" and len(words) > 1:
                del words[spot]
            else:
                words[spot:spot + (kind == "replace")] = [f"new{self.made}", f"more{self.made}"]
            out[at] = " ".join(words)
        return out


class EditInvariants(unittest.TestCase):
    def each_paper(self, check) -> None:
        for seed in SEEDS:
            prose = Prose(seed)
            base = prose.paragraphs
            current = prose.changed(base)
            with self.subTest(seed=seed, base=base, current=current):
                check(prose, base, current)

    def test_accepting_everything_gives_the_file_and_rejecting_everything_the_reviewed_text(self):
        def check(prose, base, current):
            old, new = prose.text(base), prose.text(current)
            found = edit_diff.edits(old, new)
            self.assertEqual(squeezed(edit_diff.accept(old, found)), squeezed(new))
            self.assertEqual(edit_diff.edits(edit_diff.accept(old, found), new), [])
            self.assertEqual(squeezed(edit_diff.reject(new, found)), squeezed(old))
        self.each_paper(check)

    def test_a_paragraph_nobody_changed_has_no_mark(self):
        def check(prose, base, current):
            old, new = prose.text(base), prose.text(current)
            marked = edit_diff.marked(new, edit_diff.edits(old, new))
            for paragraph in set(base) & set(current):
                self.assertIn(paragraph, marked.rstrip("\n").split("\n\n"))
        self.each_paper(check)

    def test_converting_line_endings_is_no_edit(self):
        def check(prose, base, _):
            text = prose.text(base)
            self.assertEqual(edit_diff.edits(text, text.replace("\n", "\r\n")), [])
            self.assertEqual(edit_diff.edits(text.replace("\n", "\r\n"), text), [])
        self.each_paper(check)

    def test_the_authors_own_change_is_reviewed_and_makes_no_words(self):
        def check(prose, base, current):
            after = prose.changed(current)
            reviewed, now, saved = map(prose.text, (base, current, after))
            merged = merge(now, reviewed, saved)
            self.assertLessEqual(set(merged.split()), set(reviewed.split()) | set(saved.split()))
            self.assertEqual(merge(reviewed, reviewed, saved), saved)
            self.assertEqual(merge(now, now, saved), saved)
        self.each_paper(check)

    def test_deleting_a_word_of_a_pending_insertion_accepts_no_other_word(self):
        def check(prose, base, current):
            reviewed, now = prose.text(base), prose.text(current)
            pending = edit_diff.edits(reviewed, now)
            words = set(re.findall(r"new\d+|more\d+", " ".join(e.new for e in pending)))
            for word in (w for e in pending if not e.old for w in re.findall(r"new\d+|more\d+", e.new)):
                saved = re.sub(rf"\b{word}\b ?", "", now)
                merged = merge(now, reviewed, saved)
                left = edit_diff.edits(merged, saved)
                self.assertEqual(squeezed(merged), squeezed(reviewed))
                self.assertLessEqual(words - {word}, set(re.findall(r"\w+", " ".join(e.new for e in left))), (word, saved))
        self.each_paper(check)


    def test_deleting_part_of_a_pending_insertion_keeps_the_reviewed_text_exact(self):
        words = ("risk", "**ratio**", "and", "of", "the", "fell", "[@a]", "3.5")  # few, so they repeat
        for seed in range(4000):
            rng = random.Random(seed)
            start, added, end = (rng.choices(words, k=rng.randint(2, 5)) for _ in range(3))
            at = rng.randrange(len(added))
            left = added[:at] + added[rng.randint(at + 1, len(added)):]
            reviewed, now, saved = (" ".join(start + inside + end) + ".\n" for inside in ([], added, left))
            with self.subTest(seed=seed):
                self.assertEqual(merge(now, reviewed, saved), reviewed)


if __name__ == "__main__":
    unittest.main()
