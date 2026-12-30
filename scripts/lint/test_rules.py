"""Each rule reports the mistake it was written for, and nothing in the repaired code."""

import re
import unittest

import rules

SOURCE = f"{rules.SOURCE}x.py"
TESTS = "packages/trazo/tests/test_x.py"
CASES = [
    ("unbounded-wait", SOURCE, "process.wait()", "process.wait(timeout=5)"),
    ("unbounded-wait", SOURCE, "subprocess.run(['pandoc'])", "subprocess.run(['pandoc'], timeout=60)"),
    ("unbounded-wait", SOURCE, "urllib.request.urlopen(url)", "urllib.request.urlopen(url, timeout=5)"),
    ("unbounded-wait", ".agents/x.py", "thread.join()", "', '.join(names)"),
    ("unbounded-wait", SOURCE, "event.wait(None)", "event.wait(5)"),
    ("unbounded-wait", SOURCE, "event.wait(timeout=None)", "event.wait(timeout=limit)"),
    ("unbounded-wait", SOURCE, "subprocess.run(['pandoc'], timeout=None)", "dict(timeout=None)"),
    ("unbounded-wait", SOURCE, "process.communicate(data)", "process.communicate(data, 5)"),
    ("unbounded-wait", SOURCE, "lock.acquire(True)", "lock.acquire(False)"),
    ("unbounded-wait", SOURCE, "lock.acquire(blocking=True)", "lock.acquire(blocking=False)"),
    ("unbounded-poll", SOURCE, "while not ready():\n    time.sleep(1)", "while time.monotonic() < deadline:\n    time.sleep(1)"),
    ("raw-write", SOURCE, "path.write_text(text)", "write_atomic(path, text)"),
    ("raw-write", SOURCE, "open(path, 'w')", "open(path, 'r')"),
    ("raw-write", SOURCE, "def build():\n    path.write_bytes(data)",
     "def build():\n    with TemporaryDirectory() as folder:\n        Path(folder, 'x').write_bytes(data)"),
    ("raw-write", SOURCE, "with TemporaryDirectory() as folder:\n    build(folder)\npath.write_text(text)",
     "with TemporaryDirectory() as folder:\n    Path(folder, 'x').write_text(text)"),
    ("undecodable", SOURCE, "try:\n    path.read_text()\nexcept OSError:\n    pass",
     "try:\n    path.read_text()\nexcept (OSError, ValueError):\n    pass"),
    ("undecodable", SOURCE, "try:\n    data.decode()\nexcept OSError:\n    pass",
     "try:\n    data.decode()\nexcept (OSError, UnicodeError):\n    pass"),
    ("undecodable", SOURCE, "try:\n    json.loads(path.read_bytes())\nexcept json.JSONDecodeError:\n    pass",
     "try:\n    json.loads(text)\nexcept json.JSONDecodeError:\n    pass"),
    ("patched-process", TESTS, "patch('time.sleep')", "patch.object(watcher, 'pause')"),
    ("patched-process", TESTS, "patch.object(preview.os, 'replace')", "patch.object(preview, 'build')"),
    ("git-environment", SOURCE, "subprocess.run(['git', 'init'], timeout=5)", "subprocess.run(['git', 'init'], timeout=5, env=clean)"),
]


def found(text: str, path: str) -> list[str]:
    return [finding.rule for finding in rules.check(text, path)]


class RuleTests(unittest.TestCase):
    def test_a_rule_reports_the_mistake_and_not_its_repair(self) -> None:
        for rule, path, mistake, repair in CASES:
            with self.subTest(rule=rule, mistake=mistake):
                self.assertEqual(found(mistake, path), [rule])
                self.assertEqual(found(repair, path), [])

    def test_every_rule_has_a_case(self) -> None:
        self.assertEqual({case[0] for case in CASES}, set(rules.RULES))

    def test_an_allow_needs_a_reason_and_a_finding(self) -> None:
        self.assertEqual(found("process.wait()  # allow unbounded-wait: the user stops it", SOURCE), [])
        self.assertIn("unbounded-wait", found("process.wait()  # allow unbounded-wait", SOURCE))
        self.assertEqual(found("done()  # allow unbounded-wait: the user stops it", SOURCE), ["allow unbounded-wait"])
        self.assertEqual(found("done()  # allow unbonded-wait: a misspelt rule", SOURCE), ["allow unbonded-wait"])

    def test_a_finding_points_at_its_line_and_says_what_to_do(self) -> None:
        shown = str(rules.check("\nprocess.wait()", SOURCE)[0])
        self.assertTrue(re.match(rf"{SOURCE}:2: unbounded-wait: .*timeout", shown), shown)

    def test_the_files_read_are_the_repository_s(self) -> None:
        paths = rules.tracked()
        self.assertIn("packages/trazo/src/trazo/preview.py", paths)
        self.assertFalse([path for path in paths if path.startswith("template/")])


if __name__ == "__main__":
    unittest.main()
