"""Viewer regressions in Chrome: the list of diagrams, moving between diagrams, reloads from disk and the system's colours."""

import json
import unittest
from unittest import mock

from _diagram_editor import DiagramEditorTestCase

from trazo import diagram, diagram_editor


class DiagramPagesTests(DiagramEditorTestCase):
    def open_list(self) -> None:
        self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", "/diagrams")}, self.session)
        self.wait_for("!!document.querySelector('#landing h1')")

    def let_go(self, release: str) -> None:
        """Let a held request go and give the page time to use its answer."""
        self.evaluate(f"{release}().then(() => new Promise((resolve) => setTimeout(resolve, 300)))")

    def assert_open(self, name: str) -> None:
        self.assertEqual(self.evaluate("[DiagramEditor.state.name, location.hash, document.title,"
                                       " document.querySelector('#landing').hidden]"),
                         [name, f"#{name}", f"{name} · Diagram editor", True])

    def test_a_late_answer_does_not_replace_the_page_opened_after_it(self):
        self.prepare_second_diagram()
        opened = "DiagramEditor.state.name === '{0}' && !!DiagramEditor.state.geo".format
        with self.subTest("another diagram"):
            self.open_diagram("second")
            self.hold_fetch("/__diagrams/file/example", "fileHeld", "releaseFile")
            self.evaluate("location.hash = 'example'")
            self.wait_for("window.fileHeld")
            self.evaluate("location.hash = 'second'")
            self.wait_for(opened("second"))
            self.let_go("releaseFile")
            self.assert_open("second")
        with self.subTest("the list"):
            self.hold_fetch("/__diagrams/list", "listHeld", "releaseList")
            self.evaluate("location.hash = ''")
            self.wait_for("window.listHeld")
            self.evaluate("location.hash = 'second'")
            self.wait_for(opened("second"))
            self.let_go("releaseList")
            self.assert_open("second")
        with self.subTest("a diagram the author did not leave in the end"):
            self.hold_fetch("/__diagrams/file/second", "saveHeld", "releaseSave")
            self.evaluate("DiagramEditor.commit('text', d => { d.nodes[0].text = 'Edited'; }); location.hash = ''")
            self.wait_for("window.saveHeld")
            self.evaluate("location.hash = 'second'; new Promise(requestAnimationFrame)")
            self.let_go("releaseSave")
            self.assert_open("second")

    def hold_reload(self) -> None:
        """Open the example, change its file, and hold the answer that brings the change to the page."""
        self.open_diagram("example")
        self.hold_fetch("/__diagrams/file/example", "fileHeld", "releaseFile")
        path = diagram.diagram_path("example")
        path.write_text(path.read_text(encoding="utf-8").replace("Input", "Theirs"), encoding="utf-8")
        self.wait_for("window.fileHeld")

    def test_an_edit_made_during_a_reload_from_disk_is_kept(self):
        self.hold_reload()
        self.evaluate("DiagramEditor.commit('text', d => { d.nodes[0].text = 'Mine'; });"
                      " clearTimeout(DiagramEditor.state.saveTimer)")
        self.let_go("releaseFile")
        self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes[0].text"), "Mine")
        self.assertEqual(self.evaluate("DiagramEditor.state.blocked"), "conflict")

    def test_a_reload_from_disk_does_not_reach_the_diagram_opened_after_it(self):
        self.prepare_second_diagram()
        self.hold_reload()
        self.evaluate("location.hash = 'second'")
        self.wait_for("DiagramEditor.state.name === 'second' && !!DiagramEditor.state.geo")
        self.let_go("releaseFile")
        self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes.map((n) => n.id)"), ["only_second"])
        self.assertEqual(self.evaluate("DiagramEditor.state.undo.length"), 0)

    def test_a_reload_does_not_replace_the_conflict_of_a_refused_save(self):
        self.hold_reload()
        self.evaluate("DiagramEditor.commit('text', d => { d.nodes[0].text = 'Mine'; });"
                      " clearTimeout(DiagramEditor.state.saveTimer);"
                      " Object.assign(DiagramEditor.state, {blocked: 'conflict', conflict: {kept: ['mine.json']}})")
        self.let_go("releaseFile")
        self.assertEqual(self.evaluate("DiagramEditor.state.conflict.kept"), ["mine.json"])

    def test_the_notice_of_a_reload_does_not_reach_the_diagram_opened_after_it(self):
        self.prepare_second_diagram()
        self.hold_reload()
        self.hold_fetch("/__diagrams/payload/example", "payloadHeld", "releasePayload")
        self.evaluate("releaseFile().then(() => null)")
        self.wait_for("window.payloadHeld")
        self.evaluate("location.hash = 'second'")
        self.wait_for("DiagramEditor.state.name === 'second' && !!DiagramEditor.state.geo")
        self.let_go("releasePayload")
        self.assertNotIn("Updated on disk", self.evaluate("document.body.textContent"))
        self.assertFalse(self.evaluate("!!DiagramEditor.state.flash"))

    def test_a_damaged_tokens_file_is_reported_instead_of_loading_for_ever(self):
        self.keep_files(diagram.TOKENS_PATH)
        page = {"url": self.url.replace("/manuscript.html", "/diagrams#example")}
        no_files = json.loads(diagram.TOKENS_PATH.read_text(encoding="utf-8"))
        del no_files["fonts"]["files"]
        for content, problem, method, params in (("{bad", "line 1 column 2", "Page.navigate", page),
                                                 ("{}", "no 'fonts' object", "Page.reload", None),
                                                 (json.dumps(no_files), "reading 'map'", "Page.reload", None)):
            with self.subTest(problem=problem):
                diagram.TOKENS_PATH.write_text(content, encoding="utf-8")
                self.chrome.call(method, params, self.session)
                self.wait_for(f"document.querySelector('#landing .msg')?.textContent.includes({json.dumps(problem)})")
                self.assertIn("design tokens", self.evaluate("document.querySelector('#landing').textContent"))

    def test_a_diagram_created_late_does_not_replace_the_one_opened_meanwhile(self):
        created = diagram.diagram_path("late")
        self.keep_files(created, *diagram.export_paths("late"))
        self.open_list()
        self.hold_fetch("/__diagrams/file/late", "createHeld", "releaseCreate")
        self.evaluate("document.querySelector('#landing input[type=text]').value = 'late';"
                      " document.querySelector('#landing button[type=submit]').click()")
        self.wait_for("window.createHeld")
        self.evaluate("location.hash = 'example'")
        self.wait_for("DiagramEditor.state.name === 'example' && !!DiagramEditor.state.geo")
        self.let_go("releaseCreate")
        self.assert_open("example")
        self.assertTrue(created.exists())

    def test_a_list_the_server_cannot_read_shows_the_error(self):
        with mock.patch.object(diagram_editor, "list_diagrams", side_effect=PermissionError(13, "Permission denied")):
            self.open_list()
        self.assertIn("Permission denied", self.evaluate("document.querySelector('#landing .msg')?.textContent"))

    def test_the_selection_follows_the_system_colour_scheme_under_the_auto_theme(self):
        self.open_diagram("example")
        self.evaluate("DiagramEditor.select(['a'])")
        outline = "getComputedStyle(document.querySelector('#overlay rect[stroke-width=\"1.5\"]')).stroke"
        for scheme, accent in (("light", "rgb(209, 74, 34)"), ("dark", "rgb(255, 122, 82)")):
            with self.subTest(scheme=scheme):
                self.chrome.call("Emulation.setEmulatedMedia", {"features": [
                    {"name": "prefers-color-scheme", "value": scheme}]}, self.session)
                self.assertEqual(self.evaluate(outline), accent)

    def test_a_new_diagram_takes_a_width_of_the_paper_and_a_free_name(self):
        created = diagram.diagram_path("fresh")
        self.keep_files(diagram.TOKENS_PATH, created, *diagram.export_paths("fresh"))
        tokens = json.loads(diagram.TOKENS_PATH.read_text(encoding="utf-8"))
        diagram.TOKENS_PATH.write_text(json.dumps({**tokens, "widths_mm": {"single": 90, "double": 190}}), encoding="utf-8")
        self.open_list()
        chosen = "[...document.querySelectorAll('[data-field=new-width] .on')].map((b) => b.textContent)"
        self.assertEqual(self.evaluate(chosen), ["190"])
        self.evaluate("document.querySelector('[data-field=new-width] button').click()")
        self.assertEqual(self.evaluate(chosen), ["90"])
        create = ("(name => { document.querySelector('#landing input[type=text]').value = name;"
                  " const create = document.querySelector('#landing button[type=submit]');"
                  " create.focus(); create.click(); })")
        taken = diagram.diagram_path("example").read_bytes()
        self.evaluate(f"{create}('example')")
        self.wait_for("document.querySelector('.pk-toast')?.textContent.includes('example already exists')")
        self.assertTrue(self.evaluate("document.activeElement.matches('#landing input[type=text]')"))
        self.assertEqual(diagram.diagram_path("example").read_bytes(), taken)
        self.evaluate(f"{create}('fresh')")
        self.wait_for("DiagramEditor.state.name === 'fresh' && !!DiagramEditor.state.geo")
        self.assertEqual(json.loads(created.read_text(encoding="utf-8"))["canvas"]["width_mm"], 90)


if __name__ == "__main__":
    unittest.main()
