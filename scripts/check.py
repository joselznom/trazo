#!/usr/bin/env python3
"""Run the checks a change needs before it is done, chosen by the files it touches.

    make check                 # everything the change needs; stops at the first failure
    make check CHECK=--list    # only name the checks
    make check CHECK=--quick   # lint and types, seconds

The table below is the one place that says which change needs which check."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time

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
    for target in targets:
        started = time.monotonic()
        done = subprocess.run(["make", "--no-print-directory", target], cwd=REPO, capture_output=True, text=True)
        print(f"{'ok' if done.returncode == 0 else 'FAILED':<7} make {target}  {time.monotonic() - started:.0f} s", flush=True)
        if done.returncode:
            print("\n".join((done.stdout + done.stderr).splitlines()[-60:]))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
