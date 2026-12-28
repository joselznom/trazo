#!/usr/bin/env python3
"""Run the checks a change needs before it is done, chosen by the files it touches.

    make check                 # everything the change needs
    make check CHECK=--list    # only name the checks
    make check CHECK=--quick   # lint and types, seconds

The table below is the one place that says which change needs which check."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from risk import REPO, SRC, changed_files, matches

PACKAGE = ("packages/trazo/", "plugin/", "hooks/", ".claude-plugin/", ".codex-plugin/", ".codex-mcp.json", "template/",
           "copier.yml", "scripts/", "Makefile", ".githooks/", ".github/", "AGENTS.md", "*.md")
TEMPLATE = ("template/", "copier.yml", SRC, "scripts/", "packages/trazo/pyproject.toml", "Makefile")
CHECKS = (  # (make target, the paths that need it; () = every change)
    ("lint", ()),
    ("typecheck-strict", ()),
    ("test-package", PACKAGE),
    ("test-acceptance", ("scripts/acceptance/", "scripts/test-package.py")),
    ("test-fuzz", ("scripts/fuzz/",)),
    ("test-template", TEMPLATE),
    ("test-update", ("template/", "copier.yml", SRC + "new.py", SRC + "update*.py", SRC + "variants.py",
                     SRC + "manifest.py", SRC + "skills/", SRC + "assets/template/", "scripts/update-test.sh",
                     "scripts/template*.py")),
)


def needed(changed: list[str]) -> list[str]:
    return [target for target, paths in CHECKS
            if not paths or any(matches(pattern, path) for path in changed for pattern in paths)]


def run(target: str) -> tuple[str, float, str | None]:
    started = time.monotonic()
    done = subprocess.run(["make", "--no-print-directory", target], cwd=REPO, capture_output=True, text=True)
    return target, time.monotonic() - started, done.stdout + done.stderr if done.returncode else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="branch or commit to compare with")
    parser.add_argument("--list", action="store_true", help="name the checks and stop")
    parser.add_argument("--quick", action="store_true", help="only lint and types")
    args = parser.parse_args()
    targets = needed([] if args.quick else changed_files(args.base))
    if args.list:
        print("\n".join(targets))
        return 0
    fast = [target for target in targets if target in ("lint", "typecheck-strict")]
    for group in (fast, [target for target in targets if target not in fast]):
        failed = False
        with ThreadPoolExecutor(max(len(group), 1)) as pool:
            for future in as_completed([pool.submit(run, target) for target in group]):
                target, seconds, output = future.result()
                print(f"{'ok' if output is None else 'FAILED':<7} make {target}  {seconds:.0f} s", flush=True)
                if output is not None:
                    print("\n".join(output.splitlines()[-60:]), flush=True)
                    failed = True
        if failed:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
