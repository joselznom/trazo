"""Word files out of date as `trazo build --submission` decides (the
submission check's "Files to upload")."""

import os
import shutil
import unittest

import _support
from _submission_project import COUNTS, SubmissionProject

from trazo import submission_check


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class WordFilesFreshness(SubmissionProject, unittest.TestCase):
    def files(self):
        return self.groups(submission_check.report(lambda: dict(COUNTS)))["files"]

    def test_configuration_and_metadata_changes_stale_every_word_file(self):
        project = self.bind(self.project({"submission": {"title_page": "separate", "declarations": "separate"}}))
        settings = self.write("trazo.toml", '[submission]\ntitle_page = "separate"\n')
        for path in (self.root / "manuscript").rglob("*.md"):
            path.write_text(path.read_text().replace("{{v:n}}", "42"))
        _support.docx(project, *project.documents)
        self.assertTrue(all(item["status"] == "ok" for item in self.files()))
        for path in (settings, project.path("metadata")):
            with self.subTest(path=path.name):
                # Saved again unchanged: `build --submission` has nothing to do, so neither has the check.
                newest = max(project.document_docx(name).stat().st_mtime_ns for name in project.documents)
                os.utime(path, ns=(newest + 1_000_000_000, newest + 1_000_000_000))
                self.assertTrue(all(item["status"] == "ok" for item in self.files()), self.files())
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                items = self.files()
                self.assertTrue(all(item["status"] == "warn" for item in items), items)
                self.assertTrue(all(item["detail"].startswith("Changed since the last build") for item in items),
                                items)
                path.write_bytes(original)

    def test_an_image_changed_after_a_command_built_the_word_file(self):
        self.write("manuscript/supplementary/S1.md", "# Supplementary\n\n![A panel](<figures/my fig.png>)\n")
        image = self.write("figures/my fig.png", "image")
        output = self.write("output/supplementary.docx", "word")
        self.bind(self.project({"documents": {
            "manuscript": {"path": "manuscript/main"},
            "supplementary": {"path": "manuscript/supplementary", "title": "Supplementary",
                              "docx": "output/supplementary.docx", "build": ["make-word"]}}}))
        built = output.stat().st_mtime_ns
        for age, expected in ((0, "Up to date"), (1, "Older than figures/my fig.png")):
            os.utime(image, ns=(built + age * 1_000_000_000,) * 2)
            detail = next(item["detail"] for item in self.files() if item["label"] == "Supplementary")
            with self.subTest(age=age):
                self.assertEqual(detail.partition(":")[0], expected)


if __name__ == "__main__":
    unittest.main()
