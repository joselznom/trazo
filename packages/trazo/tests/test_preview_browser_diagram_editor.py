import json
import time
import unittest

from _diagram_editor import DiagramEditorTestCase

from trazo import diagram


class DiagramEditorBrowserTests(DiagramEditorTestCase):
    def test_pointer_move_before_geometry_loads_does_not_throw(self):
        self.chrome.call("Page.enable", None, self.session)
        self.chrome.call("Page.addScriptToEvaluateOnNewDocument", {"source": """
          (() => {
            const origFetch = window.fetch;
            window.__releasePayload = null;
            window.__payloadHeld = false;
            window.fetch = (url, options) => {
              if (String(url).includes('/__diagrams/payload/')) {
                window.__payloadHeld = true;
                return new Promise((resolve, reject) => {
                  window.__releasePayload = () => origFetch(url, options).then(resolve, reject);
                });
              }
              return origFetch(url, options);
            };
          })();"""}, self.session)
        self.chrome.call(
            "Page.navigate",
            {"url": self.url.replace("/manuscript.html", "/diagrams#example")},
            self.session,
        )
        self.wait_for("document.readyState === 'complete' && window.__payloadHeld === true")
        x, y = self.point("#viewport")
        self.mouse("mouseMoved", x, y)
        self.mouse("mousePressed", x, y)
        self.mouse("mouseMoved", x + 40, y + 20)
        self.mouse("mouseReleased", x + 40, y + 20)
        self.evaluate("window.__releasePayload && window.__releasePayload()")
        self.wait_for("!!document.querySelector('#paper svg')")
        self.assertEqual(self.evaluate("window.__trazoTestErrors"), [])

    def test_the_selection_follows_the_system_colour_scheme_under_the_auto_theme(self):
        self.open_diagram("example")
        self.evaluate("DiagramEditor.select(['a'])")
        outline = "getComputedStyle(document.querySelector('#overlay rect[stroke-width=\"1.5\"]')).stroke"
        for scheme, accent in (("light", "rgb(209, 74, 34)"), ("dark", "rgb(255, 122, 82)")):
            with self.subTest(scheme=scheme):
                self.chrome.call("Emulation.setEmulatedMedia", {"features": [
                    {"name": "prefers-color-scheme", "value": scheme}]}, self.session)
                self.assertEqual(self.evaluate(outline), accent)

    def test_undo_while_editing_new_node_text_does_not_throw(self):
        self.open_diagram("example")
        self.click('button[data-tool="text"]')
        self.click("#viewport", 0.45, 0.45)
        self.wait_for("!!document.querySelector('.text-editor')")
        self.chrome.call("Input.insertText", {"text": "draft"}, self.session)
        self.click('button[data-action="undo"]')
        self.wait_for("!document.querySelector('.text-editor')")
        self.assertEqual(self.evaluate("window.__trazoTestErrors"), [])

    def test_inspector_align_while_editing_text_keeps_both_changes(self):
        self.chrome.call("Page.enable", None, self.session)
        self.chrome.call("Page.addScriptToEvaluateOnNewDocument", {"source": """
          (() => {
            const origFetch = window.fetch;
            window.__checkHeld = false;
            window.__releaseCheck = null;
            window.fetch = (url, options) => {
              if (String(url).includes('/__diagrams/check/example')) {
                window.__checkHeld = true;
                return new Promise((resolve, reject) => {
                  window.__releaseCheck = () => origFetch(url, options).then(resolve, reject);
                });
              }
              return origFetch(url, options);
            };
          })();"""}, self.session)
        self.open_diagram("example")
        self.wait_for("window.__checkHeld === true")
        self.evaluate("DiagramEditor.startTextEdit('a', true)")
        self.wait_for("!!document.querySelector('.text-editor')")
        self.chrome.call("Input.insertText", {"text": "DRAFT"}, self.session)
        x, y = self.point('button[title="Centre"]')
        self.mouse("mousePressed", x, y)
        self.evaluate("window.__releaseCheck && window.__releaseCheck()")
        self.wait_for("document.querySelector('#lint .source-note')?.textContent.includes('Checked on disk')")
        self.mouse("mouseReleased", x, y)
        self.wait_for("!document.querySelector('.text-editor')")
        node = self.evaluate("DiagramEditor.state.diagram.nodes.find((n) => n.id === 'a')")
        self.assertEqual(node["text"], "DRAFT")
        self.assertEqual(node["align"], "center")
        self.assertEqual(self.evaluate("window.__trazoTestErrors"), [])

    def test_inspector_non_commit_button_while_editing_commits_text_first(self):
        self.open_diagram("example")
        self.evaluate("DiagramEditor.startTextEdit('a', true)")
        self.wait_for("!!document.querySelector('.text-editor')")
        self.chrome.call("Input.insertText", {"text": "DRAFT"}, self.session)
        x, y = self.evaluate("""(() => {
          const btn = [...document.querySelectorAll('#inspector button')].find((b) => b.textContent.includes('Copy style'));
          btn.scrollIntoView({ block: 'center' });
          const r = btn.getBoundingClientRect();
          return [r.left + r.width * 0.5, r.top + r.height * 0.5];
        })()""")
        self.mouse("mousePressed", float(x), float(y))
        time.sleep(0.05)
        self.mouse("mouseReleased", float(x), float(y))
        self.wait_for("!document.querySelector('.text-editor')")
        self.wait_for("document.querySelector('.pk-toast')?.textContent.includes('Copied the style of a')")
        node = self.evaluate("DiagramEditor.state.diagram.nodes.find((n) => n.id === 'a')")
        self.assertEqual(node["text"], "DRAFT")
        self.assertEqual(self.evaluate("window.__trazoTestErrors"), [])

    def test_a_new_bend_goes_where_the_line_already_passes(self):
        path = diagram.diagram_path("example")
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["nodes"][0]["y"], spec["nodes"][1]["y"] = 2, 16
        spec["edges"][0]["waypoints"] = [[50, 16]]
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.open_checked_diagram("example")
        bends = "DiagramEditor.state.diagram.edges[0].waypoints"
        to_client = """(([x, y]) => { const r = document.querySelector('#paper').getBoundingClientRect();
          const z = DiagramEditor.state.view.zoom; return [r.left + x * z, r.top + y * z]; })"""
        self.evaluate("DiagramEditor.select(['ab'])")
        self.wait_for("!!document.querySelector('#overlay [data-role=waypoint-add]')")
        with self.subTest("the + handle, on the stretch before the bend"):
            handle = self.evaluate(f"{to_client}(['cx', 'cy'].map((k) =>"
                                   " Number(document.querySelector('#overlay [data-role=waypoint-add]').getAttribute(k))))")
            target = self.evaluate(f"{to_client}([42, 4])")
            self.mouse("mousePressed", *handle)
            self.mouse("mouseMoved", *target)
            self.mouse("mouseReleased", *target)
            self.assertEqual(self.evaluate(bends), [[42, 4], [50, 16]])
        with self.subTest("a double click between two bends"):
            self.mouse_double_click(*self.evaluate(f"{to_client}([46, 4])"))
            self.assertEqual(self.evaluate(bends), [[42, 4], [46, 4], [50, 16]])

    def test_a_double_click_reaches_what_the_pressed_handle_covers(self):
        path = diagram.diagram_path("example")
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["edges"][0].update({"from": "a.center", "waypoints": [[42, 4], [50, 26]]})
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.open_checked_diagram("example")
        with self.subTest("a bend"):
            self.evaluate("DiagramEditor.select(['ab'])")
            self.mouse_double_click(*self.point("#overlay [data-role=waypoint]"))
            self.assertEqual(self.evaluate("DiagramEditor.state.diagram.edges[0].waypoints"), [[50, 26]])
        with self.subTest("the anchor at the centre of a box, where an edge starts"):
            centre = self.node_client_point("a")
            self.evaluate("DiagramEditor.select(['a'])")
            self.assertEqual(self.evaluate(f"document.elementFromPoint(...{list(centre)}).dataset.role"), "anchor")
            self.mouse_double_click(*centre)
            self.assertEqual(self.evaluate("DiagramEditor.state.editing?.id"), "a")

    def test_ungrouping_a_group_and_the_group_inside_it_frees_every_node(self):
        path = diagram.diagram_path("example")
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["nodes"] += [{**spec["nodes"][0], "id": "c", "y": 23, "h": 5},
                          {"id": "inner", "kind": "group", "children": ["b", "c"]},
                          {"id": "outer", "kind": "group", "children": ["a", "inner"]}]
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.open_diagram("example")
        for selection in (["outer", "inner"], ["inner", "outer"]):
            with self.subTest(selection=selection):
                self.evaluate(f"DiagramEditor.select({selection}); DiagramEditor.run('ungroup')")
                self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes.map((n) => n.id)"), ["a", "b", "c"])
                self.assertEqual(sorted(self.evaluate("DiagramEditor.state.sel")), ["a", "b", "c"])
                self.evaluate("DiagramEditor.run('undo')")

    def test_ids_that_every_javascript_object_has_work_like_the_others(self):
        path = diagram.diagram_path("example")
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["panels"] = [{"id": "valueOf", "x": 50, "y": 0, "w": 39, "h": 30}]
        spec["nodes"][0]["id"], spec["edges"][0]["from"] = "constructor", "constructor.right"
        spec["nodes"][1].update(panel="valueOf", x=5)
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.open_diagram("example")
        self.assertEqual(self.evaluate("[...document.querySelectorAll('#layers .lid')].map((n) => n.textContent)"),
                         ["valueOf", "b", "constructor", "ab"])
        x, y = self.node_client_point("constructor")
        self.mouse("mousePressed", x + 30, y)
        self.mouse("mouseReleased", x + 30, y)
        self.assertEqual(self.evaluate("DiagramEditor.state.sel"), ["constructor"])

    def test_groups_and_raw_items_with_such_ids_can_be_selected(self):
        path = diagram.diagram_path("example")
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec["nodes"].append({"id": "toString", "kind": "group", "children": ["a"]})
        spec["edges"][0]["from"] = "toString.right"
        spec["raw"] = [{"id": "constructor", "svg": "<circle cx='10' cy='10' r='2'/>"}]
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.open_diagram("example")
        self.assertEqual(self.evaluate("DiagramEditor.state.boxes.toString.box"),
                         self.evaluate("DiagramEditor.state.boxes.a.box"))
        for element in ("toString", "constructor"):
            self.evaluate(f"DiagramEditor.select(['{element}'])")
            self.assertEqual(self.evaluate("DiagramEditor.state.sel"), [element])

    def test_the_text_editor_changes_only_what_the_author_types(self):
        path = diagram.diagram_path("example")
        spec = json.loads(path.read_text(encoding="utf-8"))
        texts = ["5\u00a0mm", [{"t": "A\n"}, {"t": ""}, {"t": "\u00a0"}, {"t": "B"}]]
        for node, text in zip(spec["nodes"], texts, strict=True):
            node["text"] = text
        path.write_text(json.dumps(spec), encoding="utf-8")
        self.open_diagram("example")
        for node_id in ("a", "b"):
            self.evaluate(f"DiagramEditor.startTextEdit('{node_id}')")
            self.evaluate("DiagramEditor.finishTextEdit(true)")
        self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes.map((n) => n.text)"), texts)
        self.assertEqual(self.evaluate("DiagramEditor.state.undo.length"), 0)
        for node_id in ("a", "b"):
            self.evaluate(f"DiagramEditor.startTextEdit('{node_id}')")
            self.chrome.call("Input.insertText", {"text": " wide"}, self.session)
            self.evaluate("DiagramEditor.finishTextEdit(true)")
        self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes.map((n) => n.text)"),
                         ["5\u00a0mm wide", [*texts[1][:-1], {"style": "node-body", "t": "B wide"}]])
        self.evaluate("DiagramEditor.startTextEdit('b'); getSelection().selectAllChildren(document.querySelector('.text-editor').lastChild);"
                      " document.execCommand('delete')")
        self.evaluate("DiagramEditor.finishTextEdit(true)")
        self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes[1].text"), texts[1][:-1])
        self.evaluate("DiagramEditor.startTextEdit('b'); getSelection().selectAllChildren(document.querySelector('.text-editor').firstChild);"
                      " document.execCommand('delete')")
        self.evaluate("DiagramEditor.finishTextEdit(true)")
        self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes[1].text"), texts[1][1:-1])
        self.evaluate("DiagramEditor.run('undo'); DiagramEditor.startTextEdit('b'); getSelection().collapse(document.querySelector('.text-editor div').firstChild, 1)")
        self.chrome.call("Input.insertText", {"text": "+"}, self.session)
        self.evaluate("DiagramEditor.finishTextEdit(true)")
        self.assertEqual(self.evaluate("DiagramEditor.state.diagram.nodes[1].text[0].t"), "A+\n")

    def test_switching_diagrams_while_load_is_in_flight_does_not_leak_text_edit(self):
        second_path = diagram.diagram_path("example2")
        second_spec = json.loads(diagram.diagram_path("example").read_text(encoding="utf-8"))
        second_spec["nodes"][0]["text"] = "Second"
        second_path.write_text(json.dumps(second_spec, indent=2) + "\n", encoding="utf-8")
        self.addCleanup(second_path.unlink, missing_ok=True)

        self.chrome.call("Page.enable", None, self.session)
        self.chrome.call("Page.addScriptToEvaluateOnNewDocument", {"source": """
          (() => {
            const origFetch = window.fetch;
            window.__releaseSecond = null;
            window.__secondHeld = false;
            window.fetch = (url, options) => {
              if (String(url).includes('/__diagrams/file/example2')) {
                window.__secondHeld = true;
                return new Promise((resolve, reject) => {
                  window.__releaseSecond = () => origFetch(url, options).then(resolve, reject);
                });
              }
              return origFetch(url, options);
            };
          })();"""}, self.session)
        self.open_diagram("example")
        self.evaluate("location.hash = 'example2'")
        self.wait_for("window.__secondHeld === true")

        self.evaluate("DiagramEditor.startTextEdit('a', true)")
        if self.evaluate("!!document.querySelector('.text-editor')"):
            self.chrome.call("Input.insertText", {"text": "LEAKED"}, self.session)

        self.evaluate("window.__releaseSecond && window.__releaseSecond()")
        self.wait_for(
            "DiagramEditor.state.name === 'example2' && !!document.querySelector('#paper svg')"
        )
        self.click("#docname")
        self.wait_for("!document.querySelector('.text-editor')")

        node_second = self.evaluate("DiagramEditor.state.diagram.nodes.find((n) => n.id === 'a')")
        disk_first = json.loads(diagram.diagram_path("example").read_text(encoding="utf-8"))
        self.assertEqual(node_second["text"], "Second")
        self.assertEqual(disk_first["nodes"][0]["text"], "Input")
        self.assertEqual(self.evaluate("window.__trazoTestErrors"), [])

    def node_client_point(self, node_id: str) -> tuple[float, float]:
        x, y = self.evaluate(f"""(() => {{
          const box = DiagramEditor.state.boxes[{json.dumps(node_id)}].box;
          const rect = document.querySelector('#viewport').getBoundingClientRect();
          const v = DiagramEditor.state.view;
          return [rect.left + v.x + (box[0] + box[2] / 2) * v.zoom, rect.top + v.y + (box[1] + box[3] / 2) * v.zoom];
        }})()""")
        return float(x), float(y)

    def js_errors(self):
        return self.evaluate("window.__trazoTestErrors.filter((e) => !e.resource)")

    def assert_stale_hits_blocked_while_loading_second(self, old_point: tuple[float, float], first_node: str) -> None:
        self.wait_for("window.payloadHeld && DiagramEditor.state.name === 'second' && !!DiagramEditor.state.diagram")
        self.assertIsNone(self.evaluate("DiagramEditor.state.geo"))
        self.assertEqual(self.evaluate("DiagramEditor.state.boxes"), {})
        self.mouse("mouseMoved", *old_point)
        self.mouse("mousePressed", *old_point)
        self.mouse("mouseReleased", *old_point)
        self.assertEqual(self.js_errors(), [])
        self.assertIsNone(self.evaluate("DiagramEditor.state.hover"))
        self.assertEqual(self.evaluate("DiagramEditor.state.sel"), [])
        self.evaluate("window.releasePayload()")
        self.wait_for("!!DiagramEditor.state.geo && !!DiagramEditor.state.boxes.only_second")
        self.assertNotIn(first_node, self.evaluate("Object.keys(DiagramEditor.state.boxes)"))
        self.assertEqual(self.js_errors(), [])

    def test_returning_to_landing_clears_geo_and_boxes_and_blocks_stale_hits_on_next_open(self):
        self.prepare_second_diagram()
        self.open_diagram("example")
        first_node = self.evaluate("DiagramEditor.state.diagram.nodes[0].id")
        self.assertTrue(self.evaluate("!!DiagramEditor.state.geo && Object.keys(DiagramEditor.state.boxes).length > 0"))
        old_point = self.node_client_point(first_node)

        self.evaluate("document.querySelector('#home').click()")
        self.wait_for("document.body.classList.contains('is-landing') && !document.querySelector('#landing').hidden")
        self.assertIsNone(self.evaluate("DiagramEditor.state.geo"))
        self.assertEqual(self.evaluate("DiagramEditor.state.boxes"), {})
        self.assertIsNone(self.evaluate("DiagramEditor.state.hover"))
        self.assertEqual(self.evaluate("DiagramEditor.state.sel"), [])

        self.hold_fetch("/__diagrams/payload/second", "payloadHeld", "releasePayload")
        self.evaluate("document.querySelector('#landing a.dcard[href=\"#second\"]').click()")
        self.assert_stale_hits_blocked_while_loading_second(old_point, first_node)

    def test_switching_diagrams_directly_clears_stale_geo_while_loading(self):
        self.prepare_second_diagram()
        self.open_diagram("example")
        first_node = self.evaluate("DiagramEditor.state.diagram.nodes[0].id")
        before_first = diagram.diagram_path("example").read_text(encoding="utf-8")
        old_point = self.node_client_point(first_node)

        self.hold_fetch("/__diagrams/payload/second", "payloadHeld", "releasePayload")
        self.hold_fetch("/__diagrams/file/second", "fileHeld", "releaseFile")
        self.evaluate("location.hash = 'second'")
        self.wait_for("window.fileHeld")
        self.assertIsNone(self.evaluate("DiagramEditor.state.diagram"))
        self.assertIsNone(self.evaluate("DiagramEditor.state.geo"))
        self.assertEqual(self.evaluate("DiagramEditor.state.boxes"), {})
        self.assertEqual(self.evaluate("document.querySelectorAll('#inspector button, #layers button').length"), 0)
        self.mouse("mouseMoved", *old_point)
        self.mouse("mousePressed", *old_point)
        self.mouse("mouseMoved", old_point[0] + 25, old_point[1] + 15)
        self.mouse("mouseReleased", old_point[0] + 25, old_point[1] + 15)
        self.assertEqual(self.js_errors(), [])
        self.assertIsNone(self.evaluate("DiagramEditor.state.hover"))
        self.assertEqual(self.evaluate("DiagramEditor.state.sel"), [])
        self.assertEqual(diagram.diagram_path("example").read_text(encoding="utf-8"), before_first)

        self.evaluate("window.releaseFile()")
        self.assert_stale_hits_blocked_while_loading_second(old_point, first_node)
        self.assertEqual(diagram.diagram_path("example").read_text(encoding="utf-8"), before_first)


if __name__ == "__main__":
    unittest.main()
