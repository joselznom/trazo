"""Cmd+Z and Cmd+Shift+Z inside the text, in Chrome: real keys against the real page and server."""

import unittest
from unittest.mock import patch

from _preview_undo import BOLD, PARAGRAPHS, TEXT, UndoCase

from trazo import preview


class WriteUndoTests(UndoCase):
    def broken(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("One sentence.")
        self.enter()
        self.saved_now()
        self.assertEqual(self.source(), "One sentence.\n\nTwo sentences here.\n\nNext paragraph.\n")

    def test_cmd_z_right_after_enter_joins_the_paragraph_again_on_the_page_and_in_the_file(self):
        self.broken()
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here.')")
        self.settled()
        self.assertEqual(self.source(), TEXT)
        self.assertTrue(self.evaluate("document.activeElement.classList.contains('pv-writing')"))
        # The caret is back where Enter was pressed.
        self.type("X")
        self.assertIn("One sentence.X Two sentences here.", self.paragraphs())

    def test_typing_after_enter_goes_first_then_the_break(self):
        self.broken()
        self.type("Now ")
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('Two sentences here.')")
        self.assertEqual(self.source(), "One sentence.\n\nTwo sentences here.\n\nNext paragraph.\n")
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here.')")
        self.settled()
        self.assertEqual(self.source(), TEXT)

    def test_text_typed_before_enter_stays_on_the_page_and_saves_on_leaving(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("One sentence.")
        self.type(" Extra.")
        self.enter()
        self.saved_now()
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Extra. Two sentences here.')")
        self.settled()
        self.assertEqual(self.source(), TEXT)
        self.leave()
        self.saved_now()
        self.assertEqual(self.source(), "One sentence. Extra. Two sentences here.\n\nNext paragraph.\n")

    def test_cmd_z_removes_a_new_empty_paragraph(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("Two sentences here.")
        self.enter()
        self.wait_for("document.querySelector('.pv-writing')?.textContent === ''")
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.length === 3")  # the introduction's, this one and the next
        self.type(" More.")
        self.assertIn("One sentence. Two sentences here. More.", self.paragraphs())

    def test_cmd_z_takes_bold_back(self):
        self.build(TEXT)
        self.select_word("Two")
        self.chord("b", 66)
        self.wait_for("document.querySelector('.pv-writing strong') && !saves")
        self.assertEqual(self.source(), "One sentence. **Two** sentences here.\n\nNext paragraph.\n")
        self.undo()
        self.wait_for("!document.querySelector('.pv-writing strong')")
        self.settled()
        self.assertEqual(self.source(), TEXT)
        self.assertEqual(self.evaluate("getSelection().toString()"), "Two")

    def test_cmd_z_splits_a_joined_paragraph_again(self):
        self.build(TEXT)
        self.write_in("Next")
        self.caret_before("Next")
        self.key("Backspace", 8)
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here. Next paragraph.') && !saves")
        self.assertEqual(self.source(), "One sentence. Two sentences here. Next paragraph.\n")
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('Next paragraph.')")
        self.settled()
        self.assertEqual(self.source(), TEXT)

    def test_cmd_z_while_a_join_saves_leaves_the_save_before_it(self):
        self.broken()
        with self.held("change_block"):
            self.key("Backspace", 8)
            self.wait_for("saves && writing.joining")
            self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here.')")
        self.assertEqual(self.source(), TEXT)

    def test_a_paste_of_two_paragraphs_goes_back_piece_by_piece(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("One sentence.")
        self.evaluate("""(() => {
          const data = new DataTransfer();
          data.setData('text/plain', ' First piece.\\n\\nSecond piece.');
          document.activeElement.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }));
        })()""")
        self.saved_now()
        self.assertIn("Second piece. Two sentences here.", self.paragraphs())
        for _ in range(3):
            self.undo()
            self.settled()
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here.')")
        self.assertEqual(self.source(), TEXT)

    def test_enter_over_a_selection_goes_back_with_the_words_it_took(self):
        self.build("One sentence here\n")
        self.select_word("here")
        self.enter()  # the selection goes, and what is left of the paragraph is empty
        self.wait_for("document.querySelector('.pv-writing')?.textContent === ''")
        self.undo()
        self.wait_for("document.querySelectorAll('.pv-page p.pv-can-write').length === 2")
        self.leave()
        self.settled()
        self.assertIn("One sentence here", self.paragraphs())
        self.assertEqual(self.source(), "One sentence here\n")

    def test_a_new_paragraph_in_a_loose_list_goes_back_into_its_item(self):
        text = "- First words.\n\n  Continuation.\n\n- Second item.\n"
        self.build(text)
        self.write_in("First")
        self.caret_after("First words.")
        self.enter()
        self.wait_for("document.querySelector('.pv-writing')?.textContent === ''")
        self.undo()
        self.wait_for("document.querySelectorAll('.pv-page li').length === 2")
        self.assertEqual(self.evaluate("[...document.querySelectorAll('.pv-page li')].map(li => li.querySelectorAll('p').length)"), [2, 1])
        self.leave()
        self.settled()
        self.assertEqual(self.source(), text)

    def test_two_breaks_go_back_and_come_again(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("One sentence.")
        self.enter()
        self.settled()
        self.caret_after("Two")
        self.enter()
        self.settled()
        twice = "One sentence.\n\nTwo\n\nsentences here.\n\nNext paragraph.\n"
        self.assertEqual(self.source(), twice)
        for _ in range(2):
            self.undo()
            self.settled()
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here.')")
        self.assertEqual(self.source(), TEXT)
        for _ in range(2):
            self.redo()
            self.settled()
        self.wait_for(f"{PARAGRAPHS}.includes('sentences here.')")
        self.assertEqual(self.source(), twice)
        self.assertEqual(self.paragraphs()[1:4], ["One sentence.", "Two", "sentences here."])
        self.undo()
        self.settled()
        self.assertEqual(self.source(), "One sentence.\n\nTwo sentences here.\n\nNext paragraph.\n")

    def test_cmd_z_does_not_undo_over_a_change_on_disk(self):
        self.broken()
        changed = "One sentence.\n\nTwo sentences here.\n\nNext paragraph, edited elsewhere.\n"
        self.chapter.write_text(changed, encoding="utf-8")
        self.undo()
        self.wait_for("document.querySelector('.pk-toast')?.textContent.startsWith('Not undone')")
        self.assertEqual(self.source(), changed)
        self.assertIn("Two sentences here.", self.paragraphs())

    def test_trouble_after_an_undo_or_redo_was_written_is_shown(self):
        self.broken()
        toast = "document.querySelector('.pk-toast')?.textContent.includes('Kept beside the file.')"
        for route, again in (("change_source", self.undo), ("change_block", self.redo)):
            real = getattr(preview, route)
            with patch.object(preview, route, lambda request, real=real: {**real(request), "warning": "Kept beside the file."}):
                again()
                self.wait_for(toast)
                self.settled()
            self.evaluate("document.querySelector('.pk-toast').remove()")
        self.assertEqual(self.source(), "One sentence.\n\nTwo sentences here.\n\nNext paragraph.\n")

    def test_steps_go_back_in_the_order_they_were_made_whatever_order_they_saved_in(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("One sentence.")
        with self.held("change_block"):
            self.enter()
            self.caret_after("Two sentences here.")
            self.enter()
            self.type("Unsaved words.")
        self.undo()
        self.wait_for(f"!{PARAGRAPHS}.includes('Unsaved words.')")
        self.assertEqual(len(self.paragraphs()), 5)
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.length === 4")
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here.')")
        self.settled()
        self.assertEqual(self.source(), TEXT)

    def test_a_new_paragraph_taken_back_keeps_the_key_its_neighbour_got_meanwhile(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("One sentence.")
        with self.held("change_block"):
            self.enter()
            self.caret_after("Two sentences here.")
            self.enter()
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.length === 4")
        self.type(" More.")
        self.leave()
        self.saved_now()
        self.assertFalse(self.evaluate("!!document.querySelector('.pv-write-failed')"))
        self.assertEqual(self.source(), "One sentence.\n\nTwo sentences here. More.\n\nNext paragraph.\n")

    def test_cmd_z_does_not_take_text_typed_while_a_style_saved_with_the_style(self):
        self.build(TEXT)
        self.select_word("Two")
        with self.held("change_format"):
            self.chord("b", 66)
            self.caret_after("here.")
            self.type(" Late words.")
        self.wait_for("document.querySelector('.pv-writing strong')")
        self.undo()
        self.settled()
        self.assertTrue(self.evaluate("!!document.querySelector('.pv-writing strong')"))
        self.assertIn("One sentence. Two sentences here. Late words.", self.paragraphs())
        self.assertEqual(self.source(), "One sentence. **Two** sentences here.\n\nNext paragraph.\n")

    def test_text_saved_before_a_style_stays_saved_after_undoing_the_style(self):
        self.build(TEXT)
        self.write_in("sentence")
        self.caret_after("here.")
        self.type(" Extra.")
        self.select_word("Two")
        self.chord("b", 66)
        self.wait_for("document.querySelector('.pv-writing strong') && !saves")
        self.undo()
        self.wait_for("!document.querySelector('.pv-writing strong')")
        self.settled()
        self.assertEqual(self.source(), "One sentence. Two sentences here. Extra.\n\nNext paragraph.\n")
        self.caret_after("One")
        self.type(" more")
        self.leave()
        self.saved_now()
        self.assertEqual(self.source(), "One more sentence. Two sentences here. Extra.\n\nNext paragraph.\n")

    def test_styles_made_while_the_one_before_saves_go_back_one_by_one(self):
        self.build("One sentence. *Two* sentences here.\n")
        self.select_word("One")
        with self.held("change_format"):
            self.chord("b", 66)
            self.select_word("here")
            self.chord("b", 66)
        self.wait_for(f"{BOLD}.length === 2")
        self.assertEqual(self.source(), "**One** sentence. *Two* sentences **here**.\n")
        self.undo()
        self.wait_for(f"{BOLD}.length === 1")
        self.settled()
        self.assertEqual(self.evaluate(BOLD), ["One"])
        self.assertEqual(self.source(), "**One** sentence. *Two* sentences here.\n")
        self.undo()
        self.wait_for(f"{BOLD}.length === 0")
        self.settled()
        self.assertEqual(self.source(), "One sentence. *Two* sentences here.\n")
        self.assertEqual(self.evaluate("[...document.querySelectorAll('.pv-writing em')].map(e => e.textContent)"), ["Two"])

    def test_a_join_made_while_a_style_saves_goes_back_with_the_style_kept(self):
        self.build(TEXT)
        self.select_word("paragraph")
        with self.held("change_format"):
            self.chord("b", 66)
            self.caret_before("Next")
            self.key("Backspace", 8)
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Two sentences here. Next paragraph.')")
        self.settled()
        self.assertEqual(self.source(), "One sentence. Two sentences here. Next **paragraph**.\n")
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('Next paragraph.')")
        self.settled()
        self.assertEqual(self.source(), "One sentence. Two sentences here.\n\nNext **paragraph**.\n")
        self.assertEqual(self.evaluate(BOLD), ["paragraph"])

    def test_a_join_waits_for_a_style_saving_in_the_paragraph_before(self):
        self.build("One sentence.\n\nNext paragraph.\n")
        self.select_word("One")
        with self.held("change_format"):
            self.chord("b", 66)
            self.caret_after("sentence.")
            self.key("ArrowRight", 39)
            self.wait_for("document.querySelector('.pv-writing')?.textContent.includes('Next')")
            self.key("Backspace", 8)
        self.wait_for(f"{PARAGRAPHS}.includes('One sentence. Next paragraph.')")
        self.settled()
        self.assertEqual(self.source(), "**One** sentence. Next paragraph.\n")
        self.undo()
        self.wait_for(f"{PARAGRAPHS}.includes('Next paragraph.')")
        self.settled()
        self.assertEqual(self.source(), "**One** sentence.\n\nNext paragraph.\n")
        self.assertEqual(self.evaluate(BOLD), ["One"])

    def test_enter_while_a_style_saves_waits_for_it_and_cmd_z_then_redo_keep_the_style(self):
        self.build("One *sentence* here.\n")
        self.select_word("One")
        with self.held("change_format"):
            self.chord("b", 66)
            self.caret_after("here.")
            self.enter()
            self.undo()
        self.wait_for(f"{BOLD}.length === 1 && document.querySelectorAll('.pv-page p.pv-can-write').length === 2")
        self.settled()
        self.assertEqual(self.source(), "**One** *sentence* here.\n")
        self.redo()
        self.wait_for("document.querySelector('.pv-writing')?.textContent === ''")
        self.assertEqual(self.evaluate(BOLD), ["One"])
        self.key("Escape", 27)
        self.wait_for("!document.querySelector('.pv-writing')")
        self.assertEqual(self.evaluate(BOLD), ["One"])
        self.assertEqual(self.source(), "**One** *sentence* here.\n")


if __name__ == "__main__":
    unittest.main()
