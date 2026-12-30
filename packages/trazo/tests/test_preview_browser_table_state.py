"""Viewer regressions in Chrome: what the table editor says after a failed save, a conflict or a build."""

import json
import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from _preview_browser import PreviewBrowserTestCase

from trazo import preview, table

BANNER = "document.querySelector('#te-banner')"
SAVE = "document.querySelector('#te-save')"


class TableStateTests(PreviewBrowserTestCase):
    def setUp(self):
        super().setUp()
        self.spec = table.spec_path("results")
        self.keep_files(self.spec, table.HISTORY_PATH, table.output_path("results"))

    def go(self, label="results"):
        self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", f"/tables#{label}")}, self.session)

    def center(self, element):
        return self.evaluate(f"""(() => {{
          const box = {element}.getBoundingClientRect();
          return [box.left + box.width / 2, box.top + box.height / 2];
        }})()""")

    def type_title(self, text):
        self.evaluate(f"""(() => {{
          const field = document.querySelector('[aria-label=Title]');
          field.focus();
          field.value = {json.dumps(text)};
          field.dispatchEvent(new Event('input', {{bubbles: true}}));
        }})()""")

    def test_a_good_save_removes_the_notice_of_the_failed_one(self):
        self.open_table()
        self.evaluate("""(() => {
          const real = window.fetch;
          window.fetch = (url, options) => {
            if (url !== '/__table') return real(url, options);
            window.fetch = real;
            return Promise.reject(new TypeError('Failed to fetch'));
          };
        })()""")
        self.type_title("First title")
        self.wait_for(f"{BANNER}.textContent.includes('Could not save this edit')")
        self.type_title("Second title")
        self.wait_for(f"{SAVE}.textContent.startsWith('Saved')")
        self.assertTrue(self.evaluate(f"{BANNER}.hidden"))

    def test_edits_after_a_closed_conflict_notice_say_they_are_not_saved(self):
        self.open_table()
        self.evaluate("""(() => {
          const real = window.fetch;
          window.fetch = (url, options) => (window.holdTable && String(url).startsWith('/__table?')
            ? new Promise(() => {}) : real(url, options));
          window.holdTable = true;
        })()""")
        changed = json.dumps({**json.loads(self.spec.read_text()), "title": "Changed by an agent."})
        self.spec.write_text(changed)
        self.type_title("Typed title")
        self.wait_for(f"!{BANNER}.hidden")

        def delete_column():
            self.evaluate("document.querySelector('thead th[data-id=\"method\"]').click()")
            self.evaluate("Array.from(document.querySelectorAll('#te-panel button')).find(b => b.textContent === 'Delete column').click()")
        for edit in (lambda: self.type_title("Later title"), delete_column):
            self.evaluate(f"{BANNER}.querySelector('[aria-label=Dismiss]').click()")
            edit()
            self.wait_for(f"!{BANNER}.hidden && {BANNER}.textContent.includes('Your last edits are not saved')")
            self.assertEqual(self.evaluate(f"{SAVE}.textContent"), "Not saved: changed elsewhere")
        self.assertEqual(self.spec.read_text(), changed)
        self.evaluate("window.holdTable = false")
        self.double_click("#te-page td", "Site 1")
        self.evaluate("document.querySelector('.te-cellin').value = 'First site'")
        reload_button = self.center(f"{BANNER}.querySelector('.pv-btn')")
        self.mouse("mousePressed", *reload_button)
        self.evaluate("new Promise(resolve => setTimeout(resolve, 50))")
        self.mouse("mouseReleased", *reload_button)
        self.wait_for("document.querySelector('.te-cap').textContent.includes('Changed by an agent.')")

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
        show_hidden = self.center("document.querySelector('#te-hidden')")
        self.mouse("mousePressed", *show_hidden)
        self.mouse("mouseReleased", *show_hidden)
        self.wait_for("document.querySelector('#te-hidden').getAttribute('aria-pressed') === 'true'")
        self.wait_for("document.querySelectorAll('thead th.te-hidden').length === 1")
        self.assertEqual(json.loads(self.spec.read_text())["title"], "Typed title")

    def test_a_table_with_an_error_is_loaded_once_until_it_is_repaired(self):
        data = table.data_path("results")
        self.keep_files(data)
        requests = "performance.getEntriesByType('resource').filter(e => e.name.includes('{}')).length"
        broken = {"spec": (self.spec, json.dumps({**json.loads(self.spec.read_text()), "color": "red"})),
                  "data": (data, "[{")}
        for case, (path, text) in broken.items():
            with self.subTest(case=case):
                good = path.read_bytes()
                path.write_text(text)
                self.chrome.call("Page.navigate", {"url": "about:blank"}, self.session)
                self.go()
                self.wait_for("document.querySelector('#te-page .te-empty')?.textContent.includes('cannot be drawn')")
                self.wait_for(requests.format("/__workspace") + " >= 4")
                self.assertEqual(self.evaluate(requests.format("/__table?")), 1)
                self.evaluate("""(() => {
                  const real = window.fetch;
                  window.fetch = (url, options) => {
                    if (!String(url).startsWith('/__table?')) return real(url, options);
                    window.fetch = real;
                    return Promise.reject(new TypeError('Failed to fetch'));
                  };
                })()""")
                path.write_bytes(good)
                self.wait_for("document.querySelector('thead th[data-id=\"method\"]')")

    def test_undoing_the_creation_of_a_table_opens_another_one(self):
        fresh = table.spec_path("fresh")
        self.keep_files(fresh)
        table.HISTORY.write_file(fresh, table.dump_spec(table.table_hand.new_spec("Fresh.", None)), "new fresh")
        self.open_table()
        self.evaluate("location.hash = '#fresh'")
        self.wait_for("document.querySelector('.te-cap')?.textContent.includes('Fresh.') && !document.querySelector('#te-undo').disabled")
        self.evaluate("document.querySelector('#te-undo').click(); document.querySelector('#te-undo').click()")
        self.wait_for("document.querySelector('.pk-toast')")
        self.assertEqual(self.evaluate("document.querySelector('.pk-toast').textContent"), "Undone: new fresh")
        self.wait_for("location.hash === '#cohorts' && document.querySelector('.te-cap')?.textContent.includes('Cohorts.')")
        self.assertNotIn("fresh", self.evaluate("document.querySelector('#te-list').textContent"))
        self.assertFalse(fresh.exists())

    def test_an_undo_still_running_leaves_the_table_opened_after_it_alone(self):
        fresh = table.spec_path("fresh")
        self.keep_files(fresh)
        table.HISTORY.write_file(fresh, table.dump_spec(table.table_hand.new_spec("Fresh.", None)), "new fresh")
        self.go("fresh")
        self.wait_for("document.querySelector('.te-cap')?.textContent.includes('Fresh.') && !document.querySelector('#te-undo').disabled")
        self.evaluate("""(() => {
          const send = window.fetch;
          window.fetch = (url, options) => (String(url).includes('/__table/undo')
            ? new Promise((resolve) => { window.releaseUndo = resolve; }).then(() => send(url, options)) : send(url, options));
          document.querySelector('#te-undo').click();
        })()""")
        self.wait_for("!!window.releaseUndo")
        self.evaluate("location.hash = '#results'; new Promise((resolve) => setTimeout(resolve, 300))")
        self.evaluate("releaseUndo()")
        self.wait_for("document.querySelector('.te-flash')?.textContent === 'Undone: new fresh'")
        self.wait_for("document.querySelector('.te-cap')?.textContent.includes('Discrimination')")
        self.assertEqual(self.evaluate("location.hash"), "#results")
        listed = self.evaluate("document.querySelector('#te-list').textContent")
        self.assertIn("results", listed)
        self.assertNotIn("fresh", listed)
        self.assertFalse(fresh.exists())

    def test_a_row_key_is_removed_with_its_order(self):
        spec, data = table.spec_path("places"), table.data_path("places")
        self.keep_files(spec, data, table.output_path("places"))
        data.write_text(json.dumps({"schema_version": 1, "generator": "test", "inputs": {}, "records": [
            {"site": "Paris", "site.country": "FR"}, {"site": "Madrid", "site.country": "ES"}]}), encoding="utf-8")
        spec.write_text(json.dumps({
            "schema_version": 1, "data": "places", "title": "Places.",
            "rows": {"keys": ["site", "site.country"],
                     "order": {"site": ["Madrid", "Paris"], "site.country": ["FR", "ES"]}},
            "columns": [{"id": "site", "field": "site", "header": "Site"}]}), encoding="utf-8")
        self.go("places")
        self.wait_for("document.querySelector('#te-check')?.textContent.includes('Check: ok')")
        self.table_settled()
        self.evaluate("document.querySelector('#te-advanced').click()")
        self.evaluate("document.querySelector('[aria-label=\"Remove row key site.country\"]').click()")
        self.wait_for(f"{SAVE}.textContent.startsWith('Saved')")
        self.assertEqual(json.loads(spec.read_text(encoding="utf-8"))["rows"],
                         {"keys": ["site"], "order": {"site": ["Madrid", "Paris"]}})
        self.assertIn("Check: ok", self.evaluate("document.querySelector('#te-check').textContent"))

    def test_the_table_loads_once_the_server_answers(self):
        self.fail_fetches("/__catalog", "/__table")
        self.go()
        self.wait_for("window.failed >= 2")
        self.evaluate("window.serverUp = true")
        self.wait_for("document.querySelector('thead th[data-id=\"method\"]')")


if __name__ == "__main__":
    unittest.main()
