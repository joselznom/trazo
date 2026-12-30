"""Diagram checks, patches, drawings and exports."""

import contextlib
import io
import json
import unittest
from pathlib import Path

import _support

from trazo import diagram, table_cli


class ValidationTests(unittest.TestCase):
    def test_new_rejects_invalid_heights_without_creating_a_file(self):
        for index, height in enumerate(("0", "-1", "nan", "inf")):
            name = f"invalid-height-{index}"
            path = diagram.diagram_path(name)
            with self.subTest(height=height), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(diagram.main(["new", name, "--height", height]), 1)
                self.assertFalse(path.exists())

    def test_fixture_diagram_is_valid(self):
        data, _ = diagram.read_diagram(diagram.diagram_path("example"))
        self.assertEqual(diagram.validate(data, diagram.load_tokens()), [])

    def test_unknown_colour_is_an_error(self):
        data, _ = diagram.read_diagram(diagram.diagram_path("example"))
        data["nodes"][0]["fill"] = "no-such-colour"
        codes = [i["code"] for i in diagram.validate(data, diagram.load_tokens())]
        self.assertEqual(codes, ["unknown-token"])

    def test_a_line_break_at_the_end_of_a_name_or_reference_is_an_error(self):
        data, _ = diagram.read_diagram(diagram.diagram_path("example"))
        data["panels"] = [{"id": "p", "x": 0, "y": 0, "w": 5, "h": 5, "embed": f"{diagram.EMBED_DIR}/plot.svg\n"}]
        data["nodes"] += [{"id": "c\n", "kind": "text", "x": 0, "y": 0},
                          {"id": "d", "kind": "image", "x": 0, "y": 0, "w": 5, "h": 5, "src": "figures/photo.png\n"}]
        data["edges"][0]["to"] += "\n"
        messages = " | ".join(i["message"] for i in diagram.validate(data, diagram.load_tokens()))
        for part in ("'embed' must be", "'id' must match", "'src' must be", "'to' must be"):
            self.assertIn(part, messages)
        with self.assertRaisesRegex(diagram.DiagramError, "invalid diagram name"):
            diagram.diagram_path("example\n")

    def test_render_refuses_a_resolution_that_is_not_above_zero(self):
        for dpi in ("0", "-300", "nan", "inf"):
            with self.subTest(dpi=dpi), contextlib.redirect_stderr(io.StringIO()) as printed:
                self.assertEqual(diagram.main(["render", "example", "--dpi", dpi]), 1)
                self.assertIn("dpi must be a number above 0", printed.getvalue())


