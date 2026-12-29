"""An author's save next to pending edits: each case has one right reviewed text, compared exactly."""

import random
import time
import unittest
from itertools import product

import _support  # noqa: F401

from trazo.edit_merge import merge

MARKDOWN = ("%s",) * 9 + (
    "**%s**", "(%s)", "`%s`", "$\\alpha_%s$", "\\beta%s", "[@%s]", '"%s"', "%s,", "well-%s", "3.%s",
    "%s%", "*%s*", "[%s](u.md)", "%s's", "%s;", "$x + %s$", "***%s***", "~~%s~~", "H~2~%s",
    "**x%s %s**", "(x%s %s)", "“%s”", "%s’", "%s+", "**%s++**", "95%s°", "$$ x%s $$", "-$5%s", "($5%s)", "$5%s-$6%s", "**$5%s**",
    "**$%s$**", '"**%s**"', "[@x; @%s]", "[x %s](https://doi.org/10.1/%s)", "`x %s`", "\\(x %s\\)", "l'%s",
)
WORDS = (
    "#", "#%", "-#", "+#", "$#", "~#", "<#", "p<#", "n=#", "a#+", "#°", "a#’", "a#'s", "`a#`", "**a#**", "*a#*", "$a#$", "$\\alpha_#$",
    "$x + a#$", "$# + x\\%$", "[@a#]", "[a#](u.md)", "[a#](https://doi.org/10.1/#)", "(a#)", "“a#”", "‘a#’", "'a#'", '"a#"', "x^#^", "H~2~a#",
    "a#/b#", "a#-b#", "a#—b#", "exp(-#)", "$a#^*$", "f(a#)", "\\(a# + x\\)", "`x a#`", "($#)", "**#%**",
)
MARKS = ("()", ("**", "**"), ("*", "*"), '""', "“”", "‘’", "''", ("~~", "~~"), "[]", "«»")
SHOWN = {  # who has the old words, the agent's and the author's: before, ours, theirs, expected
    "agent adds": ("old agent", "old", "old agent", "old"),
    "agent deletes": ("", "old", "", "old"),
    "agent replaces": ("agent", "old", "agent", "old"),
    "author adds": ("old", "old", "old author", "old author"),
    "author deletes": ("old", "old", "", ""),
    "author replaces": ("old", "old", "author", "author"),
    "author replaces the agent's addition": ("old agent", "old", "old author", "old author"),
    "author replaces the agent's replacement": ("agent", "old", "author", "author"),
    "author corrects one word of the agent's addition": ("old span", "old", "old corrected", "old author"),
}


def paper(seed: int) -> list[str]:
    """Before, ours, theirs and the expected text, with an edit at most every third word."""
    rng = random.Random(seed)
    made = 0

    def words(tag: str, count: int) -> list[str]:
        nonlocal made
        made += count
        return [rng.choice(MARKDOWN).replace("%s", f"{tag}{made - k}") for k in range(count)]

    texts: list[list[str]] = [[], [], [], []]
    for _ in range(rng.randint(1, 6)):
        prefix, since = rng.choice(("", "", "- ", "  - ", "> ", "## ")), 0
        lines: list[list[str]] = [[], [], [], []]
        for at in range(rng.randint(2, 14)):
            old, since = words("w", 1), since + 1
            shown = ("old",) * 4
            if at and since > 2 and rng.random() < 0.12:
                shown, since = SHOWN[rng.choice(list(SHOWN))], 0
            by = {"old": old, "agent": words("agent", rng.randint(1, 3)), "author": words("author", rng.randint(1, 3))}
            if "span" in shown[0]:
                by["author"], (left, right) = [f"author{made}"], rng.choice(("()", ("**", "**"), ("*", "*"), '""', "“”", ("~~", "~~")))
                first, last = (" ".join(f"{side}{made}x{k}" for k in range(rng.randint(1, 5))) for side in ("first", "last"))
                by["span"], by["corrected"] = ([f"{left}{first} {word} {last}{right}"] for word in (f"wrong{made}", by["author"][0]))
            for line, names in zip(lines, shown):
                line += [word for name in names.split() for word in by[name]]
        for text, line in zip(texts, lines):
            text.append(prefix + " ".join(line))
    return ["\n\n".join(text) + "\n" for text in texts]


