"""Viewer regressions in Chrome: saves refused or answered late, and the choice between two versions of a diagram."""

import json
import unittest

from _diagram_editor import DiagramEditorTestCase

from trazo import diagram


class DiagramConflictTests(DiagramEditorTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.path = diagram.diagram_path("example")

    def commit(self, text: str) -> None:
        self.evaluate(f"DiagramEditor.commit('text', d => {{ d.nodes[0].text = {json.dumps(text)}; }})")

    def first_text(self) -> str:
        return self.evaluate("DiagramEditor.state.diagram.nodes[0].text")

    def open_conflict(self) -> None:
        """An edit of the page and another of the file, with the choice between them on screen."""
        self.prepare_second_diagram()
        self.open_diagram("example")
        self.commit("Mine")
        self.path.write_text(self.path.read_text(encoding="utf-8").replace("Input", "Theirs"), encoding="utf-8")
        self.evaluate("DiagramEditor.save(false)")
        self.wait_for("DiagramEditor.state.blocked === 'conflict' && !document.querySelector('#banner').hidden")
        self.hold_fetch("/__diagrams/file/example", "fileHeld", "releaseFile")

    def choose(self, choice: str) -> None:
        self.evaluate(f"""[...document.querySelectorAll('#banner button')]
          .find((b) => b.textContent === {json.dumps(choice)}).click()""")
        self.wait_for("window.fileHeld")

    def let_go(self) -> None:
        self.evaluate("releaseFile().then(() => new Promise((resolve) => setTimeout(resolve, 300)))")

    def check_a_late_choice_stays_on_its_diagram(self, choice: str) -> None:
        self.open_conflict()
        self.choose(choice)
        self.evaluate("DiagramEditor.run('undo'); location.hash = 'second';"
                      " new Promise((resolve) => setTimeout(resolve, 300))")
        self.let_go()
        self.assertEqual(self.evaluate("[DiagramEditor.state.name, location.hash]"), ["example", "#example"])
        self.assertIn('"id":"a"', self.evaluate("JSON.stringify(DiagramEditor.state.diagram)"))
        self.assertIn('"id":"a"', self.evaluate("DiagramEditor.state.disk.json"))

    def test_a_late_load_of_their_version_never_reaches_another_diagram(self) -> None:
        self.check_a_late_choice_stays_on_its_diagram("Load theirs")

    def test_a_late_answer_about_my_version_never_reaches_another_diagram(self) -> None:
        self.check_a_late_choice_stays_on_its_diagram("Keep mine")

    def test_an_edit_made_while_their_version_loads_is_kept(self) -> None:
        self.open_conflict()
        self.choose("Load theirs")
        self.commit("Written meanwhile")
        self.let_go()
        self.assertEqual(self.first_text(), "Written meanwhile")
        self.assertEqual(self.evaluate("DiagramEditor.state.blocked"), "conflict")

    def test_a_label_typed_in_the_panel_while_their_version_loads_is_kept(self) -> None:
        self.open_conflict()
        self.evaluate("DiagramEditor.select([DiagramEditor.state.diagram.edges[0].id])")
        field = "[...document.querySelectorAll('#inspector input[type=text]')].find((f) => f.dataset.field === 'label')"
        self.wait_for(f"!!{field}")
        self.choose("Load theirs")
        self.evaluate(f"{field}.focus()")
        self.chrome.call("Input.insertText", {"text": "typed"}, self.session)
        self.let_go()
        self.assertIn("typed", self.evaluate("DiagramEditor.state.diagram.edges[0].label"))
        self.assertEqual(self.evaluate("[DiagramEditor.state.blocked, window.__trazoTestErrors]"), ["conflict", []])

    def test_a_refused_save_is_retried_after_the_text_editor_closes(self) -> None:
        self.open_diagram("example")
        self.commit("Kept")
        self.evaluate("DiagramEditor.commit('bad', d => { d.nodes[0].fill = 'no-such-colour'; })")
        self.hold_fetch("/__diagrams/file/example", "fileHeld", "releaseFile")
        self.evaluate("DiagramEditor.save(false); null")
        self.wait_for("window.fileHeld")
        self.evaluate("DiagramEditor.run('undo'); DiagramEditor.save(true); DiagramEditor.startTextEdit('b');"
                      " releaseFile().then(() => { window.fetch = window.trazoFetch;"
                      " return new Promise((resolve) => setTimeout(resolve, 300)); })")
        self.evaluate("DiagramEditor.finishTextEdit(true)")
        self.wait_for("document.querySelector('#status').textContent === 'Saved'")
        self.assertIn("Kept", self.path.read_text(encoding="utf-8"))

    def test_an_edit_made_while_my_version_is_written_is_saved_after_it(self) -> None:
        self.open_conflict()
        self.choose("Keep mine")
        self.commit("Written meanwhile")
        self.evaluate("releaseFile().then(() => { window.fetch = window.trazoFetch; })")
        self.wait_for("document.querySelector('#status').textContent === 'Saved'")
        self.assertIn("Written meanwhile", self.path.read_text(encoding="utf-8"))

    def test_undoing_a_change_before_the_server_refuses_it_saves_the_rest(self) -> None:
        self.open_diagram("example")
        self.commit("Kept")
        self.evaluate("DiagramEditor.commit('bad', d => { d.nodes[0].fill = 'no-such-colour'; })")
        self.hold_fetch("/__diagrams/file/example", "fileHeld", "releaseFile")
        self.evaluate("DiagramEditor.save(true); null")
        self.wait_for("window.fileHeld")
        self.evaluate("DiagramEditor.run('undo'); clearTimeout(DiagramEditor.state.saveTimer);"
                      " releaseFile().then(() => { window.fetch = window.trazoFetch; })")
        self.wait_for("document.querySelector('#status').textContent === 'Saved'")
        self.assertIn("Kept", self.path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
