"""Values from a data file: the ones refused, their row order, and the others as Pandoc publishes them."""

import html
import json
import re
import subprocess
import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from test_table import Restore, write_data

from trazo import table, table_editor
from trazo.table_grid import grid_text


def build(records, order=None, **extra):
    write_data("texts", records, **extra)
    return table.build("texts", {
        "schema_version": 1, "data": "texts", "title": "Texts.", "rows": {"keys": ["text"], "order": order or {}},
        "columns": [{"id": name, "field": name, "header": name} for name in ("text", "n")]})


class MissingNumberTests(Restore):
    def test_nan_and_infinity_are_refused_and_named(self):
        nan = float("nan")
        result = build([{"text": "a", "n": nan}, {"text": "b", "n": {"est": 1, "low": -float("inf")}}],
                       values={"n": 2, "auc": nan, "samples": [1, nan]})
        self.assertEqual([issue["message"] for issue in result.errors], [
            f"data texts: {problem}; write null for a missing value" for problem in (
                "value 'auc' is NaN", "value 'samples' is [1, NaN]", "record 0 field 'n' is NaN",
                """record 1 field 'n' is {"est": 1, "low": -Infinity}""")])
        json.dumps(table_editor.data_payload(result), allow_nan=False)


class DottedFieldTests(Restore):
    def test_a_path_that_two_fields_fit_is_refused(self):
        write_data("texts", [{"site": "name.A", "site.name": "A"}])
        table.spec_path("texts").write_text(json.dumps({
            "schema_version": 1, "data": "texts", "title": "Texts.", "rows": {"keys": ["site", "site.name"]},
            "columns": [{"id": "one", "field": "site", "header": "One"}, {"id": "two", "field": "site.name", "header": "Two"}]}))
        rename = [{"op": "set", "path": "maps.site.name.A", "value": "Alpha"}]
        whole = [{"op": "set", "path": "maps", "value": {"site.name": {"A": "Alpha"}}}]
        for patch in (lambda ops: table.patch("texts", ops), table.patch_shared):
            with self.assertRaisesRegex(table.TableError, "the fields 'site', 'site.name' fit it"):
                patch(rename)
            patch(whole)
            self.assertEqual(table.build("texts").cells, [["name.A", "Alpha"]])

    def test_a_path_is_refused_while_the_data_is_missing(self):
        table.spec_path("texts").write_text(json.dumps({
            "schema_version": 1, "data": "absent", "title": "Texts.", "rows": {"keys": ["site.name"]},
            "columns": [{"id": "one", "field": "site.name", "header": "One"}]}))
        with self.assertRaisesRegex(table.TableError, "the data has no field 'site'"):
            table.patch("texts", [{"op": "set", "path": "maps.site.name.A", "value": "Alpha"}])


class RowOrderTests(Restore):
    def test_an_order_of_a_field_that_is_not_a_row_key_is_a_warning(self):
        result = build([{"text": "a", "n": 3}, {"text": "b", "n": 4}], order={"n": [4, 3], "text": ["b"]})
        self.assertEqual([issue["message"] for issue in result.issues], [
            "rows.order.n has no effect: 'n' is not a row key",
            'rows.order.text does not list "a" (shown after the listed values, in data order)'])
        self.assertEqual(result.cells, [["b", "4"], ["a", "3"]])


class PublishedTextTests(Restore):
    def assert_published_as_written(self, texts):
        result = build([{"text": text, "n": 1} for text in texts])
        self.assertEqual(result.errors, [])
        page = subprocess.run(["pandoc", "-t", "html"], input=result.markdown, capture_output=True,
                              encoding="utf-8", check=True).stdout
        cells = [html.unescape(cell) for cell in re.findall(r"<td[^>]*>(.*?)</td>", page, re.S)]
        self.assertEqual(cells, [cell for text in texts for cell in (text, "1")])

    def test_invisible_characters_leave_the_columns_apart(self):
        self.assert_published_as_written(["✔\ufe0f", "zero\u200bwidth", "soft\u00adhyphen", "1\ufe0f\u20e3", "e\u0301"])

    def test_characters_of_a_later_unicode_leave_the_columns_apart(self):
        family = "\U0001f468\u200d\U0001f469\u200d\U0001f467"
        self.assert_published_as_written(["a\U00011f00x", "\U0001fae9", family, "\u2764\ufe0f\u200d\U0001f525", "日本", "x\u05cfy"])

    def test_code_math_and_escapes_keep_their_characters(self):
        new = "\U0001fae9"
        for text, inside in ((f"``a ` {new}``", True), (f"$$x {new}$$", True), (f"$x {new}$", True),
                             (f"\\`{new}\\`", False), (f"\\${new}\\$", False), (f"$5 {new} $6", False)):
            with self.subTest(text):
                self.assertEqual(grid_text(text), text if inside else text.replace(new, "&#x1FAE9;"))

    def test_a_list_marker_stays_text(self):
        self.assert_published_as_written(
            ["(1) OLS", "a. Low", "iv) Other", "(1)", "2.", "3. Third", "p. \u0661", "0.5", "1.5 mg", "- none"])

    def test_an_abbreviation_is_not_taken_for_a_list_marker(self):
        texts = ["Dr. Smith", "vs. control", "p. 12", "(p. 12)", "ill. 3"]
        result = build([{"text": text, "n": 1} for text in texts])
        for text in texts:
            self.assertIn(f"| {text} ", result.markdown)


if __name__ == "__main__":
    unittest.main()
