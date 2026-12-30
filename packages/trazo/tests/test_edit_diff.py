"""Edits between two versions of a Markdown file and the preview's marks for them."""

import re
import shutil
import subprocess
import unittest

import _support  # noqa: F401  (points trazo at the test project before it is imported)

from trazo import edit_diff
from trazo.edit_blocks import take_blocks
from trazo.edit_merge import merge

BASE = """# Results

The score increased over the follow-up in both groups [@first].

Patients in the treatment group had a higher score.

- first item
- second item

| a | b |
|---|---|
| 1 | 2 |

![A caption.](figures/x.png){#fig:x}
"""
CURRENT = """# Results

The score rose steadily over the follow-up in both groups [@first; @second].

Patients in the treatment group reached a higher score.

These differences persisted after adjustment.

- first item
- second changed item

| a | b |
|---|---|
| 1 | 3 |

![A caption, edited.](figures/x.png){#fig:x}
"""


def html(markdown):
    return subprocess.run(["pandoc", "-f", "markdown", "-t", "html", "--wrap=none"], input=markdown,
                          capture_output=True, text=True, check=True).stdout


class EditsTests(unittest.TestCase):
    def check_merges(self, cases):
        for name, now, reviewed, saved, expected in cases:
            with self.subTest(case=name):
                self.assertEqual(merge(now, reviewed, saved), expected)

    def test_accepting_or_rejecting_every_edit_gives_the_other_text(self):
        found = edit_diff.edits(BASE, CURRENT)
        self.assertEqual([(e.old, e.new) for e in found][:3], [
            ("increased", "rose steadily"), ("", "; @second"), ("had", "reached")])
        self.assertEqual(edit_diff.reject(CURRENT, found), BASE)
        self.assertEqual(edit_diff.accept(BASE, found), CURRENT)
        # One edit at a time, in any order, too.
        text = CURRENT
        for e in reversed(found):
            text = edit_diff.reject(text, [next(x for x in edit_diff.edits(BASE, text) if x.old == e.old and x.new == e.new)])
        self.assertEqual(text, BASE)

    def test_ids_stay_while_the_text_around_them_does(self):
        before = {e.new: e.id for e in edit_diff.edits(BASE, CURRENT)}
        later = CURRENT.replace("- first item", "- first good item")
        after = {e.new: e.id for e in edit_diff.edits(BASE, later)}
        self.assertEqual(after["rose steadily"], before["rose steadily"])
        self.assertEqual(edit_diff.edits(BASE, CURRENT)[0].line, 3)

    def test_spacing_alone_is_no_edit_unless_it_splits_a_paragraph(self):
        self.assertEqual(edit_diff.edits("One two\nthree.\n", "One two three.\n"), [])
        self.assertEqual(len(edit_diff.edits("One. Two.\n", "One.\n\nTwo.\n")), 1)

    def test_converting_line_endings_is_no_edit(self):
        crlf = BASE.replace("\n", "\r\n")
        self.assertEqual(edit_diff.edits(BASE, crlf), [])
        [edit] = edit_diff.edits(BASE, crlf.replace("increased", "rose"))
        self.assertEqual((edit.old, edit.new), ("increased", "rose"))

    def test_a_last_line_without_an_ending_keeps_its_place(self):
        found = edit_diff.edits("First", "First\nSecond\n")
        self.assertEqual(edit_diff.accept("First", found), "First\nSecond\n")
        self.assertEqual(edit_diff.reject("First\nSecond\n", found), "First")
        found = edit_diff.edits("First\nSecond\n", "First")
        self.assertEqual(edit_diff.reject("First", found), "First\nSecond\n")
        self.assertEqual(merge("First\nSecond\n", "First", "First\nThird\n").count("First"), 1)

    def test_a_very_long_changed_run_still_gives_exact_edits(self):
        base = "".join(f"line {i} of the text\n" for i in range(1500))
        current = "".join(f"> line {i} of the text\n" for i in range(1500))
        found = edit_diff.edits(base, current)
        self.assertEqual(edit_diff.reject(current, found), base)
        self.assertEqual(edit_diff.accept(base, found), current)

    def test_a_merge_keeps_both_sides_and_theirs_wins_where_both_changed(self):
        # The author's save (before -> after) goes into the baseline; the
        # pending edits it did not touch stay pending.
        after = CURRENT.replace("first item", "first good item")
        merged = merge(CURRENT, BASE, after)
        self.assertEqual(merged, BASE.replace("first item", "first good item"))
        self.assertEqual(len(edit_diff.edits(merged, after)), len(edit_diff.edits(BASE, CURRENT)))
        rewritten = CURRENT.replace("rose steadily", "climbed")
        merged = merge(CURRENT, BASE, rewritten)
        self.assertIn("The score climbed over", merged)
        self.assertNotIn("climbed", " ".join(e.new for e in edit_diff.edits(merged, rewritten)))


    def test_an_authors_change_next_to_a_pending_edit_leaves_it_pending(self):
        self.assertEqual(merge("Score rose.\n", "Score fell.\n", "Score rose!\n"), "Score fell!\n")
        self.assertEqual(merge("Score rose.\n", "Score fell.\n", "Score rose, indeed.\n"),
                         "Score fell, indeed.\n")

    def test_an_authors_change_in_a_very_long_paragraph_leaves_the_edits_around_it_pending(self):
        words = ["the", "word"] * 1500  # no rare word for the diff to hold on to
        changed = lambda *pairs: " ".join(dict(pairs).get(i, w) for i, w in enumerate(words)) + "\n"
        base, current = changed(), changed((800, "new"), (2400, "final"))
        saved = changed((800, "new"), (1600, "kept"), (2400, "final"))
        merged = merge(current, base, saved)
        self.assertIn("kept", merged)
        pending = " ".join(e.new for e in edit_diff.edits(merged, saved))
        self.assertIn("new", pending)
        self.assertIn("final", pending)

    def test_an_authors_correction_in_a_pending_insertion_takes_only_that_correction(self):
        new = "One first text.\n\nTwo second text.\n"
        fixed = new.replace("first", "1st")
        merged = merge(new, "", fixed)
        self.assertIn("1st", merged)
        self.assertNotIn("Two", merged)
        self.assertEqual("".join(e.new for e in edit_diff.edits(merged, fixed)).count("Two second text."), 1)

    def test_deleting_a_word_of_a_pending_insertion_leaves_the_rest_pending(self):
        reviewed, saved = "The fox.\n", "The brown fox.\n"
        merged = merge("The quick brown fox.\n", reviewed, saved)
        self.assertEqual([(e.old, e.new.strip()) for e in edit_diff.edits(merged, saved)], [("", "brown")])
        reviewed = "The **risk** fell.\n"
        self.assertEqual(merge("The **risk score estimate** fell.\n", reviewed, "The **risk estimate** fell.\n"), reviewed)
        self.assertEqual(merge("The **risk and risk ratio** fell.\n", reviewed, "The **risk ratio** fell.\n"), reviewed)

    def test_an_authors_change_to_a_pending_word_keeps_the_space_before_it(self):
        merged = merge("The quick brown fox jumps.", "The brown fox jumps.", "The quickly brown fox jumps.")
        self.assertEqual(merged, "The quickly brown fox jumps.")
        self.assertEqual(edit_diff.edits(merged, "The quickly brown fox jumps."), [])
        merged = merge("The brown quick fox.", "The brown fox.", "The brown quickly fox.")
        self.assertEqual(merged, "The brown quickly fox.")

    def test_editing_a_word_the_agent_changed_accepts_the_agents_change(self):
        merged = merge("The red fox.\n", "The brown fox.\n", "The redder fox.\n")
        self.assertEqual(merged, "The redder fox.\n")

    def test_correcting_a_word_of_an_added_paragraph_keeps_it_apart_from_the_reviewed_one(self):
        now = "Risk fell.\n\nThe agent added this.\n"
        merged = merge(now, "Risk fell.\n", now.replace("agent", "author"))
        self.assertEqual(merged, "Risk fell.\n\nauthor\n")

    def test_merge_keeps_reviewed_words_pending_edits_and_spacing_exact(self):
        cases = (
            ("repeated_word_and_author_deletion",
             "The **risk and risk ratio** fell fast.\n",
             "The **risk** fell fast.\n",
             "The **risk ratio** fell.\n",
             "The **risk** fell.\n"),
            ("author_joins_paragraphs_past_pending_insertion",
             "The new rate rose.\n\nIt fell.\n",
             "The rate rose.\n\nIt fell.\n",
             "The new rate rose.\nIt fell.\n",
             "The rate rose.\nIt fell.\n"),
            ("author_deletes_paragraph_after_pending_deletion",
             "First.\n\nLast.\n",
             "First.\n\nMiddle.\n\nLast.\n",
             "First.\n",
             "First.\n\nMiddle.\n"),
            ("author_rewrites_inside_pending_math_insertion",
             "We used $x y z$ here.\n",
             "We used $x$ here.\n",
             "We used $x w z$ here.\n",
             "We used $x w$ here.\n"),
            ("author_wraps_lines_beside_a_pending_replacement",
             "We counted every case twice.\nPatients with diabetes were followed\nfor three years at two hospitals.\n",
             "We counted every case twice.\nThe trial closed early in Spain.\n",
             "We counted every\ncase twice. Patients with diabetes were\nfollowed for three years at two hospitals.\n",
             "We counted every\ncase twice.\nThe trial closed early in Spain.\n"),
            ("crlf_preserved_when_author_joins_paragraphs",
             "The new rate rose.\r\n\r\nIt fell.\r\n",
             "The rate rose.\r\n\r\nIt fell.\r\n",
             "The new rate rose.\r\nIt fell.\r\n",
             "The rate rose.\r\nIt fell.\r\n"),
        )
        self.check_merges(cases)

    def test_merge_keeps_adjacent_whole_blocks_separate(self):
        cases = (
            ("B1_author_deletes_list_item_next_to_pending_add",
             "- one two\n- three four\n- five six\n",
             "- one two\n- five six\n",
             "- one two\n- three four\n",
             "- one two\n"),
            ("B2_author_deletes_list_item_after_pending_delete",
             "- one two\n- three four\n",
             "- zero nine\n- one two\n- three four\n",
             "- three four\n",
             "- zero nine\n- three four\n"),
            ("B3_common_word_in_deleted_paragraph_beside_pending_delete",
             "| a | b |\n\nThe model was in use.\n\n> It was a score.\n",
             "| a | b |\n\nGroup with one the was group.\n\nThe model was in use.\n\n> It was a score.\n",
             "| a | b |\n\n> It was a score.\n",
             "| a | b |\n\nGroup with one the was group.\n\n> It was a score.\n"),
            ("B4_author_deletes_paragraph_after_pending_added_quote",
             "- rows of it\n\n> score of with was.\n\nof in we.\n",
             "- rows of it\n\nof in we.\n",
             "- rows of it\n\n> score of with was.\n",
             "- rows of it\n"),
        )
        self.check_merges(cases)

    def test_merge_keeps_pending_edits_across_multi_cut_splits_and_joins(self):
        cases = (
            ("split_two_cuts_with_short_middle_piece",
             "First one.\n\nwas w1 pending w3 with with the score and w9 risk w11 to w13 for a to.\n\nLast one.\n",
             "First one.\n\nwas w1 risk w3 with with the score and w9 risk w11 to w13 for a to.\n\nLast one.\n",
             "First one.\n\nwas w1 pending w3\n\nwith with\n\nthe score and w9 risk w11 to w13 for a to.\n\nLast one.\n",
             "First one.\n\nwas w1 risk w3\n\nwith with\n\nthe score and w9 risk w11 to w13 for a to.\n\nLast one.\n"),
            ("split_two_cuts_near_repeated_pending_deletion",
             "First one.\n\nw0 of w2 w3 for w5 w6 w7 w8 score w11 and patients score w15 w16.\n\nLast one.\n",
             "First one.\n\nw0 of w2 w3 for w5 w6 w7 w8 score score w11 and patients score w15 w16.\n\nLast one.\n",
             "First one.\n\nw0 of w2 w3 for w5\n\nw6 w7 w8 score\n\nw11 and patients score w15 w16.\n\nLast one.\n",
             "First one.\n\nw0 of w2 w3 for w5\n\nw6 w7 w8 score score\n\nw11 and patients score w15 w16.\n\nLast one.\n"),
            ("join_three_cuts_with_pending_replacement",
             "First one.\n\ngroup risk\n\nw2 a pending risk\n\nthe w7\n\nw8 w9 risk w11.\n\nLast one.\n",
             "First one.\n\ngroup risk\n\nw2 a risk risk\n\nthe w7\n\nw8 w9 risk w11.\n\nLast one.\n",
             "First one.\n\ngroup risk w2 a pending risk the w7 w8 w9 risk w11.\n\nLast one.\n",
             "First one.\n\ngroup risk w2 a risk risk the w7 w8 w9 risk w11.\n\nLast one.\n"),
        )
        self.check_merges(cases)

    def test_a_save_that_moves_and_changes_added_lines_is_merged(self):
        self.assertIn("risk", merge("n62 w7 w89\n\nto\n\n n27", "", "n27\n\nrisk w89\n\nto "))

    def test_the_same_edit_in_two_files_has_two_ids(self):
        [a], [b] = edit_diff.edits("x y\n", "x z\n", "a.md"), edit_diff.edits("x y\n", "x z\n", "b.md")
        self.assertNotEqual(a.id, b.id)


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class MarksTests(unittest.TestCase):
    def marked(self, base, current):
        found = edit_diff.edits(base, current)
        return found, edit_diff.marked(current, found)

    def test_marks_wrap_the_changed_words_and_change_nothing_else(self):
        found, text = self.marked(BASE, CURRENT)
        page = html(text)
        by_new = {e.new.strip(): e for e in found}
        rose = by_new["rose steadily"].id
        self.assertIn(f'<span class="pv-edit-del" data-edit="{rose}">increased</span>'
                      f'<span class="pv-edit-ins" data-edit="{rose}">rose steadily</span> over', page)
        # Spaces stay outside the spans, so the words do not run together.
        self.assertIn('second <span class="pv-edit-ins" data-edit="' + by_new["changed"].id + '">changed</span> item', page)
        self.assertIn('caption<span class="pv-edit-ins" data-edit="' + by_new[", edited"].id + '">, edited</span>.', page)
        new = next(e for e in found if "persisted" in e.new)
        self.assertRegex(page, rf'<p><span class="pv-blk pv-new" data-edit="{new.id}"></span>These differences')
        # The citation, the table and the figure still are what Pandoc makes of the plain text.
        unmarked = html(CURRENT)
        strip = lambda h: re.sub(r'<span class="pv-(?:edit-ins|blk)[^"]*" data-edit="[^"]*">(.*?)</span>', r"\1",
                                 re.sub(r'<span class="pv-edit-del[^"]*" data-edit="[^"]*">.*?</span>', "", h))
        self.assertEqual(strip(page), unmarked)
        self.assertNotIn(by_new["3"].id, text)  # a table cell: no mark
        # Inside a citation's brackets: the paragraph is marked as changed instead.
        self.assertIn(f'[]{{.pv-blk data-edit="{by_new["; @second"].id}"}}The score', text)

    def test_lines_trazo_reads_before_pandoc_get_no_mark(self):
        base = "# Title\n\n!include a.md\n\nMRI\n:   Imaging\n"
        current = "# New title\n\n!include b.md\n\nfMRI\n:   Imaging\n"
        found, text = self.marked(base, current)
        self.assertEqual(len(found), 3)
        self.assertEqual(text, current)

    def test_a_changed_block_marker_keeps_its_block(self):
        found, text = self.marked("1. First item\n2. Second\n", "3. First item\n2. Second\n")
        self.assertIn("<ol", html(text))
        self.assertIn(f'[]{{.pv-blk data-edit="{found[0].id}"}}First item', text)
        found, text = self.marked("::: note\nText.\n:::\n", "::: table-note\nText.\n:::\n")
        self.assertEqual(text, "::: table-note\nText.\n:::\n")
        found, text = self.marked("Quote\n", ">Quote\n")
        self.assertIn("<blockquote>", html(text))

    def test_an_edit_that_ends_on_a_list_marker_keeps_the_list(self):
        found, text = self.marked("1. Old Two\n", "1. New words:\n   - Two\n")
        self.assertIn("<ul>", html(text))

    def test_an_added_item_of_any_list_stays_an_item(self):
        for item in ("a. First", "(@) First", "(@foo-bar) First", "@foo. First", "#. First", "(iv) First", "- [ ] First"):
            with self.subTest(item=item):
                _, text = self.marked("Intro.\n", f"Intro.\n\n{item}\n")
                self.assertIn("<li>", html(text))
                self.assertNotIn("[ ]", html(text))

    def test_raw_content_is_not_marked_up_to_where_it_closes(self):
        for opens, closes in (("<pre>", "</pre>"), ("<pre>\n</pre-formatted>", "</pre>"), ("\\begin{center}", "\\end {center}"), ("\\begin {center}", "\\end{center}")):
            with self.subTest(opens=opens):
                old = f"{opens}\none\n\ntwo\n\nthree\n{closes}\n\nAfter it.\n"
                new = old.replace("two", "2").replace("After", "Since")
                _, text = self.marked(old, new)
                self.assertTrue(text.startswith(new.split("Since")[0]), text)
                self.assertIn("[Since]{.pv-edit-ins", text)

    def test_a_deletion_beside_a_figure_or_a_rule_keeps_it(self):
        for block, tag in (("![Flow](a.png)", "<figure"), ("![Flow](a(1).png){#fig:f}", "<figure"), ("![Flow][a]", "<figure"), ("---", "<hr")):
            with self.subTest(block=block):
                _, text = self.marked(f"Intro.\n\nGone {block}\n\n[a]: a.png\n", f"Intro.\n\n{block}\n\n[a]: a.png\n")
                self.assertIn(tag, html(text))

    def test_a_word_deleted_in_a_caption_is_marked(self):
        _, text = self.marked("![Flow old](a.png){#fig:f}\n", "![Flow](a.png){#fig:f}\n")
        self.assertIn("pv-edit-del", text)
        self.assertIn("<figure", html(text))
        base, current = "![Flow](a.png) ![Other](b.png){#fig:f}\n", "![Flow](a.png){#fig:f}\n"
        for reviewed in (base, take_blocks(base, current)):
            self.assertIn("<figure", html(self.marked(reviewed, current)[1]))
        for at in (len("Before.\n"), len("Before.\n\n![Flow](a.png)\n")):
            text = "Before.\n\n![Flow](a.png)\n\nAfter.\n"
            gone = edit_diff.Edit("x", 0, 0, at, at, "gone", "", 1)
            self.assertIn("<figure", html(edit_diff.marked(text, [gone])))
        _, text = self.marked("> Text.\n> Gone.\n> ![B](b.png)\n", "> Text.\n>\n> ![B](b.png)\n")
        self.assertIn("<figure", html(text))

    def test_a_word_deleted_after_a_citation_keeps_the_citation(self):
        _, text = self.marked("Seen [@first] often, twice.\n", "Seen [@first], twice.\n")
        self.assertIn('data-cites="first"', html(text))
        self.assertNotIn("][", text)

    def test_an_edit_across_the_end_of_a_bold_keeps_it(self):
        found, text = self.marked("**Abc.** one\n", "**Abc!** two\n")
        self.assertIn("<strong>", html(text))

    def test_an_edit_that_ends_inside_a_run_of_markers_keeps_the_emphasis(self):
        lines = edit_diff.Lines("x ***a*** y\n")
        self.assertTrue(lines.inline(2, 9))
        self.assertFalse(lines.inline(2, 7))  # 4 markers in all, but the closing run is cut

    def test_an_edit_after_a_backslash_keeps_the_escape_and_its_mark(self):
        lines = edit_diff.Lines("a \\> b\n")
        self.assertFalse(lines.inline(3, 4))
        self.assertTrue(lines.inline(2, 4))
        self.assertFalse(lines.inline(0, 3))  # it would end on the backslash

    def test_a_new_meaning_for_an_abbreviation_is_an_edit(self):
        found = edit_diff.edits("MRI\n:   Old meaning\n", "MRI\n:   New meaning\n")
        self.assertEqual([(edit.old, edit.new) for edit in found], [("Old", "New")])

    def test_a_new_file_marks_its_paragraphs_as_new(self):
        found, text = self.marked("", "# Methods\n\nWe did it.\n\nTwice.\n")
        self.assertEqual(len(found), 1)
        self.assertEqual(text.count("pv-new"), 2)
        self.assertNotIn("data-edit", text.split("\n")[0])  # the heading

    def test_a_paragraph_added_after_another_marks_only_itself(self):
        found, text = self.marked("Intro.\n", "Intro.\n\nNew paragraph.\n")
        self.assertEqual(text, f'Intro.\n\n[]{{.pv-blk .pv-new data-edit="{found[0].id}"}}New paragraph.\n')

    def test_deleted_text_shows_as_written(self):
        found, text = self.marked("Keep *this* {{v:n}} [@first].\n", "Keep.\n")
        self.assertIn(r"[\*this\* \{\{v\:n\}\} \[\@first\]]{.pv-edit-del", text)
        self.assertIn('<span class="pv-edit-del"', html(text))
