"""Viewer regressions in Chrome: the list of diagrams, moving between diagrams, and reloads from disk."""

import unittest

from _diagram_editor import DiagramEditorTestCase

from trazo import diagram


class DiagramPagesTests(DiagramEditorTestCase):
    def let_go(self, release: str) -> None:
        """Let a held request go and give the page time to use its answer."""
        self.evaluate(f"{release}().then(() => new Promise((resolve) => setTimeout(resolve, 300)))")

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


if __name__ == "__main__":
    unittest.main()
