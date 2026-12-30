"""Viewer regressions in Chrome: what the table editor says after a failed save, a conflict or a build."""

import json
import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from _preview_browser import PreviewBrowserTestCase

from trazo import preview, table


class TableStateTests(PreviewBrowserTestCase):
    def setUp(self):
        super().setUp()
        self.spec = table.spec_path("results")
        self.keep_files(self.spec, table.HISTORY_PATH, table.output_path("results"))

    def type_title(self, text):
        self.evaluate(f"""(() => {{
          const field = document.querySelector('[aria-label=Title]');
          field.focus();
          field.value = {json.dumps(text)};
          field.dispatchEvent(new Event('input', {{bubbles: true}}));
        }})()""")

    def test_a_built_document_numbers_the_list_and_the_caption(self):
        self.open_table()
        self.assertIn("Not in a document", self.evaluate("document.querySelector('#te-list').textContent"))
        page = preview.OUT_DIR / "manuscript.html"
        page.write_text(page.read_text().replace(
            "</section>", '<table id="tbl:results"><caption>Table 1. Results.</caption></table></section>'))
        preview.STATE["manuscript"]["version"] += 1
        self.wait_for("document.querySelector('#te-num').textContent === 'Table 1'")
        self.assertEqual(self.evaluate("document.querySelector('.te-cap b').textContent"), "Table 1: ")
        self.assertEqual(self.evaluate("document.querySelector('#te-list .on .te-n').textContent"), "Table 1")

    def test_show_hidden_right_after_typing_shows_the_hidden_columns(self):
        spec = json.loads(self.spec.read_text())
        spec["columns"][1]["hidden"] = True
        self.spec.write_text(json.dumps(spec))
        self.open_table()
        self.evaluate("document.querySelector('#te-advanced').click()")
        self.type_title("Typed title")
        box = self.evaluate("""(() => {
          const box = document.querySelector('#te-hidden').getBoundingClientRect();
          return [box.left + box.width / 2, box.top + box.height / 2];
        })()""")
        self.mouse("mousePressed", *box)
        self.mouse("mouseReleased", *box)
        self.wait_for("document.querySelector('#te-hidden').getAttribute('aria-pressed') === 'true'")
        self.wait_for("document.querySelectorAll('thead th.te-hidden').length === 1")
        self.assertEqual(json.loads(self.spec.read_text())["title"], "Typed title")


if __name__ == "__main__":
    unittest.main()
