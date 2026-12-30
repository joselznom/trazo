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


if __name__ == "__main__":
    unittest.main()