class MergeTests(unittest.TestCase):
    def check(self, cases: dict[str, tuple[str, str, str, str]]) -> None:
        for name, (before, ours, theirs, expected) in cases.items():
            with self.subTest(case=name):
                self.assertEqual(merge(before, ours, theirs), expected)

    def test_markdown_around_edits_is_kept_exactly(self):
        for seed in range(600):
            before, ours, theirs, expected = paper(seed)
            with self.subTest(seed=seed, before=before, ours=ours, theirs=theirs):
                self.assertEqual(merge(before, ours, theirs), expected)

    def test_every_kind_of_word_in_every_kind_of_mark(self):
        for at, ((left, right), kind) in enumerate(product(MARKS, WORDS)):
            ambiguous = right[0] in "*~’" and right[0] in kind
            if ambiguous:
                continue
            other = WORDS[at * 7 % len(WORDS)]
            old, agent, new, author = (word.replace("#", str(number)) for word, number in ((kind, 11), (other, 22), (other, 33), (kind, 44)))
            span = lambda *words: f"{left}{' '.join(words)}{right}"
            self.check({
                "one word of a pending span": (f"See [1] {span('a', old, 'b')}. End.\n", "See End.\n",
                                               f"See [1] {span('a', author, 'b')}. End.\n", f"See {author} End.\n"),
                "first word of a pending span": (f"See {span(old, 'a', 'b')}. End.\n", "See End.\n",
                                                 f"See {span(author, 'a', 'b')}. End.\n", f"See {author} End.\n"),
                "beside a pending replacement": (f"See {span(agent, 'a')} end.\n", f"See {span(old, 'a')} end.\n",
                                                 f"See {span(agent, 'b')} end.\n", f"See {span(old, 'b')} end.\n"),
                "in a span with a pending replacement": (f"See {span(agent, 'a', old)} end.\n", f"See {span(new, 'a', old)} end.\n",
                                                         f"See {span(agent, 'a', author)} end.\n", f"See {span(new, 'a', author)} end.\n"),
                "marks added to a pending word": (f"See {old} end.\n", "See end.\n", f"See {span(old)} end.\n", f"See {span(old)} end.\n"),
                "marks the agent added": (f"See {span(old, 'a')} b c.\n", f"See {old} a b c.\n", f"See {span(old, 'a')} b d.\n", f"See {old} a b d.\n"),
                "a word put in place of a pending one": (f"See {old}, end.\n", "See, end.\n", f"See {agent}, end.\n", f"See {agent}, end.\n"),
                "deleted beside a pending word": (f"See {agent} {old}. End.\n", f"See {old}. End.\n", f"See {agent}. End.\n", "See. End.\n"),
                "added beside a pending word": (f"See {old}. End.\n", "See. End.\n", f"See {old} {author}. End.\n", f"See {author}. End.\n"),
            })

    def test_a_word_in_bold_is_still_the_word_when_the_line_repeats_it(self):
        before, ours = "Results show **risk** fell while risk rose.\n", "Results show risk fell.\n"
        self.check({
            "replaced beside it": (before, ours, before.replace("fell", "dropped"), "Results show risk dropped.\n"),
            "deleted beside it": (before, ours, before.replace(" fell", ""), "Results show risk.\n"),
            "bold by the author": (ours, "Results show risk dropped.\n", before, "Results show **risk** dropped while risk rose.\n"),
        })

    def test_correcting_one_word_of_a_replacement_leaves_a_whole_sentence(self):
        self.check({
            "short": ("The dog ran.\n", "The cat sat.\n", "The dog jumped.\n", "The dog jumped.\n"),
            "long": ("Subjects got active therapy twelve weeks.\n", "Patients received placebo for six months.\n",
                     "Subjects got active therapy eleven weeks.\n", "Subjects got active therapy eleven weeks.\n"),
        })

    def test_correcting_a_paragraph_the_agent_wrote_in_place_of_another_accepts_it(self):
        paper = "Intro.\n\n{}\n\nEnd.\n".format
        self.check({
            name: (paper(before), paper("Patients received placebo for six months."), paper(theirs), paper(theirs))
            for name, before, theirs in (
                ("word replaced", "Subjects got active therapy twelve weeks.", "Subjects got active therapy eleven weeks."),
                ("word added", "Subjects got active therapy.", "Subjects got no active therapy."),
            )
        })
        self.check({"word added in a line": ("The dog ran.\n", "The cat sat.\n", "The dog quickly ran.\n", "The dog quickly ran.\n")})

    def test_a_mark_stays_with_the_words_it_belongs_to(self):
        for left, right in ("**", "**"), ("$", "$"), ("(", ")"), ('"', '"'), ("`", "`"), ("[@", "]"):
            x, y = f"{left}x a{right}", f"{left}x b{right}"
            self.check({
                f"{left} beside another": (f"See {x} {y}.\n", f"See {y}.\n", f"See {left}z{right} {y}.\n", f"See {left}z{right} {y}.\n"),
                f"{left} in added brackets": (f"We saw ({x}).\n", f"We saw {x}.\n", f"We found ({x}).\n", f"We found {x}.\n"),
                f"{left} deleted": ("We saw it.\n", f"We saw {left}it{right}.\n", "We saw all it.\n", f"We saw all {left}it{right}.\n"),
            })
        self.check({
            "nested": ("See **$x$** here.\n", "See here.\n", "See **$y$** here.\n", "See **$y$** here.\n"),
            "prices": ("Intro. It cost $5 in May and $10 in June.\n", "Intro.\n",
                       "Intro. It cost $5 in April and $10 in June.\n", "Intro. April\n"),
            "last mark": ("See (new).\n", "See (old)\n", "See (new)!\n", "See (old)!\n"),
            "TeX brackets": ("See \\(new x\\).\n", "See \\(x\\).\n", "See \\(new y\\).\n", "See \\(y\\).\n"),
        })

    def test_marks_changed_around_a_pending_word_come_with_the_word(self):
        self.check({
            "bold to italics": ("See **foo** here.\n", "See here.\n", "See *foo* here.\n", "See *foo* here.\n"),
            "to a formula": ("See x here.\n", "See here.\n", "See $x$ here.\n", "See $x$ here.\n"),
            "one price of two": ("Cost ($5, $10) today.\n", "Cost today.\n", "Cost ($6, $10) today.\n", "Cost $6 today.\n"),
        })

    def test_deleting_a_word_of_a_replacement_leaves_the_replacement_pending(self):
        self.check({"sentence": ("Subjects got active therapy.\n", "Patients received placebo.\n", "Subjects got therapy.\n", "Patients received placebo.\n")})

    def test_a_wrapped_line_that_starts_with_bold_or_a_year_is_not_a_list_item(self):
        paper = "Intro.\n\n{}\n\nEnd.\n".format
        self.check({
            start: (paper(f"Subjects got therapy for\n{start} weeks."), paper("Patients received placebo for\nsix months."),
                    paper(f"Subjects got therapy for\n{start} days."), paper(f"Patients received placebo for\n{start} days."))
            for start in ("**twelve**", "-5", "2024.")
        })

    def test_the_space_after_a_closing_mark_is_kept(self):
        self.check({
            f"{word} before a pending deletion": (f"We saw {word}, very high.\n", f"We saw {word} high.\n",
                                                  f"We saw {word}, very low.\n", f"We saw {word} low.\n")
            for word in ("“yes”", "patients’", "CD4+", "**C++**", "95°", "$$ x $$", "` x `")
        })
        self.check({
            f"{word} the agent deleted": ("We saw.\n", f"We saw {word}.\n", "We saw new.\n", f"We saw {word} new.\n")
            for word in ("“yes”", "patients’", "CD4+", "**C++**", "95°", "$$ x $$")
        })
        self.check({
            "citation": ("As shown [@a], indeed today.\n", "As shown [@a] today.\n",
                         "As shown [@a], indeed yesterday.\n", "As shown [@a] yesterday.\n"),
            "bold": ("It is **bold**, very text.\n", "It is **bold** text.\n",
                     "It is **bold**, very prose.\n", "It is **bold** prose.\n"),
            "bold the agent deleted": ("We saw.\n", "We saw **old**.\n", "We saw new.\n", "We saw **old** new.\n"),
            "an opening bracket has none": ("See (the new foo).\n", "See (the foo).\n", "See (a new foo).\n", "See (a foo).\n"),
        })

    def test_a_latex_command_and_an_accented_letter_stay_whole(self):
        self.check({
            "command": ("We saw \\alpha here.\n", "We saw \\beta here.\n", "We saw \\approx here.\n", "We saw \\approx here.\n"),
            "accent": ("Visit cafe\u0301 now.\n", "Visit now.\n", "Visit cafe\u0300 now.\n", "Visit cafe\u0300 now.\n"),
            "accent after an apostrophe": ("See l'e\u0301tude.\n", "See.\n", "See l'e\u0300tude.\n", "See l'e\u0300tude.\n"),
        })

    def test_one_word_in_common_does_not_join_two_paragraphs(self):
        self.check({
            "The": ("First.\n\nThe cat sat.\n\nDog ran.\n\nLast.\n", "First.\n\nCat sat.\n\nDog ran.\n\nLast.\n",
                    "First.\n\nThe dog jumped.\n\nLast.\n", "First.\n\nThe dog jumped.\n\nLast.\n"),
            "a rare word": ("The drug worked.\n\nWe tested aspirin.\n", "The drug worked.\n",
                            "The drug used aspirin.\n", "The drug used aspirin.\n"),
        })

    def test_an_edit_in_a_short_line_that_changed_a_lot_stays_in_that_line(self):
        self.check({
            "list item": ("Intro.\n\n- alpha beta gamma delta\n\nEnd.\n", "Intro.\n\n- alpha\n\nEnd.\n",
                          "Intro.\n\n- alpha beta gamma delta eps\n\nEnd.\n", "Intro.\n\n- alpha eps\n\nEnd.\n"),
            "beside another": ("A new.\n\nOne extra two three four.\n\nEnd.\n", "A old.\n\nOne two five six.\n\nEnd.\n",
                               "A new.\n\nOne extra seven three four.\n\nEnd.\n", "A old.\n\nOne seven five six.\n\nEnd.\n"),
        })

    def test_the_authors_change_of_spacing_beside_a_pending_edit_is_kept(self):
        self.check({
            "indentation": ("    new foo\n", "    foo\n", "  new foo\n", "  foo\n"),
            "hard line break": ("First line new\nSecond line.\n", "First line old\nSecond line.\n",
                                "First line new  \nSecond line.\n", "First line old  \nSecond line.\n"),
            "last line ending": ("Line 1.\n\nLine 2.", "Line 1.", "Line 1.\n\nLine 2.\n", "Line 1.\n"),
            "paragraph split": ("Line one.\nLine two.\n", "Line one.\nGone.\nLine two.\n",
                                "Line one.\n\nLine two.\n", "Line one.\nGone.\n\nLine two.\n"),
            "paragraphs joined": ("First.\n\nSecond.\n", "First.\n\nGone.\n\nSecond.\n", "First.\nSecond.\n", "First.\nGone.\nSecond.\n"),
        })

    def test_a_paper_the_agent_changed_everywhere_keeps_every_paragraph_the_author_left(self):
        ours = [f"old{i} " + " ".join(f"w{i}x{k}" for k in range(60)) for i in range(50)]
        before = [text.replace("old", "agent", 1) for text in ours] + ["The agent added this."]
        for name, change in (("rewritten", lambda _: "The author wrote this."), ("one word", lambda text: text.replace("w25x30", "author"))):
            theirs, expected = list(before), list(ours)
            theirs[25], expected[25] = change(before[25]), change(ours[25])
            with self.subTest(case=name):
                merged = merge(*("\n\n".join(paragraphs) for paragraphs in (before, ours, theirs)))
                self.assertEqual(merged.split("\n\n"), expected)

    def test_a_long_paper_with_many_lines_added_at_its_start_keeps_the_authors_word(self):
        ours = [f"old{i} " + " ".join(f"w{i}x{k}" for k in range(15)) for i in range(300)]
        before = [f"New line {i}." for i in range(12)] + [text.replace("old", "agent", 1) for text in ours]
        theirs, expected = ("\n\n".join(text).replace("w5x7", "author") for text in (before, ours))
        self.assertEqual(merge("\n\n".join(before), "\n\n".join(ours), theirs), expected)

    def test_a_long_line_without_spaces_is_merged_in_time(self):
        before = "\uff0c".join(f"w{i}" for i in range(80))
        started = time.perf_counter()
        merged = merge(before, before.replace("w78", "old"), before.replace("w79", "author"))
        self.assertEqual(merged, before.replace("w78", "old").replace("w79", "author"))
        self.assertLess(time.perf_counter() - started, 1)

    def test_a_line_with_many_marks_that_never_close_is_merged_in_time(self):
        for mark in ("$", "($", "**", "["):
            before = " ".join(f"{mark}{i}" for i in range(500))
            started = time.perf_counter()
            with self.subTest(mark=mark):
                self.assertEqual(merge(f"{before} agent", f"{before} old", f"{before} author"), f"{before} author")
                self.assertLess(time.perf_counter() - started, 1)

    def test_edits_far_apart_do_not_lose_a_repeated_line(self):
        between = "\n\n" + "\n\n".join(f"Paragraph {i} is the same." for i in range(18)) + "\n\n"
        self.assertEqual(
            merge(f"Intro.\n\n- same\n- agent B\n- agent C\n- same\n- keep D{between}Tail.\n",
                  f"Intro.\n\n- same\n- keep D{between}Tail.\n",
                  f"Intro.\n\n- same\n- agent B\n- agent C\n- author E{between}Tail edited.\n"),
            f"Intro.\n\n- same\n- author E{between}Tail edited.\n")

    def test_a_long_changed_paragraph_does_not_lose_a_repeated_word(self):
        rest = lambda tag: " ".join(f"{tag}{i} w{i}" for i in range(16)) + ".\n"
        self.assertEqual(merge("Intro risk mid risk end. " + rest("agent"), "Intro risk end. " + rest("old"), "Intro mid risk end. " + rest("agent")),
                         "Intro risk end. " + rest("old"))


if __name__ == "__main__":
    unittest.main()
