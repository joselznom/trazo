"""Writing on the preview's text in Chrome: real clicks and keys against the real page and server."""

import json
import unittest
from unittest.mock import patch

from _preview_writing import TEXT, WritingCase

from trazo import preview


class WritingTests(WritingCase):
    def test_a_click_writes_where_it_lands_and_leaving_saves(self):
        self.build()
        before = self.word_at("second")
        self.write_in("second")
        self.assertEqual(self.word_at("second"), before)  # the text does not move
        self.type("really ")
        self.leave()
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved'")
        self.assertIn("really ", self.source())
        self.assertEqual(self.source().replace("really ", ""), TEXT)
        self.assertEqual(self.evaluate("document.querySelectorAll('[contenteditable=false]').length"), 0)

    def test_escape_puts_the_paragraph_back_and_it_still_works(self):
        self.build()
        self.write_in("plain")
        self.type("nonsense ")
        self.key("Escape", 27)
        self.wait_for("!document.querySelector('.pv-writing')")
        self.assertEqual(self.source(), TEXT)
        self.assertNotIn("nonsense", self.evaluate("document.querySelector('.pv-page').textContent"))
        self.assertEqual(self.evaluate("document.querySelector('.pv-save-state').textContent"), "")
        self.mouse_double_click(*self.word_at("plain"))  # the bar for a selection reads the restored text
        self.wait_for("document.querySelector('.pv-fab').hidden === false")

    def test_a_chip_stays_whole_and_a_click_on_it_stays_a_click(self):
        self.build()
        self.click_text(".pv-atom .citation")
        self.evaluate("new Promise(resolve => setTimeout(resolve, 100))")
        self.assertFalse(self.evaluate("!!document.querySelector('.pv-writing')"))
        self.write_in("quick")
        self.assertEqual(self.evaluate("document.querySelector('.pv-writing .pv-atom').isContentEditable"), False)

    def test_deleting_a_chip_deletes_its_source(self):
        self.build("Keep [@smith2020] going.\n")
        self.write_in("going")
        self.evaluate("""(() => {
          const chip = document.querySelector('.pv-writing .pv-atom');
          const range = document.createRange(); range.setStartAfter(chip); range.collapse(true);
          const selection = getSelection(); selection.removeAllRanges(); selection.addRange(range);
        })()""")
        self.key("Backspace", 8)
        self.leave()
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved'")
        self.assertNotIn("smith2020", self.source())

    def test_a_refused_save_keeps_the_text_and_offers_the_markdown(self):
        self.build("Plain words here.\n")
        with patch("trazo.preview_block_save.check", lambda *args: "it does not read the same"):
            self.write_in("words")
            self.type("my ")
            self.leave()
            self.wait_for("document.querySelector('.pv-write-bar')")
        self.assertIn("it does not read the same", self.evaluate("document.querySelector('.pv-write-bar').textContent"))
        self.assertIn("my ", self.evaluate("document.querySelector('.pv-write-failed').textContent"))
        self.assertEqual(self.source(), "Plain words here.\n")
        self.evaluate("[...document.querySelectorAll('.pv-write-bar button')].find(b => b.textContent === 'Edit Markdown').click()")
        self.wait_for("document.activeElement.classList.contains('pv-write-md')")
        self.assertEqual(self.evaluate("document.activeElement.value"), "Plain words here.")
        self.evaluate("document.activeElement.value = 'Plain *new* words.'")
        self.evaluate("[...document.querySelectorAll('.pv-write-box button')].find(b => b.textContent === 'Save').click()")
        self.wait_for("!document.querySelector('.pv-write-box') && !document.querySelector('.pv-write-bar')")
        self.assertEqual(self.source(), "Plain *new* words.\n")

    def test_a_click_outside_leaves_the_text_even_if_the_window_reports_no_focus(self):
        self.build("Plain words here today.\n")
        self.write_in("words")
        self.type("my ")
        self.evaluate("document.hasFocus = () => false")
        self.leave()
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved'")
        self.assertIn("my ", self.source())  # where it lands in the word depends on the machine's fonts

    def test_another_window_taking_the_focus_does_not_leave_the_text(self):
        self.build("Plain words here today.\n")
        self.write_in("words")
        self.type("my ")
        other = self.chrome.call("Target.createTarget", {"url": "about:blank", "browserContextId": self.context})["targetId"]
        self.chrome.call("Target.activateTarget", {"targetId": other})
        lost = self.evaluate("""new Promise(done => {
          const end = Date.now() + 3000;
          (function check() {
            if (!document.hasFocus() || Date.now() > end) done(!document.hasFocus());
            else setTimeout(check, 25);
          })();
        })""")
        if not lost:
            self.skipTest("Chrome keeps the page focused on this machine")  # as it does on GitHub's Intel Macs
        self.assertTrue(self.evaluate("document.activeElement.classList.contains('pv-writing')"))
        self.assertEqual(self.source(), "Plain words here today.\n")

    def test_markdown_that_cannot_be_saved_stays_and_can_be_kept(self):
        for marker in ("", "- "):
            with self.subTest(marker=marker):
                self.build(f"{marker}Plain words here today.\n")
                with patch("trazo.preview_block_save.check", lambda *args: "it does not read the same"):
                    self.write_in("words")
                    self.type("my ")
                    self.leave()
                    self.wait_for("document.querySelector('.pv-write-bar')")
                self.evaluate("[...document.querySelectorAll('.pv-write-bar button')].find(b => b.textContent === 'Edit Markdown').click()")
                self.wait_for("document.activeElement.classList.contains('pv-write-md')")
                self.evaluate("document.activeElement.value = 'Plain *new* words here today.'")
                self.chapter.write_text(f"{marker}Plain words here tomorrow.\n", encoding="utf-8")
                self.evaluate("[...document.querySelectorAll('.pv-write-box button')].find(b => b.textContent === 'Save').click()")
                self.wait_for("document.querySelector('.pv-write-bar')?.textContent.includes('changed on disk')")
                self.assertEqual(self.evaluate("document.querySelector('.pv-write-md').value"), "Plain *new* words here today.")
                self.assertTrue(self.evaluate("document.querySelector('.pv-write-bar').checkVisibility()"))
                self.evaluate("[...document.querySelectorAll('.pv-write-bar button')].find(b => b.textContent === 'Keep mine').click()")
                self.wait_for("!document.querySelector('.pv-write-box') && !document.querySelector('.pv-write-bar')")
                self.assertEqual(self.source(), f"{marker}Plain *new* words here tomorrow.\n")

    def test_closing_the_markdown_leaves_the_choices_of_a_failed_save(self):
        self.build("Plain words here today.\n")
        with patch("trazo.preview_block_save.check", lambda *args: "it does not read the same"):
            self.write_in("words")
            self.type("my ")
            self.leave()
            self.wait_for("document.querySelector('.pv-write-bar')")
        self.evaluate("[...document.querySelectorAll('.pv-write-bar button')].find(b => b.textContent === 'Edit Markdown').click()")
        self.wait_for("document.activeElement.classList.contains('pv-write-md')")
        self.chapter.write_text("Plain words here tomorrow.\n", encoding="utf-8")
        self.evaluate("[...document.querySelectorAll('.pv-write-box button')].find(b => b.textContent === 'Save').click()")
        self.wait_for("document.querySelector('.pv-write-bar')?.textContent.includes('changed on disk')")
        self.evaluate("[...document.querySelectorAll('.pv-write-box button')].find(b => b.textContent === 'Cancel').click()")
        self.wait_for("!document.querySelector('.pv-write-box')")
        self.assertTrue(self.evaluate("document.querySelector('.pv-write-bar').checkVisibility()"))
        self.evaluate("[...document.querySelectorAll('.pv-write-bar button')].find(b => b.textContent === \"Take the file's\").click()")
        self.wait_for("!document.querySelector('.pv-write-bar') && !document.querySelector('.pv-write-failed')")

    def test_edit_markdown_pressed_again_returns_to_the_open_box(self):
        self.build("Plain words here.\n")
        with patch("trazo.preview_block_save.check", lambda *args: "it does not read the same"):
            self.write_in("words")
            self.type("my ")
            self.leave()
            self.wait_for("document.querySelector('.pv-write-bar')")
        self.click_text(".pv-write-bar button")
        self.wait_for("document.activeElement.classList.contains('pv-write-md')")
        self.type("typed ")
        kept = self.evaluate("document.activeElement.value")
        self.assertIn("typed ", kept)
        self.click_text(".pv-write-bar button")
        self.wait_for("document.activeElement.classList.contains('pv-write-md')")
        self.assertEqual(self.evaluate("[...document.querySelectorAll('.pv-write-md')].map(area => area.value)"), [kept])
        self.click_text(".pv-write-box .pv-actions button")
        self.assertFalse(self.evaluate("!!document.querySelector('.pv-write-box')"))

    def open_refused_markdown(self):
        self.build("Plain words here.\n")
        with patch("trazo.preview_block_save.check", lambda *args: "it does not read the same"):
            self.write_in("words")
            self.type("my ")
            self.leave()
            self.wait_for("document.querySelector('.pv-write-bar')")
        self.click_text(".pv-write-bar button")
        self.wait_for("document.activeElement.classList.contains('pv-write-md')")

    def hold_saves(self):
        self.evaluate("""(() => {
          const fetch = window.fetch;
          window.fetch = (url, options) => (String(url).startsWith("/__block")
            ? new Promise(resolve => { window.release = () => { window.fetch = fetch; resolve(fetch(url, options)); }; })
            : fetch(url, options));
        })()""")

    def press(self, text):
        self.evaluate(f"[...document.querySelectorAll('.pv-write-box button')].find(b => b.textContent === {json.dumps(text)}).click()")

    def assert_text_typed_during_the_save_is_kept(self):
        box = "document.querySelector('.pv-write-md')"
        self.evaluate(f"{box}.focus()")
        self.type("LATE ")
        self.evaluate("window.release()")
        self.wait_for("saves === 0")
        self.assertIn("LATE ", self.evaluate(f"{box}?.value || ''"))
        self.assertTrue(self.evaluate("hasUnsaved()"))
        self.assertIn("you kept typing", self.evaluate("document.querySelector('.pv-write-bar').textContent"))
        self.assertNotIn("LATE", self.source())
        self.press("Save")
        self.wait_for(f"saves === 0 && !{box}")
        self.assertIn("LATE ", self.source())

    def test_text_typed_in_the_markdown_box_while_it_is_being_saved_stays_in_it(self):
        self.open_refused_markdown()
        self.hold_saves()
        self.press("Save")
        self.wait_for("window.release")
        self.assert_text_typed_during_the_save_is_kept()

    def test_text_typed_after_keep_mine_during_a_save_stays_in_the_box(self):
        self.open_refused_markdown()
        self.chapter.write_text("Plain words here tomorrow.\n", encoding="utf-8")
        self.press("Save")
        self.wait_for("document.querySelector('.pv-write-bar').textContent.includes('changed on disk')")
        self.hold_saves()
        self.press("Save")
        self.wait_for("window.release")
        self.press("Keep mine")
        self.assert_text_typed_during_the_save_is_kept()

    def test_no_markdown_box_opens_while_a_save_may_change_the_text(self):
        self.open_refused_markdown()
        self.hold_saves()
        self.press("Save")
        self.wait_for("window.release")
        self.press("Cancel")
        self.click_text(".pv-write-bar button")
        self.assertFalse(self.evaluate("!!document.querySelector('.pv-write-md')"))
        self.evaluate("window.release()")
        self.wait_for("saves === 0")
        self.assertFalse(self.evaluate("!!document.querySelector('.pv-write-bar')"))

    def test_a_refused_save_stays_flagged_if_the_author_comes_and_goes(self):
        self.build("Plain words here.\n")
        with patch("trazo.preview_block_save.check", lambda *args: "it does not read the same"):
            self.write_in("words")
            self.type("my ")
            self.leave()
            self.wait_for("document.querySelector('.pv-write-bar')")
            self.write_in("here")
            self.wait_for("!document.querySelector('.pv-write-bar')")
            self.leave()
            self.wait_for("document.querySelector('.pv-write-bar')")
        self.assertTrue(self.evaluate("hasUnsaved()"))
        self.assertEqual(self.source(), "Plain words here.\n")

    def test_a_paragraph_changed_on_disk_keeps_the_text_until_the_author_picks(self):
        text = "The quick brown fox jumps over the lazy dog.\n"
        for choice, result in (("Keep mine", "The slow quick brown fox jumps over the sleepy dog.\n"),
                               ("Take the file's", "The quick brown fox jumps over the sleepy dog.\n")):
            with self.subTest(choice=choice):
                self.build(text)
                self.write_in("quick")
                self.evaluate("""(() => {
                  const walker = document.createTreeWalker(document.querySelector('.pv-writing'), NodeFilter.SHOW_TEXT);
                  while (walker.nextNode()) {
                    const at = walker.currentNode.data.indexOf('quick');
                    if (at >= 0) { getSelection().collapse(walker.currentNode, at); return; }
                  }
                })()""")
                self.chapter.write_text(text.replace("lazy", "sleepy"), encoding="utf-8")
                self.type("slow ")
                self.leave()
                self.wait_for("document.querySelector('.pv-write-bar')")
                self.assertIn("changed on disk", self.evaluate("document.querySelector('.pv-write-bar').textContent"))
                self.assertEqual(self.source(), text.replace("lazy", "sleepy"))
                self.evaluate(f"[...document.querySelectorAll('.pv-write-bar button')].find(b => b.textContent === {json.dumps(choice)}).click()")
                self.wait_for("!document.querySelector('.pv-write-bar')")
                self.assertEqual(self.source(), result)

    def test_a_struck_edit_dims_while_writing_and_a_mark_opens_its_bar(self):
        self.build("A plain sentence with a word.\n")
        preview.edits_payload("manuscript")  # the baseline
        self.build("A plain sentence with some word.\n")
        self.wait_for("document.querySelector('.pv-edit-ins')")
        self.click_text(".pv-edit-ins")
        self.wait_for("!document.querySelector('.pv-edit-bar').hidden")
        self.assertFalse(self.evaluate("!!document.querySelector('.pv-writing')"))
        self.write_in("plain")
        self.assertLess(float(self.evaluate("getComputedStyle(document.querySelector('.pv-writing .pv-edit-del')).opacity")), 1)
        self.type("very ")
        self.leave()
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved'")
        self.assertEqual([e["new"] for e in preview.edits_payload("manuscript")["edits"]], ["some"])

    def test_a_click_from_a_paragraph_with_a_struck_edit_lands_where_it_was_aimed(self):
        removed = " Removed words that the agent took out of this sentence." * 4
        self.build(TEXT.replace("fields.", "fields." + removed))
        self.mark_reviewed()
        self.build()
        self.wait_for_banners()
        struck = "(() => { const box = document.querySelector('.pv-edit-del').getBoundingClientRect(); return [box.top, box.height]; })()"
        shown = self.evaluate(struck)
        self.write_in("fox")
        self.assertEqual(self.evaluate(struck), shown)
        aimed = self.word_at("plain")
        self.mouse("mousePressed", *aimed)
        self.assertEqual(self.word_at("plain"), aimed)
        self.mouse("mouseReleased", *aimed)
        self.wait_for("writing?.el.textContent.includes('plain')")
        self.assertEqual(self.evaluate(struck), shown)
        self.type("XYZ ")
        self.leave()
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved'")
        self.assertIn("XYZ", next(line for line in self.source().splitlines() if line.startswith("A second")))

    def test_backspace_beside_struck_text_keeps_it_and_deletes_the_letter_before_it(self):
        self.build("A plain sentence with a big word.\n")
        self.mark_reviewed()
        self.build("A plain sentence with one word.\n")
        self.write_in("plain")
        self.evaluate("getSelection().collapse(document.querySelector('.pv-writing'), [...document.querySelector('.pv-writing').childNodes].indexOf(document.querySelector('.pv-writing .pv-edit-del')) + 1)")
        self.key("Backspace", 8)
        self.assertEqual(self.evaluate("document.querySelector('.pv-writing .pv-edit-del')?.textContent"), "a big")
        self.leave()
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved'")
        self.assertEqual(self.source(), "A plain sentence withone word.\n")


if __name__ == "__main__":
    unittest.main()
