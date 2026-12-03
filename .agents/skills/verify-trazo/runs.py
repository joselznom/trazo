from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
RUNS = ROOT / ".build" / "verify"
PAPERS = Path(tempfile.gettempdir()).resolve() / "trazo-verify"
STATUS_KEYS = {"comments", "docx", "building", "digest", "synced", "server"}
LOCAL_GIT_VARS = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True,
                                check=True).stdout.split()


def paper_env() -> dict[str, str]:
    env = dict(os.environ)
    for name in ("TRAZO_ROOT", *LOCAL_GIT_VARS):
        env.pop(name, None)
    return env


def trazo(*args: str, cwd: Path, log: Path | None = None) -> subprocess.CompletedProcess[str]:
    done = subprocess.run([sys.executable, "-m", "trazo", *args], cwd=cwd, env=paper_env(),
                          capture_output=True, text=True)
    if log:
        with log.open("a", encoding="utf-8") as out:
            out.write(f"$ trazo {' '.join(args)}  (exit {done.returncode})\n{done.stdout}{done.stderr}\n")
    return done


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def get(port: int, path: str, timeout: float = 5) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=timeout) as reply:
        return json.loads(reply.read())


def documents(status: dict) -> dict[str, dict]:
    return {name: state for name, state in status.items() if name not in STATUS_KEYS}


def built(state: dict) -> bool:
    return state["version"] > 0 and state["ok"]


def run_dir(run_id: str | None) -> Path:
    if run_id:
        folder = RUNS / run_id
    else:
        runs = sorted(RUNS.glob("*/run.json"))
        if not runs:
            sys.exit("verify: no run yet; start one with `launch`")
        folder = runs[-1].parent
    if not (folder / "run.json").is_file():
        sys.exit(f"verify: no run at {folder}")
    return folder


def load(run_id: str | None) -> tuple[Path, dict]:
    folder = run_dir(run_id)
    return folder, json.loads((folder / "run.json").read_text())


def save(folder: Path, record: dict) -> None:
    (folder / "run.json").write_text(json.dumps(record, indent=2) + "\n")


def serving(run: dict) -> bool:
    if run.get("stopped") or not run.get("pid"):
        return False
    command = subprocess.run(["ps", "-o", "command=", "-p", str(run["pid"])], capture_output=True,
                             text=True).stdout
    return f"trazo preview serve --port {run['port']}" in command


def owner_problem(run: dict, status: dict) -> str | None:
    server = status["server"]
    if server["pid"] != run["pid"] or Path(server["project"]).resolve() != Path(run["paper"]).resolve():
        return f"port {run['port']} belongs to pid {server['pid']} serving {server['project']}, not this run"
    return None
