"""Viewer regressions in Chrome: the Comments tab of the table editor."""

import json
import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from _preview_browser import PreviewBrowserTestCase

from trazo import table


class TableCommentTests(PreviewBrowserTestCase):
    def test_the_send_shortcut_pressed_twice_sends_once(self):
        self.keep_files(table.COMMENTS_PATH, table.HISTORY_PATH)
        self.open_table()

        def send(area):
            self.evaluate(f"""(() => {{
              const area = document.querySelector({json.dumps(area)});
              area.value = 'Twice';
              area.dispatchEvent(new Event('input', {{bubbles: true}}));
              for (const repeat of [false, true])
                area.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter', ctrlKey: true, repeat, bubbles: true}}));
            }})()""")
            self.wait_for("document.querySelector('.te-card.open')")
            self.evaluate("new Promise(resolve => setTimeout(resolve, 300))")
        self.evaluate("document.querySelector('.te-tabs [data-tab=comments]').click()")
        send(".te-compose textarea")
        self.assertEqual([c["comment"] for c in table.COMMENTS.load()], ["Twice"])
        table.COMMENTS.change({"op": "reply", "id": table.COMMENTS.load()[0]["id"], "by": "agent", "text": "Done"})
        self.wait_for("document.querySelector('.te-card.review')")
        self.evaluate("Array.from(document.querySelectorAll('.te-cacts button')).find(b => b.textContent === 'Reply').click()")
        send(".te-card textarea")
        self.assertEqual([r["by"] for r in table.COMMENTS.load()[0]["replies"]], ["agent", "author"])

    PANEL = "document.querySelector('#te-panel').textContent"

    def test_comments_that_did_not_load_say_so_until_they_do(self):
        self.keep_files(table.COMMENTS_PATH, table.HISTORY_PATH)
        table.COMMENTS.change({"op": "add", "table": "results", "comment": "Check this number"})
        good = table.COMMENTS_PATH.read_bytes()
        cases = {"damaged file": (lambda: table.COMMENTS_PATH.write_text("[{"), lambda: table.COMMENTS_PATH.write_bytes(good)),
                 "no answer": (lambda: self.fail_fetches("/__review"), lambda: self.evaluate("window.serverUp = true"))}
        for case, (break_it, repair) in cases.items():
            with self.subTest(case=case):
                break_it()
                self.chrome.call("Page.navigate", {"url": "about:blank"}, self.session)
                self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", "/tables#results")}, self.session)
                self.wait_for("document.querySelector('thead th[data-id=\"method\"]')")
                self.evaluate("document.querySelector('.te-tabs [data-tab=comments]').click()")
                self.wait_for(f"{self.PANEL}.includes('Comments not loaded')")
                self.assertNotIn("No comments", self.evaluate(self.PANEL))
                repair()
                self.wait_for("document.querySelector('.te-card.open p')?.textContent === 'Check this number'")
                self.assertNotIn("Comments not loaded", self.evaluate(self.PANEL))

    def test_a_new_comment_leaves_a_column_that_is_deleted(self):
        spec = table.spec_path("results")
        self.keep_files(spec, table.HISTORY_PATH, table.output_path("results"))
        self.open_table()
        composer = "document.querySelector('.te-to').textContent"
        self.evaluate("document.querySelector('thead th[data-id=\"method\"]').click()")
        self.evaluate("Array.from(document.querySelectorAll('#te-panel button')).find(b => b.textContent === 'Delete column').click()")
        self.wait_for("!document.querySelector('thead th[data-id=\"method\"]')")
        self.evaluate("document.querySelector('.te-tabs [data-tab=comments]').click()")
        self.assertEqual(self.evaluate(composer), "New comment on the whole table")
        self.evaluate("document.querySelector('thead th[data-id=\"n\"]').click()")
        self.evaluate("""(() => {
          const box = window.composerBox = document.querySelector('.te-compose textarea');
          box.focus();
          box.value = 'one two';
          box.setSelectionRange(4, 7);
        })()""")
        self.assertEqual(self.evaluate(composer), "New comment on n")
        data = json.loads(spec.read_text())
        data["title"] = "Changed by an agent."
        spec.write_text(json.dumps(data))
        self.wait_for("document.querySelector('.te-cap').textContent.includes('Changed by an agent.')")
        self.assertEqual(self.evaluate("""(() => {
          const box = document.activeElement;
          return [box === window.composerBox, box.selectionStart, box.selectionEnd];
        })()"""), [True, 4, 7])
        data["columns"] = [column for column in data["columns"] if column["id"] != "n"]
        spec.write_text(json.dumps(data))
        self.wait_for(f"{composer} === 'New comment on the whole table'")

    def test_a_new_comment_does_not_move_to_the_row_that_takes_the_place_of_its_own(self):
        spec = table.spec_path("results")
        self.keep_files(spec, table.HISTORY_PATH, table.output_path("results"))
        self.open_table()
        composer = "document.querySelector('.te-to')?.textContent"
        self.evaluate("document.querySelector('td[data-row=\"0\"][data-id=\"n\"]').click()")
        self.evaluate("document.querySelector('.te-tabs [data-tab=comments]').click()")
        self.assertIn("logistic", self.evaluate(composer))
        data = json.loads(spec.read_text())
        data["rows"]["filter"] = {"method": ["forest"]}
        spec.write_text(json.dumps(data))
        self.wait_for("!document.querySelector('#te-page').textContent.includes('Logistic')")
        self.assertEqual(self.evaluate(composer), "New comment on the whole table")


if __name__ == "__main__":
    unittest.main()
