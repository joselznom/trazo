#!/usr/bin/env python3
"""Launch, check, drive and stop a trazo preview built from this checkout.

Run it through the wrapper next to it, from the checkout root, so it uses the checkout's trazo:

    .agents/skills/verify-trazo/verify launch [--kind report] [--no-example]   new paper, preview; run id and URL
    .agents/skills/verify-trazo/verify doctor [--run ID]                        read-only: is this instance ours?
    .agents/skills/verify-trazo/verify drive JOURNEY.py [--run ID] [--record]   a journey in headless Chrome
    .agents/skills/verify-trazo/verify stop [--run ID]                          stop it; keep the evidence
    .agents/skills/verify-trazo/verify list                                     runs and whether they are up

Runs live in .build/verify/<id>/ (run.json, serve.log, evidence/); the paper in
<system temp>/trazo-verify/<id>/paper. A command without --run uses the newest run.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from journey import drive
from runs import PAPERS, ROOT, RUNS, alive, documents, free_port, get, load, trazo, trazo_env


def launch(args: argparse.Namespace) -> None:
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    folder, paper = RUNS / run_id, PAPERS / run_id / "paper"
    (folder / "evidence").mkdir(parents=True)
    log = folder / "setup.log"
    new = ["new", str(paper), "--title", "Verification paper", "--kind", args.kind]
    for step in (new + (["--no-example"] if args.no_example else []), ["build", "--prepare=inputs"]):
        done = trazo(*step, cwd=paper if step[0] == "build" else ROOT, log=log)
        if done.returncode:
            sys.exit(f"verify: `trazo {' '.join(step)}` failed; see {log}")
    git = ["git", "-C", str(paper), "-c", "user.name=verify", "-c", "user.email=verify@localhost"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "paper as created"], check=True)
    port = args.port or free_port()
    with (folder / "serve.log").open("w") as out:
        server = subprocess.Popen([sys.executable, "-m", "trazo", "preview", "serve", "--port", str(port)],
                                  cwd=paper, env=trazo_env(), stdout=out, stderr=subprocess.STDOUT,
                                  start_new_session=True)
    commit = subprocess.run(["git", "-C", str(ROOT), "describe", "--always", "--dirty"], capture_output=True,
                            text=True).stdout.strip()
    record = {"id": run_id, "pid": server.pid, "port": port, "url": f"http://127.0.0.1:{port}/",
              "paper": str(paper), "kind": args.kind, "example": not args.no_example, "checkout": str(ROOT),
              "commit": commit, "started": datetime.now(UTC).isoformat(timespec="seconds")}
    (folder / "run.json").write_text(json.dumps(record, indent=2) + "\n")
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        if server.poll() is not None:
            sys.exit(f"verify: the server exited ({server.returncode}); see {folder / 'serve.log'}")
        try:
            status = get(port, "/__status")
        except OSError:
            time.sleep(0.3)
            continue
        docs = documents(status)
        failed = {n: s["error"] for n, s in docs.items() if s.get("error")}
        if not status["building"] and failed:
            sys.exit(f"verify: build failed {failed}; run `stop --run {run_id}`")
        if docs and not status["building"] and all(s["version"] > 0 and s["ok"] for s in docs.values()):
            print(f"ready: run {run_id} at {record['url']} (documents: {', '.join(docs)})\npaper: {paper}\n"
                  f"evidence: {folder / 'evidence'}")
            return
        time.sleep(0.3)
    sys.exit(f"verify: not ready after {args.timeout}s; run `doctor --run {run_id}`")


def doctor(args: argparse.Namespace) -> None:
    folder, run = load(args.run)
    problems: list[str] = []
    print(f"run {run['id']}: {run['url']}  paper {run['paper']}  built from {run['checkout']} at {run['commit']}")
    if Path(run["checkout"]) != ROOT:
        problems.append(f"this run was launched from {run['checkout']}, not this checkout {ROOT}")
    import trazo as package
    if not Path(package.__file__).resolve().is_relative_to(ROOT):
        problems.append(f"trazo imports from {package.__file__}, outside {ROOT}: run through uv --project packages/trazo")
    if not alive(run["pid"]):
        problems.append(f"pid {run['pid']} is not a trazo preview server")
    try:
        status = get(run["port"], "/__status")
    except OSError as exc:
        problems.append(f"nothing answers on port {run['port']}: {exc}")
        status = None
    if status:
        server = status["server"]
        if server["pid"] != run["pid"] or Path(server["project"]).resolve() != Path(run["paper"]).resolve():
            problems.append(f"port {run['port']} belongs to pid {server['pid']} serving {server['project']}, not this run")
        for name, state in documents(status).items():
            mark = "ok" if state["ok"] and state["version"] > 0 else f"NOT READY {state.get('error', '')}"
            print(f"  {name}: version {state['version']} {mark}")
            if mark != "ok":
                problems.append(f"{name} is not built")
        print(f"  comments {status['comments']}, Word build {status['docx']['state']}, building {status['building']}")
    version = trazo("version", cwd=Path(run["paper"]))
    print("  " + (version.stdout or version.stderr).strip().replace("\n", "\n  "))
    for problem in problems:
        print(f"PROBLEM: {problem}")
    print("doctor: worth driving" if not problems else "doctor: do not drive this instance")
    sys.exit(1 if problems else 0)


def stop(args: argparse.Namespace) -> None:
    folder, run = load(args.run)
    pid = run["pid"]
    if alive(pid):
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 10
        while alive(pid) and time.monotonic() < deadline:
            time.sleep(0.2)
        if alive(pid):
            os.killpg(pid, signal.SIGKILL)
    paper_root = Path(run["paper"]).resolve().parent
    if paper_root.is_relative_to(PAPERS) and paper_root.exists():
        shutil.rmtree(paper_root)
    run["stopped"] = datetime.now(UTC).isoformat(timespec="seconds")
    (folder / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    print(f"stopped run {run['id']} (pid {pid}); paper removed; evidence kept in {folder / 'evidence'}")


def list_runs(args: argparse.Namespace) -> None:
    for path in sorted(RUNS.glob("*/run.json")):
        run = json.loads(path.read_text())
        state = "stopped" if run.get("stopped") else ("up" if alive(run["pid"]) else "DEAD (run stop)")
        print(f"{run['id']}  {state:16} {run['url']}  {run['kind']}{'' if run['example'] else ' blank'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("launch")
    start.add_argument("--kind", choices=("article", "report"), default="article")
    start.add_argument("--no-example", action="store_true")
    start.add_argument("--port", type=int, help="default: a free port (never assume 8765)")
    start.add_argument("--timeout", type=float, default=120)
    start.set_defaults(handler=launch)
    for name, handler in (("doctor", doctor), ("stop", stop)):
        command = commands.add_parser(name)
        command.add_argument("--run")
        command.set_defaults(handler=handler)
    journey = commands.add_parser("drive")
    journey.add_argument("journey")
    journey.add_argument("--run")
    journey.add_argument("--record", action="store_true", help="also write evidence/<journey>.mp4")
    journey.set_defaults(handler=drive)
    commands.add_parser("list").set_defaults(handler=list_runs)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
