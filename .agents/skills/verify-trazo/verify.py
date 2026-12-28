"""Launch, check, drive and stop a trazo preview built from this checkout.

Run it through the wrapper next to it, from the checkout root, so it uses the checkout's trazo:

    .agents/skills/verify-trazo/verify launch [--kind report] [--no-example]   new paper, preview; run id and URL
    .agents/skills/verify-trazo/verify doctor [--run ID]                        read-only: is this instance ours?
    .agents/skills/verify-trazo/verify drive JOURNEY.py [--run ID] [--record]   a journey in headless Chrome
    .agents/skills/verify-trazo/verify stop [--run ID]                          stop it; keep the evidence
    .agents/skills/verify-trazo/verify list                                     runs and whether they are up

Runs live in .build/verify/<id>/ (run.json, serve.log, evidence/); the paper in
<system temp>/trazo-verify/<id>/paper. A command without --run uses the newest run. Stop every run you
launch; other previews on this computer may be the owner's.
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import journey
from journey import drive
from runs import (
    PAPERS,
    ROOT,
    RUNS,
    built,
    documents,
    free_port,
    get,
    load,
    owner_problem,
    paper_env,
    save,
    serving,
    trazo,
)
from trazo.portable import kill_group

READY_TIMEOUT = 120


def launch(args: argparse.Namespace) -> None:
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + f"-{os.getpid()}"
    folder, paper = RUNS / run_id, PAPERS / run_id / "paper"
    (folder / "evidence").mkdir(parents=True)
    log = folder / "setup.log"
    port = free_port()
    commit = subprocess.run(["git", "-C", str(ROOT), "describe", "--always", "--dirty"], capture_output=True,
                            text=True, env=paper_env()).stdout.strip()
    record = {"id": run_id, "pid": None, "port": port, "url": f"http://127.0.0.1:{port}/",
              "paper": str(paper), "kind": args.kind, "example": not args.no_example, "checkout": str(ROOT),
              "commit": commit, "started": datetime.now(UTC).isoformat(timespec="seconds")}
    save(folder, record)
    new = ["new", str(paper), "--title", "Verification paper", "--kind", args.kind]
    if args.no_example:
        new.append("--no-example")
    if trazo(*new, cwd=ROOT, log=log).returncode:
        sys.exit(f"verify: `trazo {' '.join(new)}` failed; see {log}; run `stop --run {run_id}`")
    if trazo("build", "--prepare=inputs", cwd=paper, log=log).returncode:
        sys.exit(f"verify: `trazo build --prepare=inputs` failed; see {log}; run `stop --run {run_id}`")
    git = ["git", "-C", str(paper), "-c", "user.name=verify", "-c", "user.email=verify@localhost"]
    for step in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "paper as created"]):
        if subprocess.run([*git, *step], env=paper_env()).returncode:
            sys.exit(f"verify: `git {step[0]}` in the paper failed; run `stop --run {run_id}`")
    with (folder / "serve.log").open("w") as out:
        server = subprocess.Popen([sys.executable, "-m", "trazo", "preview", "serve", "--port", str(port)],
                                  cwd=paper, env=paper_env(), stdout=out, stderr=subprocess.STDOUT,
                                  start_new_session=True)
    record["pid"] = server.pid
    save(folder, record)
    deadline = time.monotonic() + READY_TIMEOUT
    while time.monotonic() < deadline:
        if server.poll() is not None:
            sys.exit(f"verify: the server exited ({server.returncode}); see {folder / 'serve.log'}")
        try:
            status = get(port, "/__status")
        except OSError:
            time.sleep(0.3)
            continue
        problem = owner_problem(record, status)
        if problem:
            sys.exit(f"verify: {problem}; run `stop --run {run_id}`")
        docs = documents(status)
        failed = {n: s["error"] for n, s in docs.items() if s.get("error")}
        if not status["building"] and failed:
            sys.exit(f"verify: build failed {failed}; run `stop --run {run_id}`")
        if docs and not status["building"] and all(built(s) for s in docs.values()):
            print(f"ready: run {run_id} at {record['url']} (documents: {', '.join(docs)})\npaper: {paper}\n"
                  f"evidence: {folder / 'evidence'}")
            return
        time.sleep(0.3)
    sys.exit(f"verify: not ready after {READY_TIMEOUT}s; run `doctor --run {run_id}`")


def doctor(args: argparse.Namespace) -> None:
    folder, run = load(args.run)
    problems: list[str] = []
    print(f"run {run['id']}: {run['url']}  paper {run['paper']}  built from {run['checkout']} at {run['commit']}")
    if Path(run["checkout"]) != ROOT:
        problems.append(f"this run was launched from {run['checkout']}, not this checkout {ROOT}")
    import trazo as package
    if not Path(package.__file__).resolve().is_relative_to(ROOT):
        problems.append(f"trazo imports from {package.__file__}, outside {ROOT}: run through uv --project packages/trazo")
    if not serving(run):
        problems.append(f"pid {run['pid']} is not this run's trazo preview server")
    try:
        status = get(run["port"], "/__status")
    except OSError as exc:
        problems.append(f"nothing answers on port {run['port']}: {exc}")
        status = None
    if status:
        problem = owner_problem(run, status)
        if problem:
            problems.append(problem)
        for name, state in documents(status).items():
            ready = built(state)
            print(f"  {name}: version {state['version']} " + ("ok" if ready else f"NOT READY {state.get('error', '')}"))
            if not ready:
                problems.append(f"{name} is not built")
        print(f"  Word build {status['docx']['state']}, building {status['building']}")
    if Path(run["paper"]).is_dir():
        version = trazo("version", cwd=Path(run["paper"]))
        print("  " + (version.stdout or version.stderr).strip().replace("\n", "\n  "))
    else:
        problems.append(f"the paper {run['paper']} is gone" + (" (run stopped)" if run.get("stopped") else ""))
    for problem in problems:
        print(f"PROBLEM: {problem}")
    print("doctor: worth driving" if not problems else "doctor: do not drive this instance")
    sys.exit(1 if problems else 0)


def stop(args: argparse.Namespace) -> None:
    folder, run = load(args.run)
    pid = run["pid"]
    if serving(run):
        try:
            problem = owner_problem(run, get(run["port"], "/__status"))
        except OSError as exc:
            problem = f"pid {pid} does not answer on port {run['port']} ({exc}), so it cannot be told apart"
        if problem:
            sys.exit(f"verify: not stopping pid {pid}: {problem}")
        kill_group(pid, signal.SIGTERM)
        deadline = time.monotonic() + 10
        while serving(run) and time.monotonic() < deadline:
            time.sleep(0.2)
        if serving(run):
            kill_group(pid)
    paper_root = Path(run["paper"]).resolve().parent
    if paper_root.is_relative_to(PAPERS) and paper_root.exists():
        shutil.rmtree(paper_root)
    run["stopped"] = run.get("stopped") or datetime.now(UTC).isoformat(timespec="seconds")
    save(folder, run)
    print(f"stopped run {run['id']} (pid {pid}); paper removed; evidence kept in {folder / 'evidence'}")


def list_runs(args: argparse.Namespace) -> None:
    for path in sorted(RUNS.glob("*/run.json")):
        run = json.loads(path.read_text())
        state = "stopped" if run.get("stopped") else ("up" if serving(run) else "DEAD (run stop)")
        print(f"{run['id']}  {state:16} {run['url']}  {run['kind']}{'' if run['example'] else ' blank'}")


def journey_help() -> str:
    lines = [str(journey.__doc__)]
    for name, owner in (("page", journey.Page), ("run", journey.Run)):
        for method, function in inspect.getmembers(owner, inspect.isfunction):
            if not method.startswith("_"):
                signature = inspect.signature(function)
                own = [p.replace(annotation=p.empty) for key, p in signature.parameters.items() if key != "self"]
                lines.append(f"    {name}.{method}{signature.replace(parameters=own, return_annotation=signature.empty)}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, epilog=journey_help(),
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("launch")
    start.add_argument("--kind", choices=("article", "report"), default="article")
    start.add_argument("--no-example", action="store_true")
    start.set_defaults(handler=launch)
    for name, handler in (("doctor", doctor), ("stop", stop)):
        command = commands.add_parser(name)
        command.add_argument("--run")
        command.set_defaults(handler=handler)
    driver = commands.add_parser("drive")
    driver.add_argument("journey")
    driver.add_argument("--run")
    driver.add_argument("--record", action="store_true", help="also write evidence/<journey>.mp4")
    driver.set_defaults(handler=drive)
    commands.add_parser("list").set_defaults(handler=list_runs)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
