"""Real command lifecycle: logs, cancellation, timeouts and stale callbacks."""

import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)

from trazo import processes
from trazo.background import CommandJob


class CommandTests(unittest.TestCase):
    def wait_for(self, condition, seconds=5):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(0.01)
        self.fail("background command did not reach the expected state")

    def start(self, job, source, timeout=3):
        self.addCleanup(job.stop, "cancelled")
        self.assertTrue(job.start([sys.executable, "-u", "-c", source], Path.cwd(), timeout))

    def finished(self, job, seconds=5):
        self.wait_for(lambda: job.status()["state"] != "running", seconds)
        return job.status()

    def test_exit_status_and_bounded_log(self):
        job = CommandJob("build", "tail", 3)
        self.start(job, "for n in range(10): print(n)\nraise SystemExit(7)")
        state = self.finished(job)
        self.assertEqual((state["state"], state["exit_code"], state["tail"]),
                         ("error", 7, ["7", "8", "9"]))
        state["tail"].clear()
        self.assertEqual(job.status()["tail"], ["7", "8", "9"])
        self.start(job, "print('ready')")
        self.assertEqual(self.finished(job)["state"], "ok")

    def test_timeout_and_cancel_stop_the_whole_process_group(self):
        for grace, reason in ((0, "timeout"), (0.05, "cancelled")):
            with self.subTest(grace=grace, reason=reason), tempfile.TemporaryDirectory() as folder:
                marker = Path(folder) / "orphan"
                timeout = 1.0 if reason == "timeout" else 3
                delay = timeout + 0.5 if reason == "timeout" else 0.5
                child = ("import signal,time; from pathlib import Path; "
                         "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                         f"print('child ready', flush=True); time.sleep({delay}); Path({str(marker)!r}).touch()")
                source = (f"import subprocess,sys,time; subprocess.Popen([sys.executable, '-c', {child!r}]); "
                          "time.sleep(10)")
                job = CommandJob("export", "messages", 3, grace=grace)
                self.start(job, source, timeout=timeout)
                self.assertFalse(job.start([sys.executable, "-c", "pass"], Path.cwd(), 3))
                self.wait_for(lambda: "child ready" in job.status()["messages"])
                ready = time.monotonic()
                if reason == "cancelled":
                    self.assertTrue(job.stop(reason))
                state = self.finished(job)
                self.assertEqual(state["state"], "error")
                self.assertIn("timed out" if reason == "timeout" else "cancelled", state["messages"][-1])
                time.sleep(max(0, ready + delay + 0.05 - time.monotonic()))
                self.assertFalse(marker.exists(), "a descendant survived process-group cleanup")
                self.assertFalse(job.stop("cancelled"))

    def test_a_child_holding_the_log_does_not_turn_success_into_a_timeout(self):
        job = CommandJob("build", "tail", 5, grace=5)
        child = "import time; time.sleep(60)"
        started = time.monotonic()
        with patch.object(processes, "LINGER", 0.5):
            self.start(job, f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {child!r}])",
                       timeout=60)
            state = self.finished(job, 15)
        self.assertLess(time.monotonic() - started, 15)
        self.assertEqual((state["state"], state["exit_code"]), ("ok", 0), state)
        self.assertIn("kept its output open", state["tail"][-1])


if __name__ == "__main__":
    unittest.main()
