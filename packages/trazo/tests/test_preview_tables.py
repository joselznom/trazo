"""Preview: table regeneration in the watcher."""

import json
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import _hang
import _support
from test_mcp import wait_until
from test_preview_watch_failures import PreviewCase, call, status

from trazo import preview, preview_watch


class PreviewTableTests(unittest.TestCase):
    def test_only_a_projects_own_tables_stage_reruns_on_a_spec_change(self):
        project = preview.PROJECT
        self.assertTrue(preview_watch.own_tables_stage(project))  # the fixture's [commands] tables
        with patch.dict(project.config["commands"], {"tables": []}), patch.dict(project.config["build"], {"steps": []}):
            self.assertFalse(preview_watch.own_tables_stage(project))
            with patch.dict(project.config["build"], {"steps": [{"name": "tables"}]}):
                self.assertTrue(preview_watch.own_tables_stage(project))

    def test_edit_during_table_regeneration_is_rebuilt_on_next_poll(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "tables/specs/example.json"
            output = root / "tables/output/md/example.md"
            source.parent.mkdir(parents=True)
            output.parent.mkdir(parents=True)
            source.write_text("original")
            generated = []

            def regenerate():
                text = source.read_text()
                generated.append(text)
                output.write_text(text)
                if len(generated) == 1:
                    source.write_text("second edit")
                return True

            with patch.object(preview, "ROOT", root), \
                 patch.object(preview, "regenerate_tables", side_effect=regenerate), \
                 patch.object(preview, "build"):
                _support.watch(3, lambda: source.write_text("first edit"))
            self.assertEqual(generated, ["first edit", "second edit"])
            self.assertEqual(output.read_text(), "second edit")

    def test_a_table_the_editor_rendered_builds_the_pages_before_the_generator_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            spec = root / "tables/specs/results.json"
            output = root / "tables/output/md/results.md"
            spec.parent.mkdir(parents=True)
            output.parent.mkdir(parents=True)
            spec.write_text("original")
            output.write_text("original")
            events = []

            def save_in_table_editor():
                spec.write_text("edited")
                output.write_text("edited")

            def build(name):
                if events[-1:] != ["build"]:
                    events.append("build")

            def regenerate():
                events.append("generate")
                return True

            with patch.object(preview, "ROOT", root), \
                 patch.object(preview, "regenerate_tables", side_effect=regenerate), \
                 patch.object(preview, "build", side_effect=build):
                _support.watch(3, save_in_table_editor)
            self.assertEqual(events, ["build", "generate", "build"])

    def test_failed_table_build_is_not_hidden_by_a_manuscript_edit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "tables/specs/example.json"
            manuscript = root / "manuscript/main/section.md"
            source.parent.mkdir(parents=True)
            manuscript.parent.mkdir(parents=True)
            source.write_text("original")
            manuscript.write_text("original")

            with patch.object(preview, "ROOT", root), \
                 patch.object(preview, "regenerate_tables", return_value=False), \
                 patch.object(preview, "build") as build:
                _support.watch(2, lambda: source.write_text("invalid table text"),
                               lambda: manuscript.write_text("revised manuscript"))
                build.assert_not_called()

    def test_an_empty_tables_command_runs_the_built_in_stage(self):
        from trazo import build_graph
        with patch.dict(preview.PROJECT.config["commands"], {"tables": []}):
            with patch.object(build_graph.Builder, "tables") as tables:
                self.assertTrue(preview.regenerate_tables())
            tables.assert_called_once_with()
            failure = build_graph.BuildError("tables: generate failed (exit 1)")
            with patch.object(build_graph.Builder, "tables", side_effect=failure), \
                    patch.dict(preview.STATE, {"manuscript": {}}):
                self.assertFalse(preview.regenerate_tables())
                self.assertIn("generate failed", preview.STATE["manuscript"]["error"])


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class PreviewTableFailureTests(PreviewCase):
    def test_corrupt_table_keeps_last_page_and_error_until_data_are_fixed(self) -> None:
        root = self.project()
        _hang.set_command(root, "tables", [])
        source = root / "manuscript/main/01_introduction.md"
        source.write_text(source.read_text() + "\n!include ../../tables/output/md/results.md\n")
        data = root / "tables/output/data/results.json"
        original = json.loads(data.read_text())
        port = self.start(root)
        self.assertTrue(wait_until(lambda: status(port)["manuscript"]["ok"]))
        initial = status(port)["manuscript"]["version"]
        page = call(port, "/manuscript.html")
        self.assertIn(b"0.812", page)
        changed_at = time.time()
        data.write_text("{corrupt")
        self.assertTrue(wait_until(lambda: status(port)["synced"] > changed_at))
        failure = status(port)["manuscript"]
        self.assertFalse(failure["ok"], "corrupt table data were reported as a successful preview")
        self.assertIn("results", failure["error"])
        self.assertIn("JSON", failure["error"])
        self.assertEqual(failure["version"], initial)
        self.assertEqual(call(port, "/manuscript.html"), page)

        changed_at = time.time()
        source.write_text(source.read_text() + "\nManuscriptEditedDuringTableFailure.\n")
        self.assertTrue(wait_until(lambda: status(port)["synced"] > changed_at))
        self.assertFalse(status(port)["manuscript"]["ok"], "a prose edit hid the table error")
        self.assertEqual(call(port, "/manuscript.html"), page)

        original["records"][0]["value"]["est"] = .813
        data.write_text(json.dumps(original))
        self.assertTrue(wait_until(lambda: status(port)["manuscript"]["ok"]
                                   and status(port)["manuscript"]["version"] > initial))
        recovered = call(port, "/manuscript.html")
        self.assertIn(b"ManuscriptEditedDuringTableFailure", recovered)
        self.assertIn(b"0.813", recovered)
        self.assertEqual(status(port)["manuscript"]["error"], "")

    def test_a_table_saved_in_the_editor_shows_before_the_projects_tables_stage_ends(self) -> None:
        root = self.project()
        stage = "import os, time\nt = time.time()\nwhile os.path.exists('hold-stage') and not os.path.exists('release-stage') and time.time() - t < 60: time.sleep(0.1)"
        _hang.set_command(root, "tables", ["python3", "-c", stage])
        source = root / "manuscript/main/01_introduction.md"
        source.write_text(source.read_text() + "\n!include ../../tables/output/md/results.md\n")
        (root / "tables/output/md/results.md").write_text("Results before the editor.\n")
        port = self.start(root)
        self.addCleanup((root / "release-stage").touch)  # before the session closes
        self.assertTrue(wait_until(lambda: status(port)["manuscript"]["ok"]), status(port))
        shown = status(port)["manuscript"]["version"]
        (root / "hold-stage").touch()
        base = json.loads(call(port, "/__table?label=results"))["sha256"]
        call(port, "/__table", {"label": "results", "base_sha256": base,
                               "ops": [{"op": "set", "path": "columns.method.header", "value": "EditorHeader"}]})
        self.assertTrue(wait_until(lambda: status(port)["manuscript"]["version"] > shown, timeout=20))
        self.assertIn(b"EditorHeader", call(port, "/manuscript.html"))
