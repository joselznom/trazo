"""Run every test against a temporary copy of tests/fixture.

trazo reads the project when it is imported, so test modules import this
module before any trazo module.
"""

import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest.mock import Mock

FIXTURE = Path(__file__).resolve().parent / "fixture"
_TMP = Path(tempfile.mkdtemp(prefix="trazo-test-"))
atexit.register(shutil.rmtree, _TMP, True)
ROOT = (_TMP / "project").resolve()
shutil.copytree(FIXTURE, ROOT)
os.environ["TRAZO_ROOT"] = str(ROOT)
os.environ.pop("PREVIEW_REVIEW_DIR", None)


def env(root, **extra):
    """The environment of a subprocess that works on the project at `root` with this checkout's trazo."""
    from trazo.project import PACKAGE_DIR
    return {**os.environ, "TRAZO_ROOT": str(root), "PYTHONPATH": str(PACKAGE_DIR.parent), **extra}


def trazo(root, *args, timeout=180, **extra):
    """Run a trazo command in the project at `root`; `extra` goes to its environment."""
    return subprocess.run([sys.executable, "-m", "trazo", *args], cwd=root, env=env(root, **extra),
                          capture_output=True, text=True, timeout=timeout)


def docx_text(file):
    """The text of a Word file's body; `file` is its path or an open file."""
    with zipfile.ZipFile(file) as archive:
        return "".join(ET.fromstring(archive.read("word/document.xml")).itertext())


def introduction(case):
    """(path, text) of the fixture's introduction, which is put back after the test `case`."""
    source = ROOT / "manuscript/main/01_introduction.md"
    text = source.read_text(encoding="utf-8")
    case.addCleanup(source.write_text, text, encoding="utf-8")
    return source, text


def watch(passes, *edits):
    """Run the preview's watcher for `passes` passes; the nth of `edits` is called in its wait before the nth pass."""
    from trazo import preview
    waits = 0

    def wait(_):
        nonlocal waits
        waits += 1
        if waits <= len(edits):
            edits[waits - 1]()
        return waits > passes

    # Through stop_event, not a patched time.sleep: another thread's sleep would count as a pass.
    preview.watch(stop_event=Mock(**{"wait.side_effect": wait}))


def docx(project, *names):
    """The separate Word files `trazo build --submission` makes for
    `project` (every active one, or `names`), without its other stages."""
    from trazo import build_graph
    builder = build_graph.Builder(project, submission=True)
    if not names and project.config["kind"] == "article":
        builder.remove_inactive_submission_files()
    for name in names or project.submission_documents:
        builder.pandoc_docx(name)
