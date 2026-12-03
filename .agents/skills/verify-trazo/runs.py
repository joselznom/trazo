"""A run: one paper and its preview server, recorded in .build/verify/<id>/run.json."""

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


def trazo_env() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("TRAZO_ROOT", None)
    return env


def trazo(*args: str, cwd: Path, log: Path | None = None) -> subprocess.CompletedProcess[str]:
    done = subprocess.run([sys.executable, "-m", "trazo", *args], cwd=cwd, env=trazo_env(),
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


def alive(pid: int) -> bool:
    command = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
    return "trazo preview serve" in command

