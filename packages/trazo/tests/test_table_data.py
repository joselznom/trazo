"""Values from a data file: the ones refused, their row order, and the others as Pandoc publishes them."""

import html
import json
import re
import subprocess
import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from test_table import Restore, write_data

from trazo import table, table_editor


def build(records, order=None, **extra):
    write_data("texts", records, **extra)
    return table.build("texts", {
        "schema_version": 1, "data": "texts", "title": "Texts.", "rows": {"keys": ["text"], "order": order or {}},
        "columns": [{"id": name, "field": name, "header": name} for name in ("text", "n")]})


class MissingNumberTests(Restore):
    def test_nan_and_infinity_are_refused_and_named(self):
        nan = float("nan")
        result = build([{"text": "a", "n": nan}, {"text": "b", "n": {"est": 1, "low": -float("inf")}}],
                       values={"n": 2, "auc": nan})
        self.assertEqual([issue["message"] for issue in result.errors], [
            f"data texts: {problem}; write null for a missing value" for problem in (
                "value 'auc' is NaN", "record 0 field 'n' is NaN",
                """record 1 field 'n' is {"est": 1, "low": -Infinity}""")])
        json.dumps(table_editor.data_payload(result), allow_nan=False)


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

    def test_a_list_marker_stays_text(self):
        self.assert_published_as_written(
            ["(1) OLS", "a. Low", "iv) Other", "(1)", "2.", "3. Third", "0.5", "1.5 mg", "- none"])

    def test_an_abbreviation_is_not_taken_for_a_list_marker(self):
        texts = ["Dr. Smith", "vs. control", "p. 12", "(p. 12)", "ill. 3"]
        result = build([{"text": text, "n": 1} for text in texts])
        for text in texts:
            self.assertIn(f"| {text} ", result.markdown)


if __name__ == "__main__":
    unittest.main()
