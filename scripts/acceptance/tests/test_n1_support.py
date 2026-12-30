"""The n1 helpers that carry a verdict: the folder fingerprint and the install's version."""

import os
import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401
from acceptance.evidence import Evidence
from acceptance.n1 import support
from acceptance.sandbox import Sandbox


class FingerprintTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.root, True))
        (self.root / "a").mkdir()
        (self.root / "a" / "file").write_text("one")
        (self.root / "link").symlink_to("a/file")

    def test_rewriting_the_same_bytes_is_no_change(self):
        before = support.fingerprint(self.root)
        (self.root / "a" / "file").write_text("one")
        os.utime(self.root / "a" / "file", (1, 1))
        self.assertEqual(support.fingerprint(self.root), before)

    def test_content_additions_removals_and_a_new_link_target_are_changes(self):
        before = support.fingerprint(self.root)
        (self.root / "a" / "file").write_text("two")
        self.assertNotEqual(support.fingerprint(self.root), before)
        (self.root / "a" / "file").write_text("one")
        (self.root / "extra").write_text("")
        self.assertNotEqual(support.fingerprint(self.root), before)
        (self.root / "extra").unlink()
        (self.root / "link").unlink()
        (self.root / "link").symlink_to("elsewhere")
        self.assertNotEqual(support.fingerprint(self.root), before)


class InstalledVersionTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = Sandbox("unit-n1-machine", Evidence())
        self.addCleanup(self.sandbox.cleanup)

    def test_installed_version_is_the_one_dist_info_folder(self):
        site = self.sandbox.data / "venv" / "lib" / "python3.12" / "site-packages"
        site.mkdir(parents=True)
        self.assertIsNone(support.installed_version(self.sandbox))
        (site / "trazo-0.8.1.dist-info").mkdir()
        self.assertEqual(support.installed_version(self.sandbox), "0.8.1")
        (site / "trazo-0.8.0.dist-info").mkdir()  # a broken install, which the hook also refuses
        self.assertIsNone(support.installed_version(self.sandbox))


if __name__ == "__main__":
    unittest.main()
