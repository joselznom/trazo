"""Includes and {{v:key}} values."""

import hashlib
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)

from trazo import build_inputs, dependencies, expand, markdown_code


def write_values(path, values):
    payload = {"schema_version": 1, "inputs": {},
               "values": {k: {"value": t, "text": t, "source": "test"} for k, t in values.items()}}
    path.write_text(json.dumps(payload), encoding="utf-8")


class SubstitutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.values_path = self.tmp / "values.json"
        write_values(self.values_path, {"a.n": "1,000", "b.rate": "0.77%"})
        self.values = expand.load_values(self.values_path, check_inputs=False)

    def test_known_key_is_replaced_by_its_text(self):
        self.assertEqual(expand.substitute("n = {{v:a.n}}.", self.values), "n = 1,000.")

    def test_multiple_placeholders_per_line(self):
        self.assertEqual(expand.substitute("{{v:a.n}} and {{v:b.rate}}", self.values),
                         "1,000 and 0.77%")

    def test_unknown_key_fails_with_the_key_name(self):
        with self.assertRaisesRegex(expand.ValuesError, "missing.key"):
            expand.substitute("x {{v:missing.key}}", self.values)

    def test_inline_code_and_fenced_blocks_are_left_alone(self):
        text = "`{{v:a.n}}` {{v:a.n}}\n```\n{{v:nope}}\n```\n{{v:b.rate}}"
        self.assertEqual(expand.substitute(text, self.values),
                         "`{{v:a.n}}` 1,000\n```\n{{v:nope}}\n```\n0.77%")
        self.assertEqual(expand.substitute("```x``` is {{v:a.n}}.\n\n{{v:b.rate}}", self.values),
                         "```x``` is 1,000.\n\n0.77%")

    def test_code_blocks_are_the_ones_pandoc_reads(self):
        for code in ('```{.python foo="a`b"}\n{{v:nope}}\n```', '```{.python foo="a\\"`b"}\n{{v:nope}}\n```',
                     '~~~{#lst:a .python\n  foo="1"}\n{{v:nope}}\n~~~', '```python {.a\nb="}\n"}\n{{v:nope}}\n```',
                     "[^1]:\n\n    ```\n    {{v:nope}}\n    ```", "Text\n```open\n# {{v:nope}}\nclose```",
                     "Text ` a\n```\n{{v:nope}} ` b", "<!--\n```\n{{v:nope}}\n```\n-->", "- item\n\n    ```\n{{v:nope}}\n    ```",
                     "- item\n\n    ```\n    {{v:nope}}\n```", "```\n{{v:nope}}\n    ```"):
            with self.subTest(code=code):
                self.assertEqual(expand.substitute(code + "\n\n{{v:a.n}}", self.values), code + "\n\n1,000")
        for text in ("```open\nclose``` and after.", "```python\nnever closed", "~~~", "    ```\n\n```\ncode\n```",
                     "```open span\n\nclose``` and after.", "- a ` b\n- c ` d", "| ` |\n|---|\n| ` |"):
            with self.subTest(text=text):
                self.assertEqual(expand.substitute(text + "\n\n{{v:a.n}}", self.values), text + "\n\n1,000")

    def test_a_link_definition_takes_no_marks_and_a_line_that_opens_with_a_citation_does(self):
        for line, marked in (("[link @ work]: https://e.com/{{v:a.n}}", False), ("[a@b.c]: {{v:a.n}}", False),
                             ("[**@user**]: https://e.com/{{v:a.n}}", False), ("[@a; @b]: {{v:a.n}}", True),
                             ('["@user"]: https://e.com/{{v:a.n}}', False), ("[see Smith, @a]: {{v:a.n}}", True),
                             ("[@smith2020]: {{v:a.n}}", True), ("[see @smith2020]: {{v:a.n}}", True)):
            with self.subTest(line=line):
                self.assertEqual("pv-val" in expand.substitute("\n" + line, self.values, mark=True), marked)

    def test_marked_values_get_spans_outside_tables(self):
        text = "n = {{v:a.n}}\n\n| x |\n|---|\n| {{v:a.n}} |"
        out = expand.substitute(text, self.values, mark=True)
        self.assertIn('n = [1,000]{.pv-val data-key="a.n"}', out)
        self.assertIn("| 1,000 |", out)

    def test_missing_values_file_fails_with_the_values_command(self):
        with self.assertRaisesRegex(expand.ValuesError, ".trazo/trazo build"):
            expand.load_values(self.tmp / "absent.json")

    def test_damaged_values_file_fails_with_its_name(self):
        self.values_path.write_text("<<<<<<< HEAD\n{}\n", encoding="utf-8")
        with self.assertRaisesRegex(expand.ValuesError, "values.json is not valid JSON"):
            expand.load_values(self.values_path)

    def recorded_input(self):
        """An input whose digest the values file records."""
        source = self.tmp / "input.csv"
        source.write_text("x\n1\n", encoding="utf-8")
        payload = json.loads(self.values_path.read_text())
        payload["inputs"] = {str(source): hashlib.sha256(source.read_bytes()).hexdigest()}
        self.values_path.write_text(json.dumps(payload))
        return source

    def test_stale_values_file_fails_clearly(self):
        source = self.recorded_input()
        expand.load_values(self.values_path)
        source.write_text("x\n2\n", encoding="utf-8")
        with self.assertRaisesRegex(expand.ValuesError, "stale"):
            expand.load_values(self.values_path)

    @unittest.skipIf(os.name == "nt", "Windows has no change time: st_ctime is the creation time")
    def test_input_edited_keeping_size_and_mtime_is_still_stale(self):
        source = self.recorded_input()
        # Cache digests at once, as for an input untouched for a while.
        with patch.object(dependencies, "SETTLE_NS", 0):
            expand.load_values(self.values_path)
            before = source.stat()
            for _ in range(500):  # until the edit lands in a later ctime tick
                source.write_text("x\n2\n", encoding="utf-8")
                os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
                if source.stat().st_ctime_ns != before.st_ctime_ns:
                    break
                time.sleep(0.01)
            after = source.stat()
            self.assertEqual((after.st_size, after.st_mtime_ns), (before.st_size, before.st_mtime_ns))
            self.assertNotEqual(after.st_ctime_ns, before.st_ctime_ns)
            with self.assertRaisesRegex(expand.ValuesError, "stale"):
                expand.load_values(self.values_path)

    def test_input_edited_within_one_timestamp_tick_is_still_stale(self):
        source = self.recorded_input()
        # A file system with coarse timestamps: both versions share one stat.
        frozen = source.stat()

        def coarse(real):
            def stat(target, *args, **kwargs):
                st = real(target, *args, **kwargs)
                return frozen if (st.st_dev, st.st_ino) == (frozen.st_dev, frozen.st_ino) else st
            return stat

        with patch.object(os, "stat", coarse(os.stat)), patch.object(os, "fstat", coarse(os.fstat)):
            expand.load_values(self.values_path)
            source.write_text("x\n2\n", encoding="utf-8")
            with self.assertRaisesRegex(expand.ValuesError, "stale"):
                expand.load_values(self.values_path)

    def test_files_without_placeholders_need_no_values_file(self):
        doc = self.tmp / "doc.md"
        doc.write_text("plain\n", encoding="utf-8")
        self.assertEqual(expand.expand_files([doc], values_path=self.tmp / "absent.json"),
                         "plain\n")

    def test_code_literals_need_no_values_file(self):
        doc = self.tmp / "doc.md"
        text = ("`{{v:literal}}`\n\n````md\n```\n{{v:literal}}\n"
                "```\n````\n\n~~~\n{{v:literal}}\n~~~\n")
        doc.write_text(text, encoding="utf-8")
        self.assertEqual(expand.expand_files([doc], values_path=self.tmp / "absent.json"),
                         text)

    def test_project_relative_includes_work_from_a_subfolder(self):
        included = self.tmp / "tables" / "result.md"
        included.parent.mkdir()
        included.write_text("Included result.\n", encoding="utf-8")
        source = self.tmp / "sections" / "doc.md"
        source.parent.mkdir()
        source.write_text("!include tables/result.md\n", encoding="utf-8")
        with patch.object(expand, "ROOT", self.tmp):
            self.assertIn("Included result.", expand.expand_files([source]))

    def test_expand_files_substitutes_included_content(self):
        part = self.tmp / "part.md"
        part.write_text("N = {{v:a.n}}\n", encoding="utf-8")
        doc = self.tmp / "doc.md"
        doc.write_text(f"!include {part}\n", encoding="utf-8")
        out = expand.expand_files([doc], values_path=self.values_path)
        self.assertIn("N = 1,000", out)

    def test_includes_in_fenced_code_blocks_are_text(self):
        part, shown = self.tmp / "part.md", self.tmp / "shown.md"
        part.write_text("Included part.\n", encoding="utf-8")
        shown.write_text("Never included.\n", encoding="utf-8")
        fenced = (f"```md\n!include {shown}\n!include does/not/exist.md\n```\n\n"
                  f"~~~~\n!include {shown}\n~~~~\n")
        doc = self.tmp / "doc.md"
        doc.write_text(f"!include {part}\n\n{fenced}", encoding="utf-8")
        out = expand.expand_files([doc])
        self.assertTrue(out.startswith("Included part.\n") and out.endswith(fenced), out)
        self.assertEqual(build_inputs.expand_includes([doc]), [doc, part])
        self.assertEqual(list(expand.includes(doc)), [part])

    def test_code_over_several_lines_keeps_its_includes_and_form_only_headings(self):
        text = "```open\n!include does/not/exist.md\n# Example {.form-only}\nclose``` and {{v:a.n}}.\n\nNext paragraph.\n"
        doc = self.tmp / "doc.md"
        doc.write_text(text, encoding="utf-8")
        self.assertEqual(expand.expand_files([doc], values_path=self.values_path).strip(),
                         text.replace("{{v:a.n}}", "1,000").strip())

    def test_many_examples_are_read_in_linear_time(self):
        def seconds(example, count):
            lines = (example * count).split("\n")
            started = time.perf_counter()
            markdown_code.code_by_line(lines)
            return time.perf_counter() - started
        for example in ("- item\n\n    ```\n    x\n    ```\n\ntext\n\n    ```\n\n", "~~~\n<!--\n~~~\n\n"):
            with self.subTest(example=example):
                self.assertLess(min(seconds(example, 4000) for _ in range(3)),
                                40 * min(seconds(example, 400) for _ in range(3)))

    def test_circular_include_fails(self):
        doc = self.tmp / "doc.md"
        doc.write_text(f"!include {doc}\n", encoding="utf-8")
        with self.assertRaises(RecursionError):
            expand.expand_files([doc])


if __name__ == "__main__":
    unittest.main()
