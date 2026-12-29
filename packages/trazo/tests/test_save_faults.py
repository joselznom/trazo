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

from trazo import diagram, portable, preview, source_publish, table

STEPS = ((os, "replace"), (os, "fsync"), (tempfile, "mkstemp"), (source_publish, "exchange"), (source_publish, "sync"))
DAMAGED = (b"", b"{", b"\xff\xfe", b"null", b"3", b'"text"', b"{}", b"[]", b"[1]", b'[{"kind": 1}]', b'{"files": 1}')
CONFUSED = ("TypeError", "KeyError", "AttributeError", "IndexError", "UnicodeDecodeError")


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


def content(path: Path) -> Any:
    """What a file says: its bytes, or its comments without the id and times each save gives them."""
    data = path.read_bytes() if path.exists() else b""
    if path != preview.COMMENTS_PATH or not data:
        return data
    return [{key: value for key, value in comment.items() if key not in ("id", "created", "updated")} for comment in json.loads(data)]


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
            with self.paper():
                self.assertEqual(self.call(*self.request(kind, "Refused by the disk"))[0], 200)
                saved = content(path)
            for step in self.steps(kind):
                with self.subTest(kind=kind, step=step), self.paper():
                    before = content(path)
                    request = self.request(kind, "Refused by the disk")
                    with Disk(step, refuse) as disk:
                        status, result = self.call(*request)
                    self.assertGreaterEqual(disk.count, step, "the disk was not reached")
                    self.assertIn(content(path), (before, saved), "the file holds neither version")
                    if status == 200:
                        self.assertEqual(content(path), saved, "a save that failed was reported as done")
                    else:
                        self.assertTrue(result["error"])
                    status, result = self.call(*self.request(kind, "Saved after it"))
                    self.assertEqual(status, 200, result)
                    self.assertIn(b"Saved after it", path.read_bytes())

    def test_text_another_program_writes_at_any_step_is_never_lost(self) -> None:
        self.write_at_every_step()

    def test_nor_on_a_disk_that_cannot_swap_two_files(self) -> None:
        with patch.object(portable, "filesystem_type", return_value="exfat"):
            self.write_at_every_step()

    def test_nor_where_an_open_file_cannot_be_replaced(self) -> None:
        with patch.object(portable, "filesystem_type", return_value="exfat"), \
             patch.object(source_publish, "renames_over_open_files", return_value=False):
            self.write_at_every_step()

    def write_at_every_step(self) -> None:
        for kind in ("table", "shared", "diagram", "source"):
            path = self.target(kind)
            for step in self.steps(kind):
                with self.subTest(kind=kind, step=step), self.paper():
                    request = self.request(kind, "Saved in the page")
                    theirs = path.read_bytes().rstrip() + b"\n\n"
                    published = []

                    def write() -> None:
                        published.append(b"Saved in the page" in path.read_bytes())
                        path.write_bytes(theirs)
                    with Disk(step, write):
                        status, result = self.call(*request)
                    self.assertIn(status, (200, 409), result)
                    everywhere = [p.read_bytes() for p in _support.ROOT.rglob("*") if p.is_file()]
                    self.assertIn(theirs, everywhere, "the other program's text is gone")
                    if published == [False]:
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
        except KeyError:
            return self.call({"table": "/__table?label=results", "source": f"/__source?file={SOURCE}"}.get(kind, "/__comments"))


if __name__ == "__main__":
    unittest.main()
