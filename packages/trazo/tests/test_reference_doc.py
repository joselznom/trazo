import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import _support
from _submission_project import COUNTS, SubmissionProject

from trazo import preview_export, submission_check
from trazo.project import CONFIG_NAME, DEFAULTS, PACKAGE_DIR

MISSING = "paths.reference_doc: templates/journal.docx does not exist"
NEEDS_CHROME = "figures/diagrams"


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class Build(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        shutil.copytree(_support.FIXTURE, self.root, dirs_exist_ok=True)
        shutil.rmtree(self.root / NEEDS_CHROME)
        self.word = self.root / "output/manuscript.docx"

    def build(self, config=""):
        (self.root / "trazo.toml").write_text(f'version = "v0.0.0"\n{config}')
        env = {**os.environ, "TRAZO_ROOT": str(self.root), "PYTHONPATH": str(PACKAGE_DIR.parent)}
        return subprocess.run([sys.executable, "-m", "trazo", "build", "--doc", "manuscript"], cwd=self.root,
                              env=env, capture_output=True, text=True, timeout=120)

    def test_a_missing_file_fails_the_build_until_it_is_there(self):
        config = '[paths]\nreference_doc = "templates/journal.docx"\n'
        self.assertFalse((self.root / DEFAULTS["paths"]["reference_doc"]).exists())
        plain = self.build()
        self.assertEqual(plain.returncode, 0, plain.stderr)
        before = self.word.read_bytes()

        failed = self.build(config)
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertIn(MISSING, failed.stderr)
        self.assertEqual(self.word.read_bytes(), before)

        journal = self.root / "templates/journal.docx"
        journal.parent.mkdir()
        with zipfile.ZipFile(self.word) as source, zipfile.ZipFile(journal, "w") as target:
            for name in source.namelist():
                data = source.read(name)
                if name == "word/styles.xml":
                    data = data.replace(b"</w:styles>", b'<w:style w:type="paragraph" w:customStyle="1" '
                                        b'w:styleId="JournalOnly"><w:name w:val="Journal Only"/></w:style></w:styles>')
                target.writestr(name, data)
        fixed = self.build(config)
        self.assertEqual(fixed.returncode, 0, fixed.stderr)
        with zipfile.ZipFile(self.word) as archive:
            self.assertIn(b"JournalOnly", archive.read("word/styles.xml"))


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class PreviewExport(unittest.TestCase):
    def test_a_missing_file_refuses_word_downloads_only(self):
        path = _support.ROOT / "manuscript/main/99_reference_doc.md"
        self.addCleanup(path.unlink, missing_ok=True)
        path.write_text("# Styled\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nTable: **Title**. Legend. {#tbl:styled}\n")
        preview_export.export("manuscript", "table", "tbl:styled", "docx")
        settings = _support.ROOT / CONFIG_NAME
        self.addCleanup(settings.write_bytes, settings.read_bytes())
        settings.write_text('[paths]\nreference_doc = "templates/journal.docx"\n')
        with self.assertRaisesRegex(ValueError, MISSING):
            preview_export.export("manuscript", "table", "tbl:styled", "docx")
        data, _, _ = preview_export.export("manuscript", "table", "tbl:styled", "md")
        self.assertIn(b"Legend", data)
        settings.write_text("[paths\n")
        with self.assertRaisesRegex(preview_export.RequestError, "cannot read"):
            preview_export.export("manuscript", "table", "tbl:styled", "docx")


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class SubmissionReport(SubmissionProject, unittest.TestCase):
    def test_a_missing_file_marks_the_word_file_out_of_date(self):
        project = self.bind(self.project())
        for path in (self.root / "manuscript").rglob("*.md"):
            path.write_text(path.read_text().replace("{{v:n}}", "42"))
        _support.docx(project, *project.documents)
        with patch.dict(project.config["paths"], {"reference_doc": "templates/journal.docx"}):
            files = self.groups(submission_check.report(lambda: dict(COUNTS)))["files"]
        self.assertTrue(files)
        self.assertEqual({item["status"] for item in files}, {"warn"}, files)


if __name__ == "__main__":
    unittest.main()
