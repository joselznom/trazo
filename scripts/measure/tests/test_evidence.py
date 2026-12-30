"""Evidence must distinguish crash boundaries and must not hide changed Word content."""

import contextlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import faults  # noqa: E402
import run  # noqa: E402
from analyze_profiles import summarize  # noqa: E402
from common import MCP, REPO, hardware, metadata, request  # noqa: E402
from equivalence import normalized  # noqa: E402
from fault_io import Injector  # noqa: E402
from faults import USER_FILES, clone, files, housekeeping, launch, violations  # noqa: E402
from fixture import create  # noqa: E402
from idle import cpu_seconds  # noqa: E402


class CrashBoundaryTests(unittest.TestCase):
    def test_kill_cannot_cross_the_selected_atomic_publication_boundary(self) -> None:
        with tempfile.TemporaryDirectory(prefix="trazo-measure-test-") as directory:
            root = Path(directory)
            seed = root / "seed"
            create(seed, False)
            reference = root / "reference"
            clone(seed, reference)
            result = launch(reference, "source", root / "reference.json")
            self.assertEqual(result["result"]["status"], 200)
            file = "manuscript/main/10-introduction.md"
            old, new = (seed / file).read_bytes(), (reference / file).read_bytes()
            self.assertNotEqual(old, new)
            sites = [json.loads(line) for line in (root / "reference.sites.jsonl").read_text().splitlines()]
            for stage in ("before_replace", "write", "after_replace"):
                with self.subTest(stage=stage):
                    site = next(s["site"] for s in sites if s["site"].startswith(stage + " | ") and (
                        s["path"] == file or stage == "write" and s["path"].startswith(file + ".")))
                    paper = root / stage
                    clone(seed, paper)
                    killed = launch(paper, "source", root / f"{stage}.json", "kill", site)
                    self.assertEqual(killed["returncode"], -signal.SIGKILL)
                    self.assertTrue(killed["injection_hit"])
                    self.assertEqual((paper / file).read_bytes(), new if stage == "after_replace" else old)

    def test_a_preview_that_cannot_be_built_is_not_a_successful_run(self) -> None:
        with tempfile.TemporaryDirectory(prefix="trazo-measure-test-") as directory:
            paper = Path(directory, "paper")
            create(paper, False)
            self.assertEqual(launch(paper, "preview", Path(directory, "good.json"))["result"].get("status"), 0)
            with (paper / USER_FILES["source"]).open("a", encoding="utf-8") as handle:
                handle.write("\n\n{{v:does_not_exist}}\n")
            self.assertEqual(launch(paper, "preview", Path(directory, "broken.json"))["result"].get("status"), 1)


class FaultTargetTests(unittest.TestCase):
    def test_only_a_file_of_the_paper_is_a_target(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder), open("page.md", "wb") as page:
            root = Path.cwd()
            injector = Injector(root, root / "journal", "none", "")
            self.assertEqual(injector.path(page.fileno()), root / "page.md")
            ends = os.pipe()
            self.addCleanup(lambda: [os.close(end) for end in ends])
            self.assertIsNone(injector.path(ends[1]))


