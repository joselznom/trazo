"""Values from a data file, as Pandoc publishes them."""

import html
import re
import subprocess
import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)
from test_table import Restore, write_data

from trazo import table


class PublishedTextTests(Restore):
    def assert_published_as_written(self, texts):
        write_data("texts", [{"text": text, "n": 1} for text in texts])
        result = table.build("texts", {
            "schema_version": 1, "data": "texts", "title": "Texts.", "rows": {"keys": ["text"]},
            "columns": [{"id": name, "field": name, "header": name} for name in ("text", "n")]})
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


if __name__ == "__main__":
    unittest.main()
