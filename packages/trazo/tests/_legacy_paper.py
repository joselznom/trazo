"""A paper as trazo 0.1 left it, before its files moved into .trazo/."""

import hashlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _support  # noqa: F401

from trazo import manifest, new, variants
from trazo.project import Project

LEGACY_PATHS = {
    ".trazo/trazo": "scripts/trazo",
    ".trazo/trazo.cmd": "scripts/trazo.cmd",
    ".trazo/style/tokens.json": "figures/style/tokens.json",
    ".trazo/templates/reference_universal.docx": "templates/reference_universal.docx",
    "analysis/build_values.py": "scripts/build_values.py",
    "data/raw/example.csv": "data/example.csv",
    "manuscript/main/00-abstract.md": "manuscript/main/00_abstract.md",
    "manuscript/main/10-introduction.md": "manuscript/main/01_introduction.md",
    "figures/output/plots/.gitkeep": "figures/output/png/.gitkeep",
    "notes/reviews/.gitkeep": "notes/reviewer_responses/.gitkeep",
}
LEGACY_FOLDERS = {".trazo/fonts/": "figures/fonts/", "figures/output/diagrams/": "figures/external/"}
NEW_ONLY = ("data/raw/.gitkeep", "data/processed/.gitkeep", "figures/images/.gitkeep", "templates/.gitkeep")
LEGACY_ONLY = ("inputs/.gitkeep", "figures/output/pdf/.gitkeep")
LEGACY_PROJECT_OWNED = (
    "manuscript/", "data/", "notes/", "inputs/", "bibliography/references.bib",
    "figures/scripts/", "figures/diagrams/", "figures/external/",
    "tables/scripts/generate_tables.py", "tables/specs/", "scripts/build_values.py",
)


def legacy_path(path: str) -> str:
    for new_folder, old_folder in LEGACY_FOLDERS.items():
        if path.startswith(new_folder):
            return old_folder + path.removeprefix(new_folder)
    return LEGACY_PATHS.get(path, path)


def legacy_store(folder: Path) -> variants.Store:
    current = variants.Store()
    shutil.copytree(current.root, folder)
    index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    index["template"] = "v0.1.0"
    empty = hashlib.sha256(b"").hexdigest()
    (folder / "blobs" / empty).write_bytes(b"")
    for variant in index["variants"].values():
        files = {legacy_path(path): digest for path, digest in variant["files"].items() if path not in NEW_ONLY}
        files.update(dict.fromkeys(LEGACY_ONLY, empty))
        variant["files"] = files
        variant["executable"] = [legacy_path(path) for path in variant["executable"]]
    (folder / "index.json").write_text(json.dumps(index), encoding="utf-8")
    return variants.Store(folder)


class LegacyPaperTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paper = Path(tmp.name) / "paper"
        with patch.object(manifest, "PROJECT_OWNED", LEGACY_PROJECT_OWNED):
            new.create(self.paper, kind="article", example=True, title="Paper",
                       store=legacy_store(Path(tmp.name) / "store"))
        self.write(".build/steps.json", "{}")
        self.write("notes/review/comments.json", "[]")
        self.write("agent-workflows/skills/own/SKILL.md", '---\nname: own\ndescription: "Own."\n---\nOwn.\n')
        self.write("scripts/build_values.py", self.read("scripts/build_values.py") + "# ours\n")
        self.write("figures/fonts/Ours.ttf", "font")

    def write(self, path: str, text: str) -> None:
        (self.paper / path).parent.mkdir(parents=True, exist_ok=True)
        (self.paper / path).write_text(text, encoding="utf-8")

    def read(self, path: str) -> str:
        return (self.paper / path).read_text(encoding="utf-8")

    def paths(self) -> dict:
        with patch.dict(os.environ, {"TRAZO_ROOT": ""}):
            return Project.load(self.paper).config["paths"]