class AcceptedExceptionTests(unittest.TestCase):
    def test_a_warned_success_needs_the_new_text_published_and_the_old_text_in_history(self) -> None:
        warned = {"status": 200, "body": {"warning": "could not set the replaced version aside"}}
        cases = (("accepted", "source", warned, b"new", "old", True),
                 ("no warning", "source", {"status": 200, "body": {}}, b"new", "old", False),
                 ("old text not in history", "source", warned, b"new", "other", False),
                 ("new text not published", "source", warned, b"old", "old", False),
                 ("a table save", "table", warned, b"new", "old", True),
                 ("another operation", "build", warned, b"new", "old", False))
        for case, operation, response, on_disk, recorded, accepted in cases:
            with self.subTest(case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                file = USER_FILES.get(operation, USER_FILES["source"])
                (root / file).parent.mkdir(parents=True)
                (root / file).write_bytes(on_disk)
                (root / ".trazo/review").mkdir(parents=True)
                # Source history keeps "before_text"; table and diagram history keep "before".
                entry = {"before_text" if operation == "source" else "before": recorded}
                (root / f".trazo/review/{operation}_history.json").write_text(json.dumps([entry]))
                found = housekeeping(root, operation, response, {file: b"old"}, {file: b"new"})
                self.assertEqual(bool(found), accepted, found)


class FaultReportTests(unittest.TestCase):
    def campaign(self, after_fault: dict | None, *options: str, operation: str = "source") -> int:
        """Exit code of faults.py for a paper whose `operation` reaches one site and answers `after_fault` there."""
        def launched(root: Path, operation: str, output: Path, fault: str = "none", site: str = "") -> dict:
            output.with_suffix(".sites.jsonl").write_text(json.dumps({"site": "open | a.py:1:save", "path": "a.md"}) + "\n")
            return {"returncode": 0, "supervisor_timeout": False, "injection_hit": fault != "none",
                    "result": {"status": 200, "alive": True} if fault == "none" else after_fault}

        with tempfile.TemporaryDirectory() as directory:
            seed = Path(directory, "seed")
            seed.mkdir()
            argv = ["faults.py", str(seed), str(Path(directory, "out")), "--operation", operation, "--fault", "full", *options]
            with (mock.patch.object(faults, "launch", launched), mock.patch.object(sys, "argv", argv),
                  contextlib.redirect_stdout(io.StringIO())):
                return faults.main()

    def test_a_server_that_stops_answering_after_the_fault_is_a_failure(self) -> None:
        self.assertEqual(self.campaign({"status": 500, "alive": True}), 0)
        self.assertEqual(self.campaign({"status": 500, "alive": False}), 1)

    def test_an_operation_that_ends_without_a_result_is_a_failure(self) -> None:
        self.assertEqual(self.campaign({"status": 500, "alive": True}, operation="preview"), 0)
        self.assertEqual(self.campaign(None, operation="preview"), 1)

    def test_a_damaged_file_in_the_build_folder_is_a_violation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".trazo/build").mkdir(parents=True)
            labels = root / ".trazo/build/labels.json"
            labels.write_text('{"fig:one": 1}')
            before = files(root)
            labels.write_text('{"fig:one"')
            self.assertEqual(violations(root, "build", before, before), ["invalid published JSON: .trazo/build/labels.json"])

    def test_a_site_that_no_longer_exists_is_an_error(self) -> None:
        with self.assertRaisesRegex(SystemExit, "No case ran"):
            self.campaign({"status": 500, "alive": True}, "--site", "open | a.py:2:save")


