import os
import unittest
from unittest.mock import patch

from _legacy_paper import LegacyPaperTest

from trazo import manifest, update, variants
from trazo.project import Project


class LegacyUpdateTest(LegacyPaperTest):
    def test_trazo_files_move_into_dot_trazo(self):
        report = update.update(self.paper)
        self.assertEqual(report.needs_merge, [])
        self.assertTrue(os.access(self.paper / ".trazo/trazo", os.X_OK))
        self.assertEqual(self.read(".trazo/build/steps.json"), "{}")
        self.assertEqual(self.read(".trazo/review/comments.json"), "[]")
        self.assertIn(".trazo/review/", self.read(".gitignore").splitlines())
        self.assertTrue((self.paper / ".trazo/skills/own/SKILL.md").is_file())
        self.assertTrue((self.paper / ".claude/skills/own/SKILL.md").is_file())
        self.assertEqual(self.read(".trazo/fonts/Ours.ttf"), "font")
        for gone in (".build", "notes/review", "agent-workflows", "inputs", "figures/output/pdf",
                     "scripts/trazo", "figures/style", "figures/fonts", "templates/reference_universal.docx"):
            self.assertFalse((self.paper / gone).exists(), gone)
        self.assertEqual(len(report.removed), len(set(report.removed)))
        self.assertEqual(manifest.read(self.paper)["template"], variants.Store().template)

    def paths(self) -> dict:
        with patch.dict(os.environ, {"TRAZO_ROOT": ""}):
            return Project.load(self.paper).config["paths"]

    def test_the_authors_files_keep_their_paths_pinned_in_trazo_toml(self):
        (self.paper / "figures/output/diagrams").mkdir(parents=True)
        update.update(self.paper)
        self.assertTrue(self.read("scripts/build_values.py").endswith("# ours\n"))
        self.assertTrue((self.paper / "figures/external/fig2_workflow.png").is_file())
        for renamed in ("analysis/build_values.py", "manuscript/main/00-abstract.md",
                        "manuscript/main/10-introduction.md", "data/raw/example.csv"):
            self.assertFalse((self.paper / renamed).exists(), renamed)
        paths = self.paths()
        self.assertEqual((paths["values_script"], paths["diagram_output"], paths["figure_embeds"]),
                         ("scripts/build_values.py", "figures/external", "figures/output/svg"))
        self.assertEqual(paths["review"], ".trazo/review")

    def test_files_trazo_toml_points_at_stay_where_they_are(self):
        tokens = "../paper/figures/style/tokens.json"
        self.write("trazo.toml", f'paths.figure_tokens = "{tokens}"\n' + self.read("trazo.toml"))
        update.update(self.paper)
        self.assertTrue((self.paper / "figures/style/tokens.json").is_file())
        self.assertEqual((self.paths()["figure_tokens"], self.paths()["values_script"]),
                         (tokens, "scripts/build_values.py"))

    def test_a_trazo_toml_it_cannot_extend_stops_the_update_before_any_change(self):
        original = self.read("trazo.toml")
        for broken in ("paths = [\n", 'paths = {csl = "bibliography/csl/ieee.csl"}\n',
                       'note = """\n[paths]\n"""\n'):
            with self.subTest(broken=broken):
                self.write("trazo.toml", broken + original)
                with self.assertRaises(ValueError):
                    update.update(self.paper)
                self.assertEqual(manifest.read(self.paper)["template"], "v0.1.0")
                self.assertTrue((self.paper / ".build/steps.json").is_file())

    def test_a_gitignore_that_is_not_utf_8_is_extended_and_keeps_its_bytes(self):
        original = "# Años\r\nnotes/\n".encode("latin-1")
        (self.paper / ".gitignore").write_bytes(original)
        update.update(self.paper)
        extended = (self.paper / ".gitignore").read_bytes()
        self.assertTrue(extended.startswith(original), extended)
        for entry in (b".trazo/locks/", b".trazo/build/", b".trazo/review/"):
            self.assertEqual(extended.splitlines().count(entry), 1, entry)
        self.assertEqual(self.read(".trazo/review/comments.json"), "[]")

    def test_review_state_already_in_dot_trazo_keeps_the_old_one_whole(self):
        self.write(".trazo/review/comments.json", "[1]")
        self.write("notes/review/history.json", "{}")
        notes = update.update(self.paper).notes
        self.assertEqual(self.read(".trazo/review/comments.json"), "[1]")
        self.assertFalse((self.paper / ".trazo/review/history.json").exists())
        self.assertEqual((self.read("notes/review/comments.json"), self.read("notes/review/history.json")),
                         ("[]", "{}"))
        self.assertTrue(any(note.startswith("kept notes/review/") for note in notes), notes)

    def test_review_lock_files_do_not_block_the_move(self):
        self.write(".trazo/review/.lock", "")
        self.write("notes/review/.lock", "")
        update.update(self.paper)
        self.assertEqual(self.read(".trazo/review/comments.json"), "[]")
        self.assertFalse((self.paper / "notes/review").exists())


if __name__ == "__main__":
    unittest.main()
