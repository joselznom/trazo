"""Viewer regressions in Chrome: the comments panel of the diagram editor."""

import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from _preview_browser import PreviewBrowserTestCase

from trazo import diagram, diagram_editor


class DiagramCommentsTests(PreviewBrowserTestCase):
    def setUp(self):
        super().setUp()
        self.addCleanup(diagram_editor.shutdown)
        self.keep_files(diagram.diagram_path("example"), diagram.COMMENTS_PATH, diagram.HISTORY_PATH)

    def add_comment(self, **fields):
        return diagram_editor.COMMENTS.change({"op": "add", "diagram": "example", **fields})["comments"][-1]["id"]

    def open_comments(self):
        self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", "/diagrams#example")}, self.session)
        self.wait_for("window.DiagramEditor?.state.geo && document.querySelector('#comments .ccard, #comments .empty')")
        self.evaluate("DiagramEditor.showTab('comments')")

    def test_a_click_on_a_resolved_comment_of_a_shape_opens_its_thread(self):
        comment = self.add_comment(target="a", comment="Bigger")
        diagram_editor.COMMENTS.change({"op": "update", "id": comment, "status": "done"})
        self.open_comments()
        self.evaluate("document.querySelector('#comments [data-filter=resolved]').click()")
        self.click_text("#comments .ccard.done .pk-row-text")
        self.assertTrue(self.evaluate("!!document.querySelector('#comments .ccard.done .actions')"))
        self.assertEqual(self.evaluate("DiagramEditor.state.sel"), ["a"])

    def test_text_of_a_comment_can_be_selected(self):
        self.add_comment(comment="Whole sentence to copy")
        self.open_comments()
        left, right, y = self.evaluate("""(() => {
          const range = document.createRange();
          range.selectNodeContents(document.querySelector('#comments .ccard .body'));
          const box = range.getBoundingClientRect();
          return [box.left, box.right, box.top + box.height / 2];
        })()""")
        self.mouse("mousePressed", left + 1, y)
        self.mouse("mouseMoved", (left + right) / 2, y)
        self.mouse("mouseMoved", right + 5, y)
        self.mouse("mouseReleased", right + 5, y)
        self.assertEqual(self.evaluate("getSelection().toString()"), "Whole sentence to copy")

    def test_a_reply_of_the_agent_keeps_the_cursor_in_the_comment_being_written(self):
        comment = self.add_comment(comment="Bigger")
        self.open_comments()
        self.evaluate("DiagramEditor.select(['a'])")
        self.evaluate("document.querySelector('#comments .composer textarea').focus()")
        self.chrome.call("Input.insertText", {"text": "half a sentence"}, self.session)
        self.evaluate("document.activeElement.setSelectionRange(4, 6)")
        diagram_editor.COMMENTS.change({"op": "reply", "id": comment, "by": "agent", "text": "Done"})
        self.wait_for("document.querySelector('#comments .ccard.review')")
        self.key("Backspace", 8)
        self.assertEqual(self.evaluate("document.querySelector('#comments .composer textarea').value"), "half sentence")
        self.assertIn("a", self.evaluate("DiagramEditor.state.diagram.nodes.map((n) => n.id)"))


if __name__ == "__main__":
    unittest.main()
