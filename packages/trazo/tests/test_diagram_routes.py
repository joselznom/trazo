"""The diagram editor's routes, directly and through the preview's real HTTP handler."""

import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import _support  # sets TRAZO_ROOT first

from trazo import diagram_editor, preview
from trazo.diagram_save import file_state
from trazo.local_server import Conflict, LocalServer, NotFound
from trazo.project import ASSETS_DIR

GET_PATHS = ("tokens", "values", "list", "embeds", "export",
             "file/example", "payload/example", "check/example")
POST_PATHS = ("file/example", "export/example")


class RouteTests(unittest.TestCase):
    def test_get_routes_exist_for_every_endpoint(self):
        for name in GET_PATHS:
            with self.subTest(name=name):
                self.assertTrue(callable(diagram_editor.get_route(f"/__diagrams/{name}", {})))

    def test_other_paths_are_not_diagram_routes(self):
        for path in ("/__status", "/__comments", "/__values", "/__tables", "/__diagrams",
                     "/diagrams", "/", "/figures/diagrams/example.json"):
            with self.subTest(path=path):
                self.assertIsNone(diagram_editor.get_route(path, {}))
                self.assertIsNone(diagram_editor.post_route(path, self.fail))

    def test_unknown_paths_inside_the_prefix_are_not_found(self):
        for path in ("/__diagrams/", "/__diagrams/nope", "/__diagrams/file", "/__diagrams/list/x",
                     "/__diagrams/export/example"):
            with self.subTest(get=path), self.assertRaises(NotFound):
                diagram_editor.get_route(path, {})()
        for path in ("/__diagrams/", "/__diagrams/nope", "/__diagrams/file", "/__diagrams/list",
                     "/__diagrams/tokens", "/__diagrams/check/example"):
            with self.subTest(post=path), self.assertRaises(NotFound):
                diagram_editor.post_route(path, self.fail)()

    def test_post_routes_read_the_body_only_when_run(self):
        reads = []
        body = lambda: reads.append(1) or {}  # noqa: E731
        for name in POST_PATHS:
            with self.subTest(name=name):
                self.assertTrue(callable(diagram_editor.post_route(f"/__diagrams/{name}", body)))
        self.assertEqual(reads, [])

    def test_names_are_percent_decoded_and_validated(self):
        route = diagram_editor.get_route("/__diagrams/file/exam%70le", {})
        self.assertEqual(route()["name"], "example")
        with self.assertRaises(diagram_editor.RequestError):
            diagram_editor.get_route("/__diagrams/file/..%2Fexample", {})()

    def test_reads_return_data(self):
        get = lambda path: diagram_editor.get_route(f"/__diagrams/{path}", {})()  # noqa: E731
        self.assertEqual([d["name"] for d in get("list")], ["example"])
        self.assertEqual(get("export")["state"], "idle")
        self.assertIsNotNone(get("payload/example")["payload"])

    def test_a_file_written_while_the_editor_reads_it_conflicts_with_the_next_save(self):
        path = diagram_editor.diagram_file("example")
        original = path.read_bytes()
        self.addCleanup(path.write_bytes, original)
        written = original.replace(b"Input", b"Agent")

        def write_then_state(file):
            file.write_bytes(written)
            return file_state(file)

        with patch.object(diagram_editor, "file_state", write_then_state):
            loaded = diagram_editor.get_diagram("example")
        with self.assertRaises(Conflict):
            diagram_editor.save_diagram("example", {"diagram": loaded["diagram"], "base_sha256": loaded["sha256"]})
        self.assertEqual(path.read_bytes(), written)


