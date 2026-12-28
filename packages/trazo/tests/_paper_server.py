"""A disposable paper behind the preview's server, for tests that send it requests."""

import contextlib
import shutil
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path

import _support
from test_save_history import SaveHistoryTests

from trazo import diagram, preview, table
from trazo.local_server import LocalServer

SOURCE = "manuscript/main/01_introduction.md"


class PaperServer(unittest.TestCase):
    server: LocalServer
    call = SaveHistoryTests.call
    edit = SaveHistoryTests.edit

    @classmethod
    def setUpClass(cls) -> None:
        SaveHistoryTests.setUpClass.__func__(cls)  # type: ignore[attr-defined]

    @classmethod
    def tearDownClass(cls) -> None:
        SaveHistoryTests.tearDownClass.__func__(cls)  # type: ignore[attr-defined]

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