class ProfileSummaryTests(unittest.TestCase):
    def test_each_cold_sample_reads_its_own_profile_and_warm_samples_share_one(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            samples = [{"operation": "build", "mode": mode, "index": index, "seconds": 1,
                        "start_perf_counter": start, "end_perf_counter": start + 1}
                       for mode, index, start in (("cold", 0, 0), ("cold", 1, 10), ("warm", 0, 20), ("warm", 1, 30))]
            (folder / "results.json").write_text(json.dumps({"samples": samples}))
            for session, starts in (("cold-0", [0]), ("cold-1", [10]), ("warm-0", [20, 30])):
                (folder / f"profiles/build-{session}").mkdir(parents=True)
                (folder / f"profiles/build-{session}/1.json").write_text(json.dumps({
                    "start_perf_counter": 0, "functions": [],
                    "events": [{"start": start, "seconds": .5, "category": session, "label": ""} for start in starts]}))
            self.assertEqual([row["overlapping_span_seconds"] for row in summarize(folder)],
                             [{"cold-0": .5}, {"cold-1": .5}, {"warm-0": .5}, {"warm-0": .5}])

    def test_a_profiled_preview_records_its_programs_and_every_scan_of_the_watch_loop(self) -> None:
        with tempfile.TemporaryDirectory(prefix="trazo-measure-test-") as directory:
            paper, profile = Path(directory, "paper"), Path(directory, "profile")
            create(paper, False)
            client = MCP(paper, profile)
            try:
                client.start()
                settled, deadline = time.time() + 2, time.monotonic() + 60
                while request(client.port, "/__status")[1].get("synced", 0) < settled:
                    self.assertLess(time.monotonic(), deadline, "the watch loop did not run")
                    time.sleep(.1)
            finally:
                client.close()
            processes = [json.loads(path.read_text(encoding="utf-8")) for path in profile.glob("*.json")]
            events = [event for process in processes for event in process["events"]]
            self.assertTrue([e for e in events if e["category"] == "subprocess" and "pandoc" in e["label"]])
            scans = sum(row["calls"] for process in processes for row in process["functions"]
                        if (Path(row["file"]).name, row["function"]) == ("preview_watch.py", "snapshot"))
            self.assertEqual(len([e for e in events if e["category"] == "watcher_scan"]), scans)


class BenchmarkTests(unittest.TestCase):
    def test_a_cold_run_starts_without_the_build_folder(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "benchmark-fixture.json").write_text("{}", encoding="utf-8")
            (root / ".trazo/build").mkdir(parents=True)
            run.cold_outputs(root)
            self.assertFalse((root / ".trazo/build").exists())

    def test_the_console_summary_is_of_the_group_that_just_ended(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "benchmark-fixture.json").write_text("{}", encoding="utf-8")
            session = mock.Mock(browser=None)
            session.run.return_value = {"seconds": 1}
            argv = ["run.py", directory, str(Path(directory, "out")), "--smoke", "--samples", "1",
                    "--operation", "mcp_check", "--operation", "table_open"]
            console = io.StringIO()
            with (mock.patch.object(run, "Session", return_value=session), mock.patch.object(run, "metadata", dict),
                  mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(console)):
                run.main()
            rows = [json.loads(line) for line in console.getvalue().splitlines() if line.startswith("{")]
            self.assertEqual([(row["operation"], row["mode"]) for row in rows],
                             [("mcp_check", "cold"), ("mcp_check", "warm"), ("table_open", "cold"), ("table_open", "warm")])

    def test_server_cpu_time_has_a_resolution_finer_than_a_second(self) -> None:
        before = cpu_seconds(os.getpid())
        until = time.process_time() + .3
        while time.process_time() < until:
            pass
        self.assertAlmostEqual(cpu_seconds(os.getpid()) - before, .3, delta=.1)


class MetadataTests(unittest.TestCase):
    def test_the_commit_is_the_measured_checkout_s_whatever_the_current_folder(self) -> None:
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=15, check=True).stdout.strip()
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            self.assertEqual(metadata()["commit"], head)

    def test_the_memory_is_recorded_so_compare_can_refuse_another_computer(self) -> None:
        self.assertGreater(int(metadata()["memory_bytes"]), 0)

    def test_the_memory_stays_the_same_when_a_reboot_reserves_a_few_pages_more(self) -> None:
        boots = [{"SC_PAGE_SIZE": 4096, "SC_PHYS_PAGES": pages} for pages in (2004440, 2004431)]
        recorded = []
        for boot in boots:
            with mock.patch("os.sysconf", boot.__getitem__):
                recorded.append(hardware()["memory_bytes"])
        self.assertEqual(recorded[0], recorded[1])


class NormalizationTests(unittest.TestCase):
    def test_only_container_metadata_and_core_build_times_may_vary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name, year, text in (("before", 2025, "Original text"), ("repeat", 2026, "Original text"),
                                     ("changed", 2026, "Lost or changed text")):
                with zipfile.ZipFile(folder / f"{name}.docx", "w") as archive:
                    core = ('<properties xmlns:dcterms="http://purl.org/dc/terms/">'
                            f'<dcterms:created>{year}</dcterms:created><dcterms:modified>{year}</dcterms:modified>'
                            '</properties>')
                    archive.writestr(zipfile.ZipInfo("docProps/core.xml", (year, 1, 1, 0, 0, 0)), core)
                    archive.writestr("word/document.xml", f"<document>{text}</document>")
            self.assertEqual(normalized(folder / "before.docx"), normalized(folder / "repeat.docx"))
            self.assertNotEqual(normalized(folder / "before.docx"), normalized(folder / "changed.docx"))


if __name__ == "__main__":
    unittest.main()
