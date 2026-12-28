"""Fail on a mypy error that is new, or in a module of trazo's strict override.

    python scripts/lint/python_types.py            (make typecheck; `make lint` runs it)
    python scripts/lint/python_types.py --update   (make typecheck-baseline) drop fixed errors from the baseline

python_types.json holds the errors trazo had when this check began, by file and message, without
line numbers. It only shrinks: --update never adds an error.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path

TRAZO = Path(__file__).resolve().parents[2] / "packages" / "trazo"
BASELINE = Path(__file__).with_name("python_types.json")
ERROR = re.compile(r"src/trazo/([^:]+\.py):\d+:(?:\d+:)*\s*error: (.*)")
Known = Counter[tuple[str, str]]


def strict_modules() -> set[str]:
    """The files of every module in an override that turns on the strict checks."""
    config = tomllib.loads((TRAZO / "pyproject.toml").read_text(encoding="utf-8"))
    names = [name for override in config["tool"]["mypy"].get("overrides", []) if override.get("disallow_untyped_defs")
             for name in ([override["module"]] if isinstance(override["module"], str) else override["module"])]
    files = {name: name.removeprefix("trazo").lstrip(".").replace(".", "/") for name in names}
    found = {name: f"{file}.py" if file else "__init__.py" for name, file in files.items()}
    # A misspelt or removed module would silently leave the gate.
    if missing := sorted(name for name, file in found.items() if not (TRAZO / "src/trazo" / file).is_file()):
        raise SystemExit(f"strict override lists modules with no source file: {', '.join(missing)}")
    return set(found.values())


def errors(output: str) -> list[tuple[str, str, str]]:
    """(file, message, line of mypy's output) of each error."""
    return [(m[1], re.sub(r"line \d+", "line N", m[2]), m[0]) for m in map(ERROR.match, output.splitlines()) if m]


def known() -> Known:
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    return Counter({(file, message): count for file, messages in data.items() for message, count in messages.items()})


def compare(found: list[tuple[str, str, str]], baseline: Known, strict: set[str]) -> tuple[list[str], Known]:
    """The errors that block, and the known ones that are gone."""
    now = Counter((file, message) for file, message, _ in found)
    new = now - baseline
    blocking = [line for file, message, line in found if new[file, message] or file in strict]
    return blocking, baseline - now


def shrunk(baseline: Known, gone: Known) -> dict[str, dict[str, int]]:
    left = baseline - gone
    files = sorted({file for file, _ in left})
    return {file: {message: left[file, message] for f, message in sorted(left) if f == file} for file in files}


def main(argv: list[str]) -> int:
    strict = strict_modules()
    run = subprocess.run([sys.executable, "-m", "mypy", "--no-color-output"], cwd=TRAZO, capture_output=True, text=True)
    found = errors(run.stdout)
    # mypy exits 0 when clean and 1 with errors; anything else means it did not check.
    if run.returncode not in (0, 1) or bool(run.returncode) != bool(found):
        print(run.stdout + run.stderr, end="")
        return run.returncode or 1
    baseline = known()
    blocking, gone = compare(found, baseline, strict)
    if blocking:
        print("\n".join(blocking) + "\n\nFix these: scripts/lint/python_types.json only shrinks.")
        return 1
    if gone and "--update" in argv:
        BASELINE.write_text(json.dumps(shrunk(baseline, gone), indent=1) + "\n", encoding="utf-8")
    elif gone:
        print(f"{gone.total()} known type errors are gone: run `make typecheck-baseline` and commit scripts/lint/python_types.json")
        return 1
    print(f"types: nothing new ({len(found)} known errors, {len(strict)} strict modules clean)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
