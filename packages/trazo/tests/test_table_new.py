import unittest
from unittest.mock import patch

from test_table import SPECS, Restore, run, spec

from trazo import table
from trazo.project import PROJECT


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

    def test_undoing_a_new_table_deletes_the_file_that_render_wrote(self):
        output = table.output_path("typed")
        for undo in (["undo"], ["undo", "typed"]):
            with self.subTest(undo=undo):
                self.assertEqual(run(["new", "typed", "--hand"])[0], 0)
                self.assertEqual(run(["render", "typed"])[0], 0)
                self.assertIn("undone: new typed", run(undo)[1])
                self.assertFalse(output.exists())
        run(["new", "typed", "--hand"])
        output.write_text("Written by the author.", encoding="utf-8")
        run(["undo"])
        self.assertTrue(output.exists())

    def test_new_without_data_names_the_command_that_writes_it(self):
        with patch.dict(PROJECT.config["commands"], {"tables": []}):
            code, _, err = run(["new", "wide", "--data", "missing"])
        self.assertEqual(code, 1)
        self.assertIn("uv run python tables/scripts/generate_tables.py", err)

    def test_new_without_data_names_the_papers_own_tables_command(self):
        with patch.dict(PROJECT.config["commands"], {"tables": ["Rscript", "analysis/tables.R"]}):
            code, _, err = run(["new", "wide", "--data", "missing"])
        self.assertEqual(code, 1)
        self.assertIn(".trazo/trazo run tables", err)
        self.assertNotIn("generate_tables.py", err)


if __name__ == "__main__":
    unittest.main()
