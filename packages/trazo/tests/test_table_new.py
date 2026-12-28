"""`trazo table new`: a spec made from table data."""

import unittest

import _support  # noqa: F401  (sets TRAZO_ROOT first)
from test_table import SPECS, Restore, run, spec

from trazo import table


class NewTests(Restore):
    def test_new_scaffolds_a_clean_spec(self):
        code, out, _ = run(["new", "wide", "--data", "cohorts"])
        self.assertEqual(code, 0, out)
        created = spec("wide")
        self.assertEqual([c["field"] for c in created["columns"]],
                         ["cohort", "patients", "age", "female", "note"])
        self.assertEqual(table.build("wide").errors, [])
        self.assertEqual(run(["new", "wide", "--data", "cohorts"])[0], 1)
        self.assertIn("undone: new wide", run(["undo"])[1])
        self.assertFalse((SPECS / "wide.json").exists())

    def test_new_without_data_names_the_command_that_writes_it(self):
        code, _, err = run(["new", "wide", "--data", "missing"])
        self.assertEqual(code, 1)
        self.assertIn("uv run python tables/scripts/generate_tables.py", err)


if __name__ == "__main__":
    unittest.main()
