"""Finding a rendered paragraph in its Markdown file, as a click on it does (POST /__locate)."""

import unittest

import _support

from trazo import preview

CHAPTER = "manuscript/main/02_locate.md"
INCLUDED = "manuscript/main/_locate_part.txt"


class LocateTests(unittest.TestCase):
    def setUp(self):
        for name in (CHAPTER, INCLUDED):
            self.addCleanup((_support.ROOT / name).unlink, missing_ok=True)
        (_support.ROOT / INCLUDED).write_text("Patients waited nine weeks.\n", encoding="utf-8")

    def locate(self, text, source):
        (_support.ROOT / CHAPTER).write_text(source, encoding="utf-8", newline="")
        return preview.post_route("/__locate", lambda: {"file": CHAPTER, "text": text})()

    def test_an_include_whose_path_is_not_written_yet_is_skipped(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=newline):
                found = self.locate("Señales claras.", "!include \n\nSeñales claras.".replace("\n", newline))
                self.assertEqual((found["start_line"], found["score"]), (3, 1.0))

    def test_an_example_in_a_code_block_is_not_the_source(self):
        text = "Patients waited nine weeks."
        for example in (f"````md\n```\n{text}\n```\n````\n", f"```\n!include {INCLUDED}\n```\n"):
            with self.subTest(example=example):
                found = self.locate(text, f"{example}\nIn all, patients waited nine weeks.\n")
                self.assertEqual((found["start_line"], "include" in found), (example.count("\n") + 2, False))
        self.assertEqual(self.locate(text, f"Other.\n\n!include {INCLUDED}\n")["include"], INCLUDED)


if __name__ == "__main__":
    unittest.main()
