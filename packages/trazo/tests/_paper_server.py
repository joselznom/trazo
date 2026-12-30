"""A disposable paper behind the preview's server, for tests that send it requests."""

import contextlib
import http.client
import json
import shutil
import tempfile
import threading
import unittest
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import _support

from trazo import diagram, preview, table
from trazo.local_server import LocalServer

GET = object()
SOURCE = "manuscript/main/01_introduction.md"


class PaperServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = LocalServer(("127.0.0.1", 0), preview.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def call(self, path: str, body: Any = GET, content_type: str = "application/json") -> tuple[int, Any]:
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            conn.request("GET" if body is GET else "POST", path,
                         None if body is GET else json.dumps(body),
                         {"Content-Type": content_type})
            response = conn.getresponse()
            data = response.read()
            if response.headers.get_content_type() == "application/json":
                return response.status, json.loads(data)
            return response.status, data.decode("utf-8")
        finally:
            conn.close()

    def edit(self, kind: str, text: str) -> tuple[str, dict[str, Any]]:
        """The endpoint and body of an editor save that sets `text` in the fixture's
        "results" table (its spec, or the shared spec) or "example" diagram."""
        if kind == "diagram":
            _, state = self.call("/__diagrams/file/example")
            state["diagram"]["nodes"][0]["text"] = text
            return "/__diagrams/file/example", {"diagram": state["diagram"], "base_sha256": state["sha256"]}
        _, state = self.call("/__table?label=results")
        return "/__table" + ("/shared" if kind == "shared" else ""), {
            "label": "results", "ops": [{"op": "set", "value": text,
                                         "path": "maps.method.forest" if kind == "shared" else "title"}],
            "base_sha256": state["shared"]["sha256"] if kind == "shared" else state["sha256"]}

    @contextlib.contextmanager
    def paper(self) -> Iterator[None]:
        """The paper's sources and review state, put back after."""
        folders = [preview.REVIEW_DIR, table.SPEC_DIR, table.OUTPUT_DIR, diagram.diagram_path("example").parent,
                   (_support.ROOT / SOURCE).parent]
        with tempfile.TemporaryDirectory() as kept:
            copies = [(folder, Path(kept, str(n))) for n, folder in enumerate(folders) if folder.exists()]
            for folder, copy in copies:
                shutil.copytree(folder, copy)
            try:
                yield
            finally:
                for folder in folders:
                    shutil.rmtree(folder, ignore_errors=True)
                for folder, copy in copies:
                    shutil.copytree(copy, folder)
