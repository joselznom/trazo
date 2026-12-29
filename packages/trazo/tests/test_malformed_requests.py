"""A malformed request answers 4xx with a reason. It never reaches a server error or saves anything."""

import inspect
import json
import re
import unittest
from collections.abc import Iterator
from typing import Any
from unittest.mock import patch

from _paper_server import SOURCE, PaperServer

from trazo import preview, review, table_editor

COMMENT = {"op": "add", "doc": "manuscript", "comment": "Note", "para": "Introduction ¶1", "kind": "comment"}
# A request of each route and operation, valid or close to it: each field is spoiled in turn.
REQUESTS: list[tuple[str, dict[str, Any]]] = [
    ("/__comments", COMMENT),
    *(("/__comments", {"op": op, "id": "c1", "ids": ["c1"], "comment": "x", "text": "x", "by": "agent", "status": "open",
                       "anchor": {"quote": "a"}, "expect": "x"}) for op in ("update", "reply", "purge", "undo")),
    ("/__source", {"file": SOURCE, "text": "Text.\n", "base_sha256": "0" * 64}),
    ("/__source", {"op": "undo", "file": SOURCE, "expect": "x"}),
    *(("/__edits", {"op": op, "doc": "manuscript", "edits": [{"file": SOURCE, "id": "a"}], "undo": {SOURCE: "x"}})
      for op in ("accept", "reject", "undo")),
    *(("/__block", {"op": op, "file": SOURCE, "h": "a", "text": "x", "source": "x", "t": "x", "into": "a", "keep": "x",
                    "from": "x", "to": "y", "cells": [1], "block": "a", "mentions": ["x"]})
      for op in ("save", "undo", "split", "join")),
    ("/__block-format", {"file": SOURCE, "h": "a", "text": "x", "style": "strong", "from": 0, "to": 1, "point": 0}),
    ("/__figure-text", {"file": SOURCE, "id": "fig:a", "text": "x", "source": "x", "base_sha256": "x", "markdown": "x"}),
    ("/__table-caption", {"label": "results", "field": "title", "text": "x", "base_sha256": "x", "markdown": "x"}),
    ("/__locate", {"file": SOURCE, "text": "x", "source": "x"}),
    ("/__review", {"scope": "document", "op": "update", "id": "c1", "status": "resolved"}),
    ("/__table", {"label": "results", "base_sha256": "x", "hidden": False, "ops": [{"op": "set", "path": "title", "value": "x"}]}),
    ("/__table/preview", {"label": "results", "spec": {"data": "results", "columns": [{"field": "a"}]}, "hidden": False}),
    ("/__table/shared", {"label": "results", "base_sha256": "x", "ops": [{"op": "set", "path": "formats.a", "value": "x"}]}),
    ("/__table/undo", {"label": "results", "hidden": False}),
    ("/__table/new", {"title": "T", "file": SOURCE, "line": 1, "rows": [["a", "b"]]}),
    *(("/__table/convert", {"op": op, "doc": "manuscript", "id": "tbl:a"}) for op in ("check", "convert", "undo")),
    ("/__table-comments", {"op": "add", "table": "results", "comment": "x", "target": {"kind": "cell", "row": {"a": "b"}}}),
    ("/__diagrams/comments", {"op": "add", "diagram": "example", "comment": "x", "target": "a", "point": [1, 2]}),
    ("/__diagrams/file/example", {"diagram": {"nodes": [{"id": "a", "text": "x"}], "edges": [{"from": "a", "to": "b"}],
                                              "canvas": {"width_mm": 10}}, "base_sha256": "x", "autosave": True, "client": "c"}),
    ("/__build-docx", {"doc": "manuscript", "authors": True}),
    ("/__cancel-docx", {}),
]
WRONG = (None, 7, -1, 1.5, True, "", "../../x", "\0", [], [None], ["x", 1], {}, {"a": 1})


def spoiled(value: Any) -> Iterator[Any]:
    """`value` with one part missing or of another type."""
    yield from (wrong for wrong in WRONG if wrong != value)
    if isinstance(value, dict):
        for key, part in value.items():
            yield {k: v for k, v in value.items() if k != key}
            yield from ({**value, key: changed} for changed in spoiled(part))
    elif isinstance(value, list):
        for at, part in enumerate(value):
            yield from ([*value[:at], changed, *value[at + 1:]] for changed in spoiled(part))


class MalformedRequests(PaperServer):
    def test_every_route_has_a_request_here(self) -> None:
        named = {*re.findall(r'"(/__[a-z/-]+)"', inspect.getsource(preview.post_route) + inspect.getsource(review.post_route)),
                 *table_editor.POST}
        self.assertEqual(named - {path for path, _ in REQUESTS}, set())

    def test_no_malformed_request_is_a_server_error(self) -> None:
        for path, request in REQUESTS:
            with self.paper(), patch.object(preview.DOCX_JOB, "start", return_value=True):
                for body in spoiled(request):
                    if body is None:  # without a body, call() sends a GET
                        continue
                    status, result = self.call(path, body)
                    if status >= 500:
                        with self.subTest(path=path, body=json.dumps(body)):
                            self.fail(result["error"])


if __name__ == "__main__":
    unittest.main()
