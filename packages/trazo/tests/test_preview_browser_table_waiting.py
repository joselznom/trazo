"""Viewer regressions in Chrome: what the author does in the table editor while a save is on its way."""

import json
import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from _preview_browser import PreviewBrowserTestCase

from trazo import table

SAVE = "document.querySelector('#te-save')"
FAILED = "Promise.reject(new TypeError('Failed to fetch'))"
HAND: dict = {"columns": [{"id": "a", "header": "A"}], "body": [{"id": f"r{i}", "cells": {"a": f"row {i}"}} for i in (1, 2, 3)]}
WIDE: dict = {"columns": [{"id": name, "header": name} for name in "abcd"], "body": [{"id": "r1", "cells": {}}]}
RECORDS = [{"city": city, "country": country, "year": year, "n": 1} for city, country, year in (
    ("Paris", "FR", "1"), ("Madrid", "ES", "2"), ("Rome", "IT", "3"))]
DATA: dict = {"data": "lists", "rows": {"keys": ["city", "country", "year"]},
              "columns": [{"id": name, "field": name, "header": name} for name in ("city", "year", "n")]}


class WaitingTableTests(PreviewBrowserTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.keep_files(table.HISTORY_PATH, table.COMMENTS_PATH, *(
            path for label in ("results", "cohorts") for path in (table.spec_path(label), table.output_path(label))))

    def go(self, label: str) -> None:
        self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", f"/tables#{label}")}, self.session)
        self.wait_for("document.querySelector('.te-cap') && document.querySelector('#te-label').textContent === " + json.dumps(label))
        self.table_settled()

    def new_table(self, label: str, spec: dict, records: list[dict] | None = None) -> None:
        self.keep_files(table.spec_path(label), table.data_path(label), table.output_path(label))
        if records:
            table.data_path(label).write_text(json.dumps(
                {"schema_version": 1, "generator": "test", "inputs": {}, "records": records}), encoding="utf-8")
        table.spec_path(label).write_text(json.dumps({"schema_version": 1, "title": "Test.", **spec}), encoding="utf-8")
        self.go(label)

    def hold_next(self, url: str, answer: str = "real(url, options)") -> None:
        """Hold the next request to `url`; the page's `letGo` sends it, or gives this other answer."""
        self.evaluate(f"""(() => {{
          const real = window.fetch;
          window.held = false;
          window.fetch = (url, options) => {{
            if (url !== {json.dumps(url)}) return real(url, options);
            window.fetch = real;
            window.held = true;
            return new Promise((resolve) => {{ window.letGo = resolve; }}).then(() => {answer});
          }};
        }})()""")

    def let_go(self) -> None:
        self.evaluate("letGo()")
        self.wait_for(f"{SAVE}.textContent.startsWith('Saved')")
        self.evaluate("new Promise((resolve) => setTimeout(resolve, 200))")

    def type_in(self, name: str, text: str) -> None:
        self.evaluate(f"""(() => {{
          const field = document.querySelector('[aria-label="{name}"]');
          field.focus();
          field.value = {json.dumps(text)};
          field.dispatchEvent(new Event('input', {{bubbles: true}}));
        }})()""")

    def press(self, selector: str) -> None:
        self.evaluate(f"document.querySelector({json.dumps(selector)}).click()")

    def show_advanced(self) -> None:
        if self.evaluate("document.querySelector('#te-advanced').getAttribute('aria-checked')") != "true":
            self.press("#te-advanced")

    def press_text(self, text: str) -> None:
        self.evaluate(f"[...document.querySelectorAll('button')].find((b) => b.textContent === {json.dumps(text)}).click()")

    def spec(self, label: str) -> dict:
        return json.loads(table.spec_path(label).read_text(encoding="utf-8"))

    def test_the_same_comment_goes_to_each_table(self) -> None:
        self.go("results")
        send = """(() => { document.querySelector('.te-tabs [data-tab=comments]').click();
          const area = document.querySelector('.te-compose textarea');
          area.value = 'Check n';
          area.dispatchEvent(new Event('input', {bubbles: true}));
          document.querySelector('.te-compose button').click(); })()"""
        self.hold_next("/__review")
        self.evaluate(send)
        self.wait_for("window.held")
        self.evaluate("location.hash = '#cohorts'")
        self.wait_for("document.querySelector('.te-cap')?.textContent.includes('Cohorts.')")
        self.table_settled()
        self.evaluate(send)
        self.evaluate("letGo(); new Promise((resolve) => setTimeout(resolve, 500))")
        self.assertEqual(sorted(c["table"] for c in table.COMMENTS.load()), ["cohorts", "results"])

    def test_a_title_typed_while_the_page_waits_to_leave_is_saved(self) -> None:
        self.go("results")
        self.hold_next("/__table")
        self.type_in("Title", "First title")
        self.wait_for("window.held")
        self.evaluate("location.hash = '#cohorts'; new Promise((resolve) => setTimeout(resolve, 100))")
        self.type_in("Title", "Title typed while leaving")
        self.evaluate("letGo()")
        self.wait_for("document.querySelector('.te-cap')?.textContent.includes('Cohorts.')")
        self.assertEqual(self.spec("results")["title"], "Title typed while leaving")

    def test_a_new_row_goes_after_the_row_selected_when_it_was_asked_for(self) -> None:
        self.new_table("typed", HAND)
        self.press("td[data-row='0']")
        self.hold_next("/__table")
        self.press("[aria-label=Bold]")
        self.press_text("+ Row")
        self.press("td[data-row='1']")
        self.press_text("+ Row")
        self.wait_for("window.held")
        self.let_go()
        self.wait_for("document.querySelectorAll('tbody tr').length === 5")
        self.assertEqual([row["id"] for row in self.spec("typed")["body"]], ["r1", "r4", "r2", "r5", "r3"])

    def test_lists_keep_the_changes_made_while_another_is_saved(self) -> None:
        self.new_table("lists", DATA, RECORDS)
        self.show_advanced()
        self.hold_next("/__table")
        self.evaluate("""(() => {
          const item = [...document.querySelectorAll('.te-order li')].find((li) => li.textContent.includes('Rome'));
          item.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowUp', altKey: true, bubbles: true}));
          const first = [...document.querySelectorAll('.te-order li')].find((li) => li.textContent.includes('Paris'));
          first.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowDown', altKey: true, bubbles: true}));
        })()""")
        for selector in ('[aria-label="Remove row key country"]', '[aria-label="Remove row key year"]',
                         '[aria-label="Show city Paris"]', '[aria-label="Show city Rome"]'):
            self.press(selector)
        self.wait_for("window.held")
        self.let_go()
        rows = self.spec("lists")["rows"]
        self.assertEqual((rows["keys"], rows["filter"]), (["city"], {"city": ["Madrid"]}))
        self.assertEqual(rows["order"]["city"], ["Rome", "Paris", "Madrid"])

    def test_columns_move_and_join_as_the_edits_before_left_them(self) -> None:
        self.new_table("wide", WIDE)
        self.press("th[data-id=a]")
        self.hold_next("/__table")
        for text in ("Move →", "Move →"):
            self.press_text(text)
        self.wait_for("window.held")
        self.let_go()
        self.assertEqual([column["id"] for column in self.spec("wide")["columns"]], ["b", "c", "a", "d"])

    def test_a_cell_typed_while_the_page_waits_to_leave_is_saved(self) -> None:
        self.new_table("typed", HAND)
        self.press("td[data-row='0']")
        self.hold_next("/__table")
        self.press("[aria-label=Bold]")
        self.wait_for("window.held")
        self.evaluate("location.hash = '#cohorts'; new Promise((resolve) => setTimeout(resolve, 100))")
        self.evaluate("document.querySelector(\"td[data-row='1']\").dispatchEvent(new MouseEvent('click', {bubbles: true, detail: 2}))")
        self.evaluate("document.querySelector('.te-cellin').value = 'typed while leaving'; letGo()")
        self.wait_for("document.querySelector('.te-cap')?.textContent.includes('Cohorts.')")
        self.assertEqual(self.spec("typed")["body"][1]["cells"]["a"], "typed while leaving")

    def test_the_page_stays_when_the_last_edit_cannot_be_saved(self) -> None:
        self.go("results")
        self.hold_next("/__table", FAILED)
        self.type_in("Title", "Title of a failed save")
        self.evaluate("location.hash = '#cohorts'")
        self.wait_for("window.held")
        self.evaluate("letGo()")
        self.wait_for("location.hash === '#results'")
        self.assertEqual(self.evaluate("[document.querySelector('[aria-label=Title]').value, document.querySelector('#te-banner').hidden]"),
                         ["Title of a failed save", False])
        self.evaluate("location.hash = '#cohorts'")
        self.wait_for("document.querySelector('.te-cap')?.textContent.includes('Cohorts.')")

    def test_two_groups_made_during_one_save_get_different_ids(self) -> None:
        self.new_table("wide", WIDE)
        self.hold_next("/__table")
        for name in "ac":
            self.press(f"th[data-id={name}]")
            self.press_text("Group with next")
        self.wait_for("window.held")
        self.let_go()
        columns = self.spec("wide")["columns"]
        self.assertEqual([[child["id"] for child in column["columns"]] for column in columns], [["a", "b"], ["c", "d"]])
        self.assertEqual(len({column["id"] for column in columns}), 2)

    def test_a_rule_keeps_both_changes_made_during_one_save(self) -> None:
        self.new_table("lists", {**DATA, "highlight": [{"column": "n", "best": "max", "within": "table"}]}, RECORDS)
        self.show_advanced()
        self.hold_next("/__table")
        self.evaluate("""(() => {
          const choose = (name, value) => {
            const field = document.querySelector(`.te-rule [aria-label="${name}"]`);
            field.value = value;
            field.dispatchEvent(new Event('change', {bubbles: true}));
          };
          choose('Column', 'year');
          choose('Highest or lowest', 'min');
        })()""")
        self.wait_for("window.held")
        self.let_go()
        self.assertEqual(self.spec("lists")["highlight"], [{"column": "year", "best": "min", "within": "table"}])

    def test_values_chosen_for_a_field_do_not_go_to_the_next_one(self) -> None:
        self.new_table("pivoted", {"data": "pivoted", "rows": {"keys": ["city"]}, "columns": [
            {"id": "city", "field": "city", "header": "City"},
            {"id": "by", "pivot": "country", "columns": [{"id": name, "field": name, "header": name} for name in ("n", "year")]}]}, RECORDS)
        self.show_advanced()
        self.press("th.te-grp")
        self.hold_next("/__table")
        self.evaluate("""(() => {
          const field = document.querySelector('[aria-label="Pivot field"]');
          field.value = 'year';
          field.dispatchEvent(new Event('change', {bubbles: true}));
          document.querySelector('[aria-label="Show FR"]').click();
        })()""")
        self.wait_for("window.held")
        self.let_go()
        column = self.spec("pivoted")["columns"][1]
        self.assertEqual((column["pivot"], column.get("values")), ("year", None))

    def test_a_value_moved_twice_during_one_save_moves_two_places(self) -> None:
        self.new_table("lists", DATA, RECORDS)
        self.hold_next("/__table")
        self.evaluate("""(() => {
          const item = [...document.querySelectorAll('.te-order li')].find((li) => li.textContent.includes('Rome'));
          for (let i = 0; i < 3; i++) item.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowUp', altKey: true, bubbles: true}));
        })()""")
        self.wait_for("window.held")
        self.let_go()
        self.assertEqual(self.spec("lists")["rows"]["order"]["city"], ["Rome", "Paris", "Madrid"])

    def test_the_notice_of_a_failed_bold_stays_when_another_cell_is_saved(self) -> None:
        self.new_table("lists", DATA, RECORDS)
        self.hold_next("/__table", FAILED)
        for row in (0, 1):
            self.press(f"td[data-id=n][data-row='{row}']")
            self.press('[aria-label="Bold this cell"]')
        self.wait_for("window.held")
        self.let_go()
        self.assertFalse(self.evaluate("document.querySelector('#te-banner').hidden"))

    def test_a_field_typed_before_the_notice_does_not_remove_it(self) -> None:
        self.go("results")
        self.hold_next("/__table", FAILED)
        self.type_in("Title", "Not saved")
        self.wait_for("window.held")
        self.type_in("Legend", "Typed before the notice")
        self.let_go()
        self.wait_for("document.querySelector('#te-save').textContent.startsWith('Saved')")
        self.assertFalse(self.evaluate("document.querySelector('#te-banner').hidden"))

    def test_a_refused_field_keeps_its_error_until_it_is_corrected(self) -> None:
        self.go("results")
        shown = "[document.querySelectorAll('.te-in.bad').length, document.querySelector('#te-save').textContent.split(':')[0]]"
        self.type_in("Title", "{invalid}")
        self.wait_for("document.querySelector('.te-in.bad')")
        self.type_in("Legend", "A valid legend")
        self.wait_for(f"{SAVE}.textContent !== 'Editing…' && {SAVE}.textContent !== 'Saving…'")
        self.assertEqual(self.evaluate(shown), [1, "Not saved"])
        self.assertEqual(self.spec("results")["legend"], "A valid legend")
        self.type_in("Title", "{also_invalid}")
        self.wait_for("document.querySelector('.te-row').textContent.includes('also_invalid')")
        self.assertEqual(self.evaluate("document.querySelectorAll('.te-fielderr').length"), 1)
        self.type_in("Title", "A valid title")
        self.wait_for(f"{SAVE}.textContent.startsWith('Saved')")
        self.assertEqual(self.evaluate("document.querySelectorAll('.te-in.bad, .te-fielderr').length"), 0)

    def test_the_notice_of_a_failed_save_goes_only_when_the_same_place_is_saved(self) -> None:
        self.go("results")
        for name, hidden in (("Title", True), ("Legend", False)):
            with self.subTest(second=name):
                self.hold_next("/__table", FAILED)
                self.type_in("Title", f"Before {name}")
                self.wait_for("window.held")
                self.type_in(name, f"New {name}")
                self.evaluate("new Promise((resolve) => setTimeout(resolve, 900))")
                self.let_go()
                self.assertEqual(self.evaluate("document.querySelector('#te-banner').hidden"), hidden)


if __name__ == "__main__":
    unittest.main()
