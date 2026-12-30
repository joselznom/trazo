"""Viewer regressions in Chrome: the diagram editor exports what it saves."""

import json
import unittest
from unittest import mock

import _support
from _preview_browser import PreviewBrowserTestCase

from trazo import diagram


class DiagramExportTests(PreviewBrowserTestCase):
    def open_diagram(self, data=None):
        from trazo import diagram_editor
        diagram_editor.shutdown()
        self.path = _support.ROOT / "figures/diagrams/example.json"
        self.keep_files(self.path, *diagram.export_paths("example"))
        self.addCleanup(diagram_editor.shutdown)
        if data is not None:
            self.path.write_text(json.dumps(data))
        self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", "/diagrams#example")}, self.session)
        self.wait_for("document.querySelector('#lint .source-note')?.textContent.includes('Checked on disk')")
        self.evaluate("""window.toasts = [];
            new MutationObserver(() => toasts.push(document.querySelector('#toast').textContent))
              .observe(document.querySelector('#toast'), {childList: true, subtree: true});""")

    def edit_text(self, text):
        self.evaluate(f"DiagramEditor.commit('text', d => {{ d.nodes[0].text = {json.dumps(text)}; }})")
        self.wait_for("!DiagramEditor.state.saving && JSON.stringify(DiagramEditor.state.diagram) === DiagramEditor.state.disk.json")
        self.assertIn(text, self.path.read_text())

    def test_a_save_exports_the_figure_quietly(self):
        self.open_diagram()
        self.edit_text("Exported after the save")
        self.wait_for("DiagramEditor.state.exporting")
        self.wait_for("!DiagramEditor.state.exporting")
        self.wait_for("document.querySelector('#export-state').textContent === 'Export current'")
        self.assertEqual(diagram.export_state(self.path), "current")
        self.assertIn("Exported after the save", (diagram.EXTERNAL_DIR / "example.svg").read_text())
        self.assertFalse(self.evaluate("toasts.some(t => t.includes('Exported'))"))
        with self.subTest("and the state of the export stays in view"):
            self.assertFalse(self.evaluate("""new Promise((resolve) => {
              const state = document.querySelector('#export-state');
              let vanished = false;
              new MutationObserver(() => { vanished ||= state.hidden; }).observe(state, {attributes: true});
              setTimeout(() => resolve(vanished), 4500);
            })"""))

    def test_undoing_a_refused_change_saves_and_exports_again(self):
        self.open_diagram()
        self.evaluate("DiagramEditor.commit('good', d => { d.nodes[0].text = 'Kept'; })")
        self.evaluate("DiagramEditor.commit('bad', d => { d.nodes[0].fill = 'no-such-colour'; })")
        self.wait_for("DiagramEditor.state.blocked === 'invalid' && !document.querySelector('#banner').hidden")
        self.evaluate("DiagramEditor.run('undo')")
        self.assertTrue(self.evaluate("document.querySelector('#banner').hidden"))
        self.wait_for("document.querySelector('#status').textContent === 'Saved'")
        self.assertIn("Kept", self.path.read_text())
        self.wait_for("document.querySelector('#export-state').textContent === 'Export current'")

    def test_the_choices_of_a_conflict_say_when_the_server_does_not_answer(self):
        self.open_diagram()
        self.evaluate("DiagramEditor.commit('mine', d => { d.nodes[0].text = 'Mine'; })")
        self.path.write_text(self.path.read_text().replace("Input", "Theirs"))
        self.evaluate("DiagramEditor.save(false)")
        self.wait_for("DiagramEditor.state.blocked === 'conflict'")
        self.evaluate("window.fetch = () => Promise.reject(new TypeError('Failed to fetch'))")
        for choice, message in (("Load theirs", "Could not load the file"), ("Keep mine", "Keep mine failed")):
            with self.subTest(choice=choice):
                self.evaluate("document.querySelector('#status').click()")
                self.evaluate(f"""[...document.querySelectorAll('#banner button')]
                  .find(b => b.textContent === {json.dumps(choice)}).click()""")
                self.wait_for(f"document.querySelector('#banner .msg').textContent.startsWith({json.dumps(message)})")

    def test_an_export_already_running_is_retried_once(self):
        from trazo import diagram_editor
        from trazo.local_server import Conflict
        self.open_diagram()
        with mock.patch.object(diagram_editor, "start_export", side_effect=Conflict("an export is already running")) as start:
            self.edit_text("Saved while another export runs")
            self.evaluate("new Promise(resolve => setTimeout(resolve, 5000))")
        self.assertEqual(start.call_count, 2)
        self.assertFalse(self.evaluate("DiagramEditor.state.exporting"))

    def test_a_draft_is_not_exported(self):
        data = json.loads((_support.ROOT / "figures/diagrams/example.json").read_text())
        data["meta"] = {**data.get("meta", {}), "draft": True}
        self.open_diagram(data)
        for path in diagram.export_paths("example"):
            path.unlink(missing_ok=True)
        self.edit_text("A draft stays unexported")
        self.evaluate("new Promise(resolve => setTimeout(resolve, 2500))")
        self.assertFalse(self.evaluate("DiagramEditor.state.exporting"))
        self.assertFalse(any(path.exists() for path in diagram.export_paths("example")))


if __name__ == "__main__":
    unittest.main()
