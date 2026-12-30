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

    def press_undo(self) -> None:
        self.chrome.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": "z", "code": "KeyZ", "modifiers": 2,
                                                    "windowsVirtualKeyCode": 90}, self.session)

    def type_position(self, value: str) -> None:
        """Type in one step, so that a redraw after the page's own reload cannot come between the focus and the text."""
        self.evaluate("document.querySelector('#inspector [data-field=x]').focus();"
                      f" document.execCommand('insertText', false, {json.dumps(value)})")

    def alt_mouse(self, kind: str, x: float, y: float) -> None:
        """A mouse event with Alt at this point of the figure, in millimetres."""
        x, y = self.evaluate(f"""(() => {{ const r = document.querySelector('#paper').getBoundingClientRect();
          const z = DiagramEditor.state.view.zoom; return [r.left + {x} * z, r.top + {y} * z]; }})()""")
        self.chrome.call("Input.dispatchMouseEvent", {
            "type": kind, "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": 1, "modifiers": 1}, self.session)

    def test_a_shape_stays_where_the_author_puts_it_with_alt(self):
        self.open_spec(canvas={"width_mm": 89, "height_mm": 30, "grid": 5},
                       panels=[{"id": "gone", "x": 34, "y": 0, "w": 20, "h": 30, "hidden": True}])
        for tool, collection in (("box", "nodes"), ("panel", "panels")):
            for way, end in (("drawn", (48, 12)), ("one click", (37.4, 2.4))):
                with self.subTest("Alt leaves the grid and a hidden panel does not take the shape", tool=tool, way=way):
                    self.click(f"button[data-tool={tool}]")
                    self.alt_mouse("mousePressed", 37.4, 2.4)
                    self.alt_mouse("mouseMoved", *end)
                    self.alt_mouse("mouseReleased", *end)
                    shape = self.evaluate(f"DiagramEditor.state.diagram.{collection}.at(-1)")
                    self.assertAlmostEqual(shape["x"], 37.4, delta=0.2)
                    self.assertAlmostEqual(shape["y"], 2.4, delta=0.2)
                    self.assertNotIn("panel", shape)
                    self.evaluate("DiagramEditor.finishTextEdit(false)")
                    self.evaluate("DiagramEditor.run('undo')")

    def test_enter_presses_the_focused_button(self):
        self.open_diagram("example")
        self.evaluate("DiagramEditor.select(['a']); document.querySelector('[data-action=zoomIn]').focus()")
        zoom = self.evaluate("DiagramEditor.state.view.zoom")
        self.chrome.call("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "text": "\r",
                                                    "windowsVirtualKeyCode": 13}, self.session)
        self.assertGreater(self.evaluate("DiagramEditor.state.view.zoom"), zoom)
        self.assertIsNone(self.evaluate("DiagramEditor.state.editing"))

    def test_dragging_a_number_label_follows_the_pointer_and_is_one_step_to_undo(self):
        self.open_spec(nodes=[*self.example_nodes(), {"id": "g", "kind": "group", "children": ["a"]}])
        for selected in ("a", "g"):
            with self.subTest(selected=selected):
                self.select(selected)
                self.wait_for(f"document.querySelector('#inspector .names b').textContent === '{selected}'")
                x, y = self.point("#inspector .num .lab")
                self.mouse("mousePressed", x, y)
                for step in range(1, 11):
                    self.mouse("mouseMoved", x + 3 * step, y)
                    if step == 5:
                        self.evaluate("new Promise((resolve) => setTimeout(resolve, 900))")
                self.mouse("mouseReleased", x + 30, y)
                self.wait_for("document.querySelector('#inspector [data-field=x]').value === '5'")
                self.assertEqual(self.items("nodes")["a"]["x"], 5)
                self.press_undo()
                self.assertEqual(self.items("nodes")["a"]["x"], 4)

    def test_the_styles_of_an_embedded_plot_keep_matching_after_its_ids_change(self):
        self.open_spec()
        plot = '''<svg xmlns="http://www.w3.org/2000/svg" id="fig" width="40mm" height="20mm" viewBox="0 0 40 20" filter="url(#fff)">
          <style>#fig { stroke: red } #a\\.b { fill: blue } rect[fill="#fff"] { opacity: 0.5 } :is(#a\\.b, .none) { stroke-width: 3 }
          use[href="#plain"] { opacity: 0.25 } [id=plain ] { stroke-width: 7 }
          rect[data-href="#plain"] { stroke-dasharray: 5 } use[*|href$='#plain'] { stroke-width: 2 }</style>
          <filter id="fff"/><rect id="a.b" width="9" height="9"/><rect id="plain" data-href="#plain" fill="#fff" width="9" height="9"/>
          <use id="copy" href="#plain"/></svg>'''
        styles = self.evaluate(f"""(() => {{
          const {{ svg }} = DiagramRenderer.render(
            {{ canvas: {{ width_mm: 80, height_mm: 40 }}, panels: [{{ id: "p", x: 0, y: 0, w: 60, h: 30, embed: "plot.svg" }}] }},
            {{ tokens: DiagramEditor.state.tokens, embeds: {{ "plot.svg": {json.dumps(plot)} }} }});
          document.body.append(svg);
          const style = (id) => getComputedStyle(svg.querySelector(`[id="p--${{id}}"]`));
          return [style("fig").stroke, style("fig").filter, style("a.b").fill, style("a.b").strokeWidth, style("plain").opacity,
            style("copy").opacity, style("plain").strokeWidth,
            style("plain").strokeDasharray, style("copy").strokeWidth];
        }})()""")
        self.assertEqual(styles, ["rgb(255, 0, 0)", 'url("#p--fff")', "rgb(0, 0, 255)", "3px", "0.5", "0.25", "7px", "5px", "2px"])

    def test_the_label_of_a_line_with_very_many_bends_goes_on_its_longest_part(self):
        self.open_spec()
        x, y = self.evaluate("""(() => {
          const { geometry, issues } = DiagramRenderer.render({
            canvas: { width_mm: 89, height_mm: 30 },
            nodes: [{ id: "a", kind: "box", x: 4, y: 8, w: 10, h: 14 }, { id: "b", kind: "box", x: 55, y: 8, w: 10, h: 14 }],
            edges: [{ id: "e", from: "a.right", to: "b.left", route: "straight", label: "long",
              waypoints: Array.from({ length: 160000 }, (_, i) => [20 + i % 2, 15]) }],
          }, { tokens: DiagramEditor.state.tokens });
          return issues.length ? issues : geometry.edges[0].label.box;
        })()""")[:2]
        self.assertGreater(x, 30)
        self.assertLess(y, 15)

    def test_a_group_goes_to_the_position_typed_with_enter(self):
        self.open_spec(nodes=[*self.example_nodes(), {"id": "g", "kind": "group", "children": ["a", "b"]}])
        self.select("g")
        self.type_position("6")
        self.key("Enter", 13)
        self.assertEqual([node.get("x") for node in self.items("nodes").values()], [6, 57, None])

    def test_a_click_on_a_layer_right_after_typing_saves_the_field_and_selects_the_layer(self):
        self.open_spec()
        self.select("a")
        self.type_position("7")
        self.click("#layers .layer[title=b]")
        self.assertEqual(self.items("nodes")["a"]["x"], 7)
        self.assertEqual(self.evaluate("DiagramEditor.state.sel"), ["b"])
        self.wait_for("document.querySelector('#layers .layer.on')?.title === 'b'")

    def test_different_strokes_show_as_mixed_and_can_be_cleared(self):
        a, b = self.example_nodes()
        self.open_spec(nodes=[{**a, "stroke": "outline"}, {**b, "stroke": "arrow"}])
        self.select("a", "b")
        chosen = "document.querySelector('#inspector [data-field=stroke]')"
        self.assertEqual(self.evaluate(f"{chosen}.selectedOptions[0].textContent"), "Mixed")
        self.evaluate(f"{chosen}.value = ''; {chosen}.dispatchEvent(new Event('change'))")
        self.assertFalse(any("stroke" in node for node in self.items("nodes").values()))

    def test_align_brings_a_panel_and_what_is_inside_it_to_the_same_line(self):
        a, b = self.example_nodes()
        self.open_spec(panels=[{"id": "p", "x": 10, "y": 0, "w": 40, "h": 30}],
                       nodes=[{**a, "x": 10, "w": 20, "panel": "p"}, {**b, "x": 2, "w": 5},
                              {"id": "g", "kind": "group", "children": ["a"]}], edges=[])
        for selection, panel_x, a_x in ((["p", "a"], 10, 0), (["p", "a", "b"], 2, 0),
                                       (["g", "a", "b"], 10, -8), (["p", "g", "b"], 2, 0)):
            with self.subTest(selection=selection):
                self.select(*selection)
                self.press("#inspector button[title='Align left']")
                nodes = self.items("nodes")
                self.assertEqual((self.items("panels")["p"]["x"], nodes["a"]["x"], nodes["b"]["x"]), (panel_x, a_x, 2))
                self.evaluate("DiagramEditor.run('undo')")

    def test_commands_for_several_elements_leave_the_locked_ones_as_they_are(self):
        a, b = self.example_nodes()
        locked = {**a, "fill": "field", "stroke": "outline", "locked": True}
        spec = self.open_spec(panels=[{"id": "p", "x": 60, "y": 20, "w": 20, "h": 8, "label": "C", "locked": True},
                                      {"id": "q", "x": 0, "y": 0, "w": 10, "h": 10, "label": "B"}],
                              nodes=[locked, b, {**b, "id": "c", "fill": "signal"}])
        for change in (
            "document.querySelector('#inspector [data-token=ink]').click()",
            "(s => { s.value = 'arrow'; s.dispatchEvent(new Event('change')); })"
            "(document.querySelector('#inspector [data-field=stroke]'))",
            "DiagramEditor.select(['c']); DiagramEditor.run('copyStyle');"
            " DiagramEditor.select(['a', 'b']); DiagramEditor.run('pasteStyle')",
        ):
            with self.subTest(change=change):
                self.select("a", "b")
                before = self.items("nodes")["b"]
                self.evaluate(change)
                self.assertEqual(self.items("nodes")["a"], locked)
                self.assertNotEqual(self.items("nodes")["b"], before)
        with self.subTest("a panel layout"):
            self.select()
            self.press("#inspector button[title^='Lay out 1x2']")
            panels = self.items("panels")
            self.assertEqual(panels["p"], spec["panels"][0])
            self.assertEqual(panels["q"], {"id": "q", "x": 0, "y": 0, "w": 43, "h": 30, "label": "A"})

    def test_deleting_all_of_a_group_is_refused_while_a_locked_edge_ends_at_the_group(self):
        a, b = self.example_nodes()
        spec = self.open_spec(nodes=[a, b, {"id": "inner", "kind": "group", "children": ["a"]},
                                     {"id": "outer", "kind": "group", "children": ["inner"]}],
                              edges=[{"id": "ab", "from": "outer.right", "to": "b.left", "locked": True}])
        self.select("a")
        self.evaluate("DiagramEditor.run('delete')")
        self.assertEqual(self.evaluate("document.querySelector('.pk-toast').textContent"),
                         "A locked edge is attached; nothing was deleted")
        self.assertEqual(self.items("nodes"), {node["id"]: node for node in spec["nodes"]})
        self.evaluate("DiagramEditor.commit('unlock', d => { delete d.edges[0].locked; }); DiagramEditor.run('delete')")
        self.assertEqual((list(self.items("nodes")), self.items("edges")), (["b"], {}))

    def test_a_shape_can_be_pasted_into_a_diagram_without_a_list_of_nodes(self):
        self.open_diagram("example")
        self.select("a")
        self.evaluate("DiagramEditor.run('copy')")
        bare = diagram.diagram_path("bare")
        self.keep_files(bare, *diagram.export_paths("bare"))
        bare.write_text(json.dumps({"schema_version": 1, "canvas": {"width_mm": 89, "height_mm": 30}}), encoding="utf-8")
        self.evaluate("location.hash = 'bare'")
        self.wait_for("DiagramEditor.state.name === 'bare' && !!DiagramEditor.state.geo")
        self.evaluate("DiagramEditor.run('paste')")
        self.assertEqual(list(self.items("nodes")), ["a"])


if __name__ == "__main__":
    unittest.main()