class PatchTests(unittest.TestCase):
    def setUp(self):
        self.path = _support.ROOT / "patched.json"
        self.addCleanup(self.path.unlink, missing_ok=True)
        self.addCleanup(diagram.HISTORY_PATH.unlink, missing_ok=True)

    def remove(self, element: str, **content) -> dict:
        """The diagram after `patch` removed the element with cascade."""
        self.path.write_text(json.dumps({"schema_version": 1, "canvas": {"width_mm": 89, "height_mm": 30}, **content}))
        ops = self.path.with_name("ops.json")
        self.addCleanup(ops.unlink, missing_ok=True)
        ops.write_text(json.dumps({"op": "remove", "id": element, "cascade": True}))
        self.assertEqual(diagram.main(["patch", str(self.path), str(ops)]), 0)
        return json.loads(self.path.read_text())

    def test_removing_the_last_shape_of_a_group_also_removes_the_arrow_of_the_group(self):
        box = {"kind": "box", "x": 5, "y": 5, "w": 10, "h": 10}
        left = self.remove("a", nodes=[{"id": "a", **box}, {"id": "b", **box}, {"id": "g", "kind": "group", "children": ["a"]}],
                           edges=[{"id": "e", "from": "g.right", "to": "b.left"}])
        self.assertEqual(([node["id"] for node in left["nodes"]], left["edges"]), (["b"], []))

    def test_a_locked_arrow_is_not_removed_with_the_shape_it_joins(self):
        box = {"kind": "box", "x": 5, "y": 5, "w": 10, "h": 10}
        nodes = [{"id": "a", **box}, {"id": "b", **box}, {"id": "g", "kind": "group", "children": ["a"]}]
        for end in ("a.right", "g.right"):
            edges = [{"id": "e", "from": end, "to": "b.left", "locked": True}]
            with self.subTest(end=end), self.assertRaisesRegex(diagram.DiagramError, "'e' is locked"):
                diagram.apply_op({"nodes": [dict(n) for n in nodes], "edges": edges}, {"op": "remove", "id": "a", "cascade": True})

    def test_the_shapes_of_a_removed_panel_stay_where_they_are(self):
        left = self.remove("p", panels=[{"id": "p", "x": 50, "y": 20, "w": 30, "h": 10}],
                           nodes=[{"id": "c", "kind": "text", "x": 2, "y": 3, "panel": "p"},
                                  {"id": "g", "kind": "group", "children": ["c"], "panel": "p"}])
        self.assertEqual(left["nodes"], [{"id": "c", "kind": "text", "x": 52, "y": 23},
                                         {"id": "g", "kind": "group", "children": ["c"]}])

    def test_a_panel_with_a_position_that_is_not_a_number_can_be_removed(self):
        for position in (None, "50"):
            with self.subTest(position=position):
                left = self.remove("p", panels=[{"id": "p", "x": position, "y": 20, "w": 30, "h": 10}],
                                   nodes=[{"id": "c", "kind": "text", "x": 2, "y": 3, "panel": "p"}])
                self.assertEqual(left["nodes"], [{"id": "c", "kind": "text", "x": 2, "y": 23}])

    def test_operations_that_are_not_utf_8_are_refused_with_a_message(self):
        ops = _support.ROOT / "ops.json"
        self.addCleanup(ops.unlink)
        ops.write_text('{"op": "remove", "id": "a"}', encoding="utf-16")
        for command, name in ((diagram, "example"), (table_cli, "results")):
            with self.subTest(command=command.__name__), contextlib.redirect_stderr(io.StringIO()) as printed:
                self.assertEqual(command.main(["patch", name, str(ops)]), 1)
                self.assertIn("operations are not valid JSON", printed.getvalue())


@unittest.skipUnless(diagram.CHROME and Path(diagram.CHROME).exists(), "needs Chrome")
class ChromeTests(unittest.TestCase):
    def test_check_and_export(self):
        self.assertEqual(diagram.main(["check", "example"]), 0)
        self.assertEqual(diagram.main(["export", "example"]), 0)
        for suffix in ("svg", "pdf", "png"):
            self.assertTrue((_support.ROOT / f"figures/output/diagrams/example.{suffix}").is_file())
        self.assertEqual(diagram.main(["check", "--all", "--exports"]), 0)
        # Font bytes belong to the render revision even when JSON/tokens stay identical.
        font = _support.ROOT / ".trazo/fonts/BarlowSemiCondensed-Regular.ttf"
        original = font.read_bytes()
        try:
            font.write_bytes(original + b"\0")
            self.assertEqual(diagram.export_state(diagram.diagram_path("example")), "stale")
        finally:
            font.write_bytes(original)
        self.assertEqual(diagram.export_state(diagram.diagram_path("example")), "current")

    def test_export_all_exports_a_file_whose_name_is_not_ascii(self):
        example = diagram.diagram_path("example")
        accented = example.with_name("año.json")
        self.addCleanup(accented.unlink)
        accented.write_bytes(example.read_bytes())
        for path in diagram.export_paths("año"):
            self.addCleanup(path.unlink, missing_ok=True)
        self.assertEqual(diagram.main(["export", "--all"]), 0)
        self.assertEqual(diagram.export_state(accented), "current")
        self.assertIn("año".encode("utf-16-be").hex().encode(), diagram.export_paths("año")[1].read_bytes())


