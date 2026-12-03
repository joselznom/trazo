import hashlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _support  # noqa: F401

from trazo import manifest, new, update, variants
from trazo.project import Project

LEGACY_PATHS = {
    ".trazo/trazo": "scripts/trazo",
    ".trazo/trazo.cmd": "scripts/trazo.cmd",
    ".trazo/style/tokens.json": "figures/style/tokens.json",
    ".trazo/templates/reference_universal.docx": "templates/reference_universal.docx",
    "analysis/build_values.py": "scripts/build_values.py",
    "data/raw/example.csv": "data/example.csv",
    "manuscript/main/00-abstract.md": "manuscript/main/00_abstract.md",
    "manuscript/main/10-introduction.md": "manuscript/main/01_introduction.md",
    "figures/output/plots/.gitkeep": "figures/output/png/.gitkeep",
    "notes/reviews/.gitkeep": "notes/reviewer_responses/.gitkeep",
}
LEGACY_FOLDERS = {".trazo/fonts/": "figures/fonts/", "figures/output/diagrams/": "figures/external/"}
NEW_ONLY = ("data/raw/.gitkeep", "data/processed/.gitkeep", "figures/images/.gitkeep", "templates/.gitkeep")
LEGACY_ONLY = ("inputs/.gitkeep", "figures/output/pdf/.gitkeep")
LEGACY_PROJECT_OWNED = (
    "manuscript/", "data/", "notes/", "inputs/", "bibliography/references.bib",
    "figures/scripts/", "figures/diagrams/", "figures/external/",
    "tables/scripts/generate_tables.py", "tables/specs/", "scripts/build_values.py",
)


def legacy_path(path: str) -> str:
    for new_folder, old_folder in LEGACY_FOLDERS.items():
        if path.startswith(new_folder):
            return old_folder + path.removeprefix(new_folder)
    return LEGACY_PATHS.get(path, path)


def legacy_store(folder: Path) -> variants.Store:
    current = variants.Store()
    shutil.copytree(current.root, folder)
    index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    index["template"] = "v0.1.0"
    empty = hashlib.sha256(b"").hexdigest()
    (folder / "blobs" / empty).write_bytes(b"")
    for variant in index["variants"].values():
        files = {legacy_path(path): digest for path, digest in variant["files"].items() if path not in NEW_ONLY}
        files.update(dict.fromkeys(LEGACY_ONLY, empty))
        variant["files"] = files
        variant["executable"] = [legacy_path(path) for path in variant["executable"]]
    (folder / "index.json").write_text(json.dumps(index), encoding="utf-8")
    return variants.Store(folder)


class LegacyUpdateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paper = Path(tmp.name) / "paper"
        with patch.object(manifest, "PROJECT_OWNED", LEGACY_PROJECT_OWNED):
            new.create(self.paper, kind="article", example=True, title="Paper",
                       store=legacy_store(Path(tmp.name) / "store"))
        self.write(".build/steps.json", "{}")
        self.write("notes/review/comments.json", "[]")
        self.write("agent-workflows/skills/own/SKILL.md", '---\nname: own\ndescription: "Own."\n---\nOwn.\n')
        self.write("scripts/build_values.py", self.read("scripts/build_values.py") + "# ours\n")
        self.write("figures/fonts/Ours.ttf", "font")

    def write(self, path: str, text: str) -> None:
        (self.paper / path).parent.mkdir(parents=True, exist_ok=True)
        (self.paper / path).write_text(text, encoding="utf-8")

    def read(self, path: str) -> str:
        return (self.paper / path).read_text(encoding="utf-8")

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

    def test_a_second_update_changes_nothing(self):
        update.update(self.paper)
        self.assertTrue(update.update(self.paper).up_to_date)


if __name__ == "__main__":
    unittest.main()
