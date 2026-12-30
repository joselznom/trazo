"""Shared setup for the browser tests of the diagram editor, on the fixture's diagram `example`."""

import json

from _preview_browser import PreviewBrowserTestCase

from trazo import diagram, diagram_editor


class DiagramEditorTestCase(PreviewBrowserTestCase):
    def setUp(self):
        super().setUp()
        self.keep_files(diagram.diagram_path("example"), diagram.HISTORY_PATH, *diagram.export_paths("example"))
        self.addCleanup(diagram_editor.shutdown)

    def open_diagram(self, name: str) -> None:
        self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", f"/diagrams#{name}")}, self.session)
        self.wait_for(f"window.DiagramEditor?.state?.name === {json.dumps(name)} && !!DiagramEditor.state.geo")

    def point(self, selector: str, fx: float = 0.5, fy: float = 0.5) -> tuple[float, float]:
        x, y = self.evaluate(
            f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();"
            f" return [r.left + r.width * {fx}, r.top + r.height * {fy}]; }})()"
        )
        return float(x), float(y)

    def click(self, selector: str, fx: float = 0.5, fy: float = 0.5) -> None:
        x, y = self.point(selector, fx, fy)
        self.mouse("mousePressed", x, y)
        self.mouse("mouseReleased", x, y)
