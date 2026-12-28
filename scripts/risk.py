#!/usr/bin/env python3
"""The lowest risk tier a change may have, from the files it touches.

    python3 scripts/risk.py [--base REF] [PATH...]

Without PATH, the files changed since the merge base with REF (origin/develop, else develop),
uncommitted and untracked ones included. A person or an agent may raise the tier (a public
signature, a contract or a dependency change is high), never lower it. Low: read the evidence.
Medium: read the diff. High: read the diff and take the quiz."""

from __future__ import annotations

import argparse
import fnmatch
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TIERS = ("low", "medium", "high")
SRC = "packages/trazo/src/trazo/"

# A name ending in / is a folder. A file pattern wins over a folder, a longer folder over a
# shorter one, and a path nothing names is medium.
HIGH = {
    "the Word build": (
        *(SRC + name for name in ("build_graph.py", "builds.py", "pandoc_*.py", "uv_sync.py", "crossref.py",
                                  "numbering.py", "expand.py", "citations.py", "frontmatter.py", "abbreviations.py",
                                  "docx_indexes.py")),),
    "what papers depend on": (SRC + "project.py", SRC + "cli.py", SRC + "assets/diagram/renderer.js"),
    "creating and updating papers": (
        *(SRC + name for name in ("new.py", "update.py", "variants.py", "manifest.py")), "copier.yml", "template/",
        "scripts/update-test.sh", "scripts/template-variants.py", "scripts/template_snapshot.py"),
    "the agent": (SRC + "skills/", SRC + "agents.py", SRC + "mcp*.py", "plugin/", ".claude-plugin/", ".codex-plugin/",
                  ".codex-mcp.json", "hooks/"),
    "setup": tuple(SRC + name for name in ("tool_setup.py", "doctor.py", "machine.py", "dependencies.py", "browser.py")),
    "release and the quality gate": (
        "Makefile", ".githooks/", ".github/", ".gitattributes", "scripts/check-file-size.sh", "scripts/ci-*.sh",
        "scripts/risk.py", "scripts/check.py", "packages/trazo/pyproject.toml", "packages/trazo/uv.lock",
        SRC + "__init__.py"),
}
LOW = {
    "the editors and the preview's look": (SRC + "diagram_editor.py", SRC + "table_editor.py", SRC + "assets/"),
    "development scripts": ("scripts/",),
    "docs": ("README.md", "packages/trazo/README.md", "docs/", "CHANGELOG.md", "AGENTS.md",
             "CLAUDE.md"),
    "generated files": (SRC + "assets/template/", "template/.agents/skills/", "template/.claude/skills/",
                        "template/figures/output/diagrams/", "template/.trazo/templates/reference_universal.docx"),
}
RULES = [(pattern, tier, area) for tier, areas in (("high", HIGH), ("low", LOW))
         for area, patterns in areas.items() for pattern in patterns]


def matches(pattern: str, path: str) -> bool:
    return path.startswith(pattern) if pattern.endswith("/") else fnmatch.fnmatchcase(path, pattern)


def classify(path: str) -> tuple[str, str]:
    """(tier, area) of one repository path."""
    found = [rule for rule in RULES if matches(rule[0], path)]
    if not found:
        return "medium", "everything else"
    _, tier, area = max(found, key=lambda rule: (not rule[0].endswith("/"), len(rule[0])))
    return tier, area


def git(*args: str) -> list[str]:
    done = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True)
    return [name for name in done.stdout.split("\0") if name]


def changed_files(base: str | None = None) -> list[str]:
    """Files changed since the merge base with `base`, uncommitted and untracked ones included."""
    for ref in (base,) if base else ("origin/develop", "develop"):
        merged = subprocess.run(["git", "merge-base", "HEAD", ref], cwd=REPO, capture_output=True, text=True)
        if merged.returncode == 0:
            changed = git("diff", "--name-only", "--no-renames", "-z", merged.stdout.strip(), "--")
            return sorted({*changed, *git("ls-files", "-z", "--others", "--exclude-standard")})
    sys.exit(f"no merge base with {base or 'origin/develop or develop'}; pass --base REF")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="branch or commit to compare with")
    parser.add_argument("paths", nargs="*", metavar="PATH")
    args = parser.parse_args()
    rows = [(*classify(path), path) for path in args.paths or changed_files(args.base)]
    if not rows:
        print("no changed files")
        return 0
    for tier, area, path in sorted(rows, key=lambda row: (-TIERS.index(row[0]), row[2])):
        print(f"{tier:<7} {path}  ({area})")
    print(f"minimum tier: {max((row[0] for row in rows), key=TIERS.index)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
