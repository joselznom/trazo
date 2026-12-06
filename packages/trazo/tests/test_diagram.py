"""Diagram checks and exports."""

import contextlib
import io
import unittest
from pathlib import Path

import _support

from trazo import diagram


class ValidationTests(unittest.TestCase):
    def test_new_rejects_invalid_heights_without_creating_a_file(self):
        for index, height in enumerate(("0", "-1", "nan", "inf")):
            name = f"invalid-height-{index}"
            path = diagram.diagram_path(name)
            with self.subTest(height=height), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(diagram.main(["new", name, "--height", height]), 1)
                self.assertFalse(path.exists())

    def test_fixture_diagram_is_valid(self):
        data, _ = diagram.read_diagram(diagram.diagram_path("example"))
        self.assertEqual(diagram.validate(data, diagram.load_tokens()), [])

    def test_unknown_colour_is_an_error(self):
        data, _ = diagram.read_diagram(diagram.diagram_path("example"))
        data["nodes"][0]["fill"] = "no-such-colour"
        codes = [i["code"] for i in diagram.validate(data, diagram.load_tokens())]
        self.assertTrue(codes)


@unittest.skipUnless(diagram.CHROME and Path(diagram.CHROME).exists(), "needs Chrome")
class ChromeTests(unittest.TestCase):
    def test_check_and_export(self):
        self.assertEqual(diagram.main(["check", "example"]), 0)
        self.assertEqual(diagram.main(["export", "example"]), 0)
        for suffix in ("svg", "pdf", "png"):
            self.assertTrue((_support.ROOT / f"figures/output/diagrams/example.{suffix}").is_file())
        self.assertEqual(diagram.main(["check", "--all", "--exports"]), 0)
        # Font bytes belong to the render revision even when JSON/tokens stay identical.
        font = _support.ROOT / ".trazo/fonts/BarlowSemiCondensed-Regular.ttf"
        original = font.read_bytes()
        try:
            font.write_bytes(original + b"\0")
            self.assertEqual(diagram.export_state(diagram.diagram_path("example")), "stale")
        finally:
            font.write_bytes(original)
        self.assertEqual(diagram.export_state(diagram.diagram_path("example")), "current")


if __name__ == "__main__":
    unittest.main()
