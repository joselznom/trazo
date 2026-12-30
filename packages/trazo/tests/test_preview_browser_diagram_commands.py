"""Viewer regressions in Chrome: the tools, panels and commands of the diagram editor."""

import json
import unittest

from _diagram_editor import DiagramEditorTestCase

from trazo import diagram


class DiagramCommandsTests(DiagramEditorTestCase):
    def open_spec(self, **changes) -> dict:
        """Open the example diagram with these keys changed; its nodes are the boxes `a` and `b`."""
        path = diagram.diagram_path("example")
        spec = {**json.loads(path.read_text(encoding="utf-8")), **changes}
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.open_diagram("example")
        return spec

    def example_nodes(self) -> list[dict]:
        return json.loads(diagram.diagram_path("example").read_text(encoding="utf-8"))["nodes"]

    def items(self, collection: str) -> dict:
        items = self.evaluate(f"DiagramEditor.state.diagram.{collection}")
        return {item["id"]: item for item in items}

    def select(self, *ids: str) -> None:
        self.evaluate(f"DiagramEditor.select({json.dumps(ids)})")

    def press(self, selector: str) -> None:
        self.evaluate(f"document.querySelector({json.dumps(selector)}).click()")

    def type_position(self, value: str) -> None:
        self.evaluate("document.querySelector('#inspector [data-field=x]').focus()")
        self.chrome.call("Input.insertText", {"text": value}, self.session)

    def test_a_shape_stays_where_the_author_draws_it(self):
        self.open_spec(canvas={"width_mm": 89, "height_mm": 30, "grid": 5},
                       panels=[{"id": "gone", "x": 34, "y": 0, "w": 20, "h": 30, "hidden": True}])
        for tool, collection in (("box", "nodes"), ("panel", "panels")):
            with self.subTest("Alt leaves the grid and a hidden panel does not take the shape", tool=tool):
                self.click(f"button[data-tool={tool}]")
                for kind, x, y in (("mousePressed", 37.4, 2.4), ("mouseMoved", 48, 12), ("mouseReleased", 48, 12)):
                    x, y = self.evaluate(f"""(() => {{ const r = document.querySelector('#paper').getBoundingClientRect();
                      const z = DiagramEditor.state.view.zoom; return [r.left + {x} * z, r.top + {y} * z]; }})()""")
                    self.chrome.call("Input.dispatchMouseEvent", {
                        "type": kind, "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": 1, "modifiers": 1},
                        self.session)
                shape = self.evaluate(f"DiagramEditor.state.diagram.{collection}.at(-1)")
                self.assertAlmostEqual(shape["x"], 37.4, delta=0.2)
                self.assertAlmostEqual(shape["y"], 2.4, delta=0.2)
                self.assertNotIn("panel", shape)
                self.evaluate("DiagramEditor.finishTextEdit(false)")

    def test_enter_presses_the_focused_button(self):
        self.open_diagram("example")
        self.evaluate("DiagramEditor.select(['a']); document.querySelector('[data-action=zoomIn]').focus()")
        zoom = self.evaluate("DiagramEditor.state.view.zoom")
        self.chrome.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "text": "\r",
                                                    "windowsVirtualKeyCode": 13}, self.session)
        self.assertGreater(self.evaluate("DiagramEditor.state.view.zoom"), zoom)
        self.assertIsNone(self.evaluate("DiagramEditor.state.editing"))


if __name__ == "__main__":
    unittest.main()