@unittest.skipUnless(diagram.CHROME and Path(diagram.CHROME).exists(), "needs Chrome")
class RendererTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chrome = diagram.Chrome()
        cls.addClassCleanup(cls.chrome.close)

    def render(self, **content) -> diagram.Rendered:
        path = _support.ROOT / "drawn.json"
        self.addCleanup(path.unlink, missing_ok=True)
        path.write_text(json.dumps({"schema_version": 1, "canvas": {"width_mm": 50, "height_mm": 30}, **content}))
        return diagram.process(path, self.chrome)

    def colour(self, svg: str, x: float, y: float) -> list[int]:
        """The colour of a 50 x 30 mm picture at (x, y) mm."""
        with self.chrome.target() as session:
            answer = self.chrome.call("Runtime.evaluate", {"awaitPromise": True, "returnByValue": True, "expression": f"""(async () => {{
              const picture = new Image();
              picture.src = "data:image/svg+xml," + encodeURIComponent({json.dumps(svg)});
              await picture.decode();
              const canvas = Object.assign(document.createElement("canvas"), {{width: 500, height: 300}});
              const ctx = canvas.getContext("2d");
              ctx.drawImage(picture, 0, 0, 500, 300);
              return [...ctx.getImageData({x * 10}, {y * 10}, 1, 1).data].slice(0, 3);
            }})()"""}, session)
        return answer["result"]["value"]

    def test_an_embedded_plot_keeps_its_picture(self):
        embed = _support.ROOT / diagram.EMBED_DIR / "plot.svg"
        embed.parent.mkdir(parents=True, exist_ok=True)
        self.addCleanup(embed.unlink)
        box, shape = 'viewBox="0 0 50 30"', '<rect id="r" class="r" width="50" height="30"/>'
        gradient = '<linearGradient id="g"><stop stop-color="#0f0"/></linearGradient>'
        for name, attributes, body in (
            ("a reference in quotes", box, gradient + """<rect width="50" height="30" style="fill: url('#g')"/>"""),
            ("a rule after @import", box, '<style>@import url("a.css?b=1;2"); .r { fill: #0f0 }</style>' + shape),
            ("a rule that names the root", f'{box} class="plot"', "<style>.plot .r { fill: #0f0 }</style>" + shape),
            ("a rule that names an id", box, "<style>#r { fill: #0f0 }</style>" + shape),
            ("a size in mm without a viewBox", "", '<rect width="100%" height="100%" fill="#0f0"/>'
             '<rect width="25mm" height="15mm" fill="#f00"/>'),
        ):
            with self.subTest(name):
                embed.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="50mm" height="30mm" {attributes}>{body}</svg>')
                drawn = self.render(panels=[{"id": "1p", "x": 0, "y": 0, "w": 50, "h": 30, "embed": diagram.rel(embed)}])
                self.assertEqual(drawn.errors, [])
                self.assertEqual(self.colour(drawn.output["svgText"], 37.5, 22.5), [0, 255, 0])

    def test_a_labelled_arrow_joins_boxes_that_touch(self):
        size = {"kind": "box", "y": 5, "w": 20, "h": 15}
        drawn = self.render(nodes=[{"id": "a", "x": 5, **size}, {"id": "b", "x": 25, **size}],
                            edges=[{"id": "ab", "from": "a.right", "to": "b.left", "label": "yes"}])
        self.assertEqual(drawn.errors, [])
        self.assertIn(">yes</text>", drawn.output["svgText"])

    def test_the_checks_skip_what_the_drawing_leaves_out(self):
        crowded = {"kind": "box", "x": 5, "y": 5, "w": 20, "h": 15}
        for name, content in (
            ("a hidden shape", {"nodes": [{"id": "a", **crowded}, {"id": "b", **crowded, "x": 15, "hidden": True}]}),
            ("a shape in a hidden panel", {"panels": [{"id": "p", "x": 0, "y": 0, "w": 9, "h": 9, "hidden": True}],
                                           "nodes": [{"id": "a", **crowded, "panel": "p"}]}),
            ("a shape in a hidden group", {"nodes": [{"id": "a", **crowded, "x": 45},
                                                     {"id": "g", "kind": "group", "children": ["a"], "hidden": True}]}),
            ("an arrow to a hidden shape", {"nodes": [
                {"id": "a", **crowded, "w": 5}, {"id": "b", **crowded, "x": 15, "w": 5},
                {"id": "c", **crowded, "x": 30, "w": 5, "hidden": True}],
                "edges": [{"id": "ac", "from": "a.right", "to": "c.left"}]}),
            ("a hidden fragment of SVG", {"raw": [{"id": "r", "svg": "<path/>", "hidden": True}]}),
        ):
            with self.subTest(name):
                self.assertEqual(self.render(**content).issues, [])
                shown = json.loads(json.dumps(content).replace('"hidden": true', '"hidden": false'))
                self.assertNotEqual(self.render(**shown).issues, [])


if __name__ == "__main__":
    unittest.main()
