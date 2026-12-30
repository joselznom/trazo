"""A request with one part missing or wrong never reaches a server error, on every route that saves.

Each request below saves as it is, which the test checks first, so what is wrong with a
spoiled one is met where the route uses it.
"""

import contextlib
import inspect
import json
import re
import unittest
from collections.abc import Iterator
from itertools import product
from typing import Any
from unittest.mock import patch

import _support
from _paper_server import SOURCE, PaperServer

from trazo import preview, preview_blocks, review, table_editor

PAPER = """# Introduction

We studied many patients.

They were followed for a year.

![Flow of patients.](figures/a.png){#fig:flow}

| A | B |
|---|---|
| 1 | 2 |

Table: Counts. {#tbl:counts}
"""
ANCHOR = {"text": "many patients", "prefix": "We studied ", "suffix": "."}
FIRST, SECOND = "We studied many patients.", "They were followed for a year."
WRONG = (None, 7, -1, 1.5, True, "", "../../x", "\0", [], [None], ["x", 1], {}, {"a": 1})
Request = tuple[str, dict[str, Any]]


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


class Requests:
    """One method per request: it leaves the paper ready for it and returns it."""

    def __init__(self, test: PaperServer, newline: str) -> None:
        self.test, self.newline = test, newline
        (_support.ROOT / SOURCE).write_text(PAPER, encoding="utf-8", newline=newline)

    def get(self, path: str) -> Any:
        return self.test.call(path)[1]

    def saved(self, request: Request) -> Any:
        status, result = self.test.call(*request)
        self.test.assertEqual(status, 200, (request, result))
        self.test.assertNotIn("refused", result, request)
        return result

    def key(self, words: str) -> str:
        return next(b.key for b in preview_blocks.editable(PAPER) if PAPER[b.at:b.end] == words)

    def comment(self, status: str = "open", kind: str = "comment") -> str:
        added = self.saved(("/__comments", {"op": "add", "doc": "manuscript", "comment": "Note", "para": "Introduction ¶1",
                                            "kind": kind, "anchor": ANCHOR}))
        identifier = added["comments"][-1]["id"]
        if status != "open":
            self.saved(("/__comments", {"op": "update", "id": identifier, "status": status}))
        return identifier

    def add_comment(self) -> Request:
        return "/__comments", {"op": "add", "doc": "manuscript", "comment": "Note", "para": "Introduction ¶1",
                               "kind": "comment", "anchor": ANCHOR}

    def update_comment(self) -> Request:
        return "/__comments", {"op": "update", "doc": "manuscript", "id": self.comment(), "comment": "x", "status": "review"}

    def reply(self) -> Request:
        return "/__comments", {"op": "reply", "id": self.comment(), "text": "x", "by": "agent", "status": "review"}

    def delete_highlight(self) -> Request:
        return "/__comments", {"op": "delete", "ids": [self.comment(kind="highlight")]}

    def purge(self) -> Request:
        return "/__comments", {"op": "purge", "ids": [self.comment("done")]}

    def undo_comment(self) -> Request:
        self.comment()
        return "/__comments", {"op": "undo", "doc": "manuscript"}

    def review_update(self) -> Request:
        return "/__review", {"scope": "document", "op": "update", "id": self.comment(), "status": "done"}

    def source(self) -> Request:
        return "/__source", {"file": SOURCE, "text": PAPER + "\nMore.\n", "base_sha256": self.get(f"/__source?file={SOURCE}")["sha256"]}

    def undo_source(self) -> Request:
        self.saved(self.source())
        return "/__source", {"op": "undo", "file": SOURCE}

    def edits(self, op: str) -> Request:
        self.get("/__edits?doc=manuscript")
        (_support.ROOT / SOURCE).write_text(PAPER.replace("many", "several"), encoding="utf-8", newline=self.newline)
        pending = self.get("/__edits?doc=manuscript")["edits"]
        return "/__edits", {"op": op, "doc": "manuscript", "edits": [{"file": SOURCE, "id": pending[0]["id"]}]}

    def accept(self) -> Request:
        return self.edits("accept")

    def reject(self) -> Request:
        return self.edits("reject")

    def undo_accept(self) -> Request:
        self.saved(self.accept())
        return "/__edits", {"op": "undo", "doc": "manuscript"}

    def block(self) -> Request:
        return "/__block", {"file": SOURCE, "h": self.key(FIRST), "before": FIRST, "after": "We studied some patients."}

    def block_kept(self) -> Request:
        return "/__block", {**self.block()[1], "keep": True}

    def block_markdown(self) -> Request:
        return "/__block", {"file": SOURCE, "h": self.key(FIRST), "markdown": "We *studied* patients."}

    def join(self) -> Request:
        return "/__block", {"file": SOURCE, "h": self.key(SECOND), "before": SECOND, "after": SECOND,
                            "previous": FIRST, "into": self.key(FIRST)}

    def block_format(self) -> Request:
        return "/__block-format", {"file": SOURCE, "h": self.key(FIRST), "before": FIRST, "style": "strong", "from": 3, "to": 10}

    def figure_text(self) -> Request:
        state = self.get("/__figure-text?doc=manuscript&id=fig:flow")
        return "/__figure-text", {"op": "save", "doc": "manuscript", "id": "fig:flow", "caption": "New.", "base_sha256": state["sha256"]}

    def markdown_caption(self) -> Request:
        state = self.get("/__table-caption?doc=manuscript&id=tbl:counts")
        return "/__table-caption", {"op": "save", "doc": "manuscript", "id": "tbl:counts", "base_sha256": state["sha256"],
                                    "changes": {"caption": "New.", "note": "A note."}}

    def spec_caption(self) -> Request:
        state = self.get("/__table-caption?doc=manuscript&id=tbl:results")
        return "/__table-caption", {"op": "save", "doc": "manuscript", "id": "tbl:results", "base_sha256": state["sha256"],
                                    "changes": {"title": "New.", "note": "A note."}}

    def locate(self) -> Request:
        return "/__locate", {"file": SOURCE, "text": FIRST, "source": PAPER}

    def table(self) -> Request:
        path, request = self.test.edit("table", "New title.")
        return path, {**request, "hidden": False}

    def table_columns(self) -> Request:
        path, request = self.table()
        columns = [{"id": "a", "field": "cohort", "header": "A"}, {"id": "b", "field": "n", "header": "B", "align": "right"}]
        return path, {**request, "ops": [{"op": "set", "path": "columns", "value": columns}, {"op": "set", "path": "highlight", "value": []}]}

    def table_shared(self) -> Request:
        return self.test.edit("shared", "RF")

    def table_undo(self) -> Request:
        self.saved(self.table())
        return "/__table/undo", {"label": "results", "hidden": False}

    def table_preview(self) -> Request:
        return "/__table/preview", {"label": "results", "hidden": False,
                                    "spec": {"data": "results", "title": "T", "columns": [{"id": "a", "field": "cohort", "header": "A"}]}}

    def table_new(self) -> Request:
        return "/__table/new", {"title": "T", "file": SOURCE, "line": 1, "rows": [["a", "b"], ["1", "2"]]}

    def table_check(self) -> Request:
        return "/__table/convert", {"op": "check", "doc": "manuscript", "id": "tbl:counts"}

    def table_convert(self) -> Request:
        state = self.saved(self.table_check())
        return "/__table/convert", {"op": "convert", "doc": "manuscript", "id": "tbl:counts", "base_sha256": state.get("sha256")}

    def table_comment(self) -> Request:
        return "/__review", {"scope": "table", "op": "add", "table": "results", "comment": "x",
                             "target": {"column": "cohort", "row": {"cohort": "site1"}}}

    def diagram(self) -> Request:
        path, request = self.test.edit("diagram", "New box")
        return path, {**request, "autosave": True, "client": "c", "label": "text"}

    def diagram_comment(self) -> Request:
        return "/__review", {"scope": "diagram", "op": "add", "diagram": "example", "comment": "x",
                             "target": "a", "point": [1, 2]}

    def build(self) -> Request:
        return "/__build-docx", {"doc": "manuscript", "authors": True, "toc": True}

    def cancel(self) -> Request:
        return "/__cancel-docx", {}


