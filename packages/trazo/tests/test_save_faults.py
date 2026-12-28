"""Every save, with the disk refusing each step in turn, and with another program writing at each step.

The steps are found by running the save once, so a new write in a save is covered without a new test.
"""

import contextlib
import errno
import json
import os
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import _support
from _paper_server import SOURCE, PaperServer

from trazo import diagram, preview, source_publish, table

STEPS = ((os, "replace"), (os, "fsync"), (tempfile, "mkstemp"), (source_publish, "exchange"), (source_publish, "sync"))
DAMAGED = (b"", b"{", b"\xff\xfe", b"null", b"3", b'"text"', b"{}", b"[]", b"[1]", b'[{"kind": 1}]', b'{"files": 1}')
CONFUSED = ("TypeError", "KeyError", "AttributeError", "IndexError", "UnicodeDecodeError")  # not an answer to an author


class Disk:
    """Counts the steps that change the disk and runs `act` before the one numbered `at`."""

    def __init__(self, at: int = -1, act: Callable[[], None] = lambda: None) -> None:
        self.at, self.act, self.count = at, act, 0

    def __enter__(self) -> "Disk":
        self.patches = contextlib.ExitStack()
        for module, name in STEPS:
            real = getattr(module, name)
            self.patches.enter_context(patch.object(module, name, self.step(real)))
        return self

    def __exit__(self, *failure: Any) -> None:
        self.patches.close()

    def step(self, real: Callable[..., Any]) -> Callable[..., Any]:
        def run(*args: Any, **kwargs: Any) -> Any:
            self.count += 1
            if self.count == self.at:
                self.act()
            return real(*args, **kwargs)
        return run


def refuse() -> None:
    raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))


class SaveFaults(PaperServer):
    def target(self, kind: str) -> Path:
        return {"table": table.spec_path("results"), "shared": table.SHARED_PATH, "comment": preview.COMMENTS_PATH,
                "diagram": diagram.diagram_path("example"), "source": _support.ROOT / SOURCE}[kind]

    def request(self, kind: str, text: str) -> tuple[str, dict[str, Any]]:
        if kind == "comment":
            return "/__comments", {"op": "add", "doc": "manuscript", "comment": text, "para": "Introduction ¶1"}
        if kind == "source":
            _, state = self.call(f"/__source?file={SOURCE}")
            return "/__source", {"file": SOURCE, "text": f"{state['text']}\n{text}\n", "base_sha256": state["sha256"]}
        return self.edit(kind, text)

    def steps(self, kind: str) -> range:
        with self.paper(), Disk() as disk:
            status, result = self.call(*self.request(kind, "Counting the steps"))
            self.assertEqual(status, 200, result)
        self.assertGreater(disk.count, 0, "the save went through none of the known steps")
        return range(1, disk.count + 1)

    def test_a_full_disk_at_any_step_leaves_the_old_or_the_new_text_and_the_next_save_works(self) -> None:
        for kind in ("table", "shared", "diagram", "source", "comment"):
            path = self.target(kind)
            for step in self.steps(kind):
                with self.subTest(kind=kind, step=step), self.paper():
                    before = path.read_bytes() if path.exists() else b""
                    request = self.request(kind, "Refused by the disk")
                    with Disk(step, refuse):
                        status, result = self.call(*request)
                    after = path.read_bytes() if path.exists() else b""
                    self.assertTrue(after == before or b"Refused by the disk" in after, "the file holds neither version")
                    if status == 200:
                        self.assertIn(b"Refused by the disk", after, "a save that failed was reported as done")
                    else:
                        self.assertTrue(result["error"])
                    if after:
                        after.decode("utf-8")
                    status, result = self.call(*self.request(kind, "Saved after it"))
                    self.assertEqual(status, 200, result)
                    self.assertIn(b"Saved after it", path.read_bytes())

    def test_text_another_program_writes_at_any_step_is_never_lost(self) -> None:
        for kind in ("table", "shared", "diagram", "source"):
            path = self.target(kind)
            for step in self.steps(kind):
                with self.subTest(kind=kind, step=step), self.paper():
                    request = self.request(kind, "Saved in the page")
                    theirs = path.read_bytes().rstrip() + b"\n\n"
                    published = []

                    def write(path: Path = path, theirs: bytes = theirs, published: list[bool] = published) -> None:
                        published.append(b"Saved in the page" in path.read_bytes())
                        path.write_bytes(theirs)
                    with Disk(step, write):
                        status, result = self.call(*request)
                    self.assertIn(status, (200, 409), result)
                    everywhere = [p.read_bytes() for p in _support.ROOT.rglob("*") if p.is_file()]
                    self.assertIn(theirs, everywhere, "the other program's text is gone")
                    if published == [False]:  # else they wrote over the finished save, as any program may
                        self.assertTrue(any(b"Saved in the page" in data for data in everywhere), "the saved text is gone")

    def test_a_damaged_review_file_is_set_aside_or_named_in_the_answer(self) -> None:
        state = {"table": [table.HISTORY_PATH], "diagram": [diagram.HISTORY_PATH],
                 "source": [preview.FILE_HISTORY_PATH, preview.EDITS_PATH], "comment": [preview.COMMENTS_PATH, preview.HISTORY_PATH]}
        for kind, files in state.items():
            for file in files:
                for damaged in DAMAGED:
                    with self.subTest(kind=kind, file=file.name, damaged=damaged), self.paper():
                        file.parent.mkdir(parents=True, exist_ok=True)
                        file.write_bytes(damaged)
                        answers = [self.attempt(kind) for _ in range(2)]
                        for status, result in answers:
                            self.assertFalse(any(name in json.dumps(result) for name in CONFUSED), result)
                        status, result = answers[-1]
                        self.assertTrue(status == 200 or str(file) in result["error"], answers)

    def attempt(self, kind: str) -> tuple[int, Any]:
        try:
            return self.call(*self.request(kind, "Saved beside a damaged file"))
        except KeyError:  # the editor's page answered with an error in place of the text
            return self.call({"table": "/__table?label=results", "source": f"/__source?file={SOURCE}"}.get(kind, "/__comments"))


if __name__ == "__main__":
    unittest.main()
