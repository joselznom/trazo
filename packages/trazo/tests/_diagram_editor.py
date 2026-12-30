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

    def open_checked_diagram(self, name: str) -> None:
        """Also wait for the first check, which follows the redraws of opening: a redraw during a press loses a double click."""
        self.open_diagram(name)
        self.wait_for("document.querySelector('#lint .source-note')?.textContent.includes('Checked on disk')")

    def point(self, selector: str, fx: float = 0.5, fy: float = 0.5) -> tuple[float, float]:
        x, y = self.evaluate(
            f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();"
            f" return [r.left + r.width * {fx}, r.top + r.height * {fy}]; }})()"
        )
        return float(x), float(y)

    def click(self, selector: str, fx: float = 0.5, fy: float = 0.5) -> None:
        self.click_at(*self.point(selector, fx, fy))

    def prepare_second_diagram(self):
        second_path = diagram.diagram_path("second")
        self.keep_files(second_path, *diagram.export_paths("second"))
        second = {
            "schema_version": 1,
            "canvas": {"width_mm": 120, "height_mm": 60, "grid": 1},
            "panels": [],
            "nodes": [{"id": "only_second", "kind": "box", "x": 80, "y": 35, "w": 30, "h": 15, "text": "Second"}],
            "edges": [],
            "raw": [],
        }
        second_path.write_text(json.dumps(second), encoding="utf-8")

    def hold_fetch(self, needle: str, flag: str, release: str, *, at_load: bool = False) -> None:
        """Hold the next requests to `needle`; the page's `release` lets the last one go and returns its answer.
        `trazoFetch` is the page's own fetch. With `at_load`, hold those of the pages opened next, from their start."""
        script = f"""(() => {{
          const orig = window.fetch;
          window.trazoFetch ??= orig;
          window[{json.dumps(flag)}] = false;
          let go;
          window[{json.dumps(release)}] = () => go?.();
          window.fetch = (url, options) => {{
            if (String(url).includes({json.dumps(needle)})) {{
              window[{json.dumps(flag)}] = true;
              return new Promise((resolve) => {{ go = () => {{
                const answer = orig(url, options);
                resolve(answer);
                return answer;
              }}; }});
            }}
            return orig(url, options);
          }};
        }})()"""
        if at_load:
            self.chrome.call("Page.addScriptToEvaluateOnNewDocument", {"source": script}, self.session)
        else:
            self.evaluate(script)