NAMES = [name for name, member in vars(Requests).items()
         if inspect.isfunction(member) and inspect.signature(member, eval_str=True).return_annotation == Request and name != "edits"]


class MalformedRequests(PaperServer):
    @contextlib.contextmanager
    def ready(self, name: str, newline: str = "\n") -> Iterator[tuple[Requests, Request]]:
        with self.paper(), patch.object(preview.DOCX_JOB, "start", return_value=True), \
             patch.object(preview.DOCX_JOB, "stop", return_value=True):
            requests = Requests(self, newline)
            yield requests, getattr(requests, name)()

    def test_every_route_has_a_request_that_saves(self) -> None:
        paths = set()
        for name, newline in product(NAMES, ("\n", "\r\n")):
            with self.subTest(request=name, newline=newline), self.ready(name, newline) as (requests, request):
                requests.saved(request)
                paths.add(re.sub(r"^/__diagrams/.*", "", request[0]))
        named = {*re.findall(r'"(/__[a-z/-]+)"', inspect.getsource(preview.post_route) + inspect.getsource(review.post_route)),
                 *table_editor.POST}
        self.assertEqual(named - paths, set())

    def test_no_malformed_request_is_a_server_error(self) -> None:
        for name in NAMES:
            with self.ready(name) as (_, (_, request)):
                left = len(list(spoiled(request)))
            while left:
                with self.ready(name) as (_, (path, request)):
                    bodies, status = list(spoiled(request)), 0
                    while left and status != 200:  # one that was accepted may have changed the paper
                        left -= 1
                        body = bodies[left]
                        status, result = self.call(path, body)
                        with self.subTest(request=name, body=json.dumps(body)):
                            self.assertLess(status, 500, result)


if __name__ == "__main__":
    unittest.main()