class ServedAssetTests(unittest.TestCase):
    def translate(self, url):
        handler = preview.Handler.__new__(preview.Handler)
        return Path(handler.translate_path(url))

    def test_every_editor_file_is_served_by_the_preview(self):
        files = sorted(p.name for p in (ASSETS_DIR / "diagram").iterdir() if p.is_file())
        self.assertIn("editor.js", files)
        for name in files:
            with self.subTest(name=name):
                path = self.translate(f"/__assets/diagram/{name}")
                self.assertEqual(path, ASSETS_DIR / "diagram" / name)
                self.assertTrue(path.is_file())

    def test_traversal_and_unknown_files_are_missing(self):
        for bad in ("/__assets/diagram/../preview/preview.js", "/__assets/diagram/%2e%2e/x.js",
                    "/__assets/diagram/nope.js", "/__assets/diagram/sub/x.js",
                    "/__assets/diagram/.hidden", "/__assets/diagram/..%2Frenderer.js",
                    "/trazo.toml", "/.trazo/fonts/OFL.txt"):
            with self.subTest(bad=bad):
                self.assertFalse(self.translate(bad).is_file())


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = LocalServer(("127.0.0.1", 0), preview.Handler)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def call(self, path, body=None, content_type="application/json"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": f"127.0.0.1:{self.port}"}
        if body is not None:
            headers["Content-Type"] = content_type
            conn.request("POST", path, json.dumps(body), headers)
        else:
            conn.request("GET", path, headers=headers)
        res = conn.getresponse()
        data = res.read()
        conn.close()
        try:
            return res.status, json.loads(data)
        except ValueError:
            return res.status, data.decode("utf-8")

    def test_page_assets_and_lists(self):
        for path in ("/diagrams", "/diagrams/"):
            status, page = self.call(path)
            self.assertEqual(status, 200)
            self.assertIn("/__assets/diagram/editor.js", page)
            self.assertIn('id="back"', page)
        status, text = self.call("/__assets/diagram/editor.js")
        self.assertEqual(status, 200)
        self.assertTrue(text)
        status, listing = self.call("/__diagrams/list")
        self.assertEqual((status, [d["name"] for d in listing]), (200, ["example"]))
        status, state = self.call("/__diagrams/file/example")
        self.assertEqual((status, state["name"]), (200, "example"))
        status, data = self.call("/__workspace")
        self.assertEqual(status, 200)
        self.assertIn("example", data["diagrams"]["diagrams"])
        self.assertEqual(data["diagrams"]["export"]["state"], "idle")

    def test_errors_are_json(self):
        self.assertEqual(self.call("/__diagrams/nope"), (404, {"error": "not found"}))
        self.assertEqual(self.call("/__diagrams/file/missing")[0], 404)
        self.assertEqual(self.call("/__diagrams/nope", {})[0], 404)

    def test_a_body_that_is_no_object_is_refused(self):
        for path in ("/__diagrams/file/example", "/__source", "/__table", "/__review"):
            for body in ([1], "x", 5):
                with self.subTest(path=path, body=body):
                    self.assertEqual(self.call(path, body), (400, {"error": "request body must be a JSON object"}))

    def test_posts_must_be_json(self):
        self.assertEqual(self.call("/__diagrams/export/example", {}, "text/plain")[0], 403)

    def test_invalid_element_references_are_validation_errors_and_leave_source_unchanged(self):
        original = diagram_editor.get_diagram("example")
        for field, value in (("id", []), ("kind", []), ("panel", []), ("children", [{}])):
            with self.subTest(field=field):
                data = json.loads(original["text"])
                data["nodes"][0][field] = value
                if field == "children":
                    data["nodes"][0]["kind"] = "group"
                status, result = self.call("/__diagrams/file/example", {
                    "diagram": data, "base_sha256": original["sha256"]})
                self.assertEqual(status, 422, result)
                self.assertTrue(result["issues"])
                self.assertEqual(diagram_editor.get_diagram("example")["text"], original["text"])

    def test_public_files_reject_file_and_directory_symlinks(self):
        with tempfile.TemporaryDirectory() as folder:
            outside = Path(folder) / "image.svg"
            outside.write_text("temporary figure")
            ordinary = _support.ROOT / "figures/output/diagrams/http-probe.svg"
            ordinary.parent.mkdir(parents=True, exist_ok=True)
            ordinary.write_text("ordinary figure")
            try:
                self.assertEqual(self.call("/figures/output/diagrams/http-probe.svg"), (200, "ordinary figure"))
                for _ in range(50):  # Windows: the server thread may still hold the file it served
                    try:
                        ordinary.unlink()
                        break
                    except PermissionError:
                        time.sleep(0.1)
                ordinary.symlink_to(outside)
                self.assertEqual(self.call("/figures/output/diagrams/http-probe.svg")[0], 404)
                directory = ordinary.parent / "http-linked"
                directory.symlink_to(Path(folder), target_is_directory=True)
                try:
                    self.assertEqual(self.call("/figures/output/diagrams/http-linked/image.svg")[0], 404)
                finally:
                    directory.unlink()
            finally:
                ordinary.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
