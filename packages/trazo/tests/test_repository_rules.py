"""Rules of this repository that used to be prose in AGENTS.md: each failure says what to do."""

import ast
import hashlib
import json
import re
import subprocess
import sys
import tomllib
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)

import trazo
from trazo import cli, project

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "packages/trazo/src/trazo"
sys.path.insert(0, str(REPO / "scripts"))
import check  # noqa: E402
import risk  # noqa: E402

RENDERER_SHA256 = "41dd04c3e8a95b79c8a404fb97a51f0b5a25e902f0b100adde44ee06023e0599"


def tracked(*patterns: str) -> list[str]:
    done = subprocess.run(["git", "ls-files", "-z", "--", *patterns], cwd=REPO, capture_output=True)
    if done.returncode:
        raise unittest.SkipTest("not a git checkout")
    return [name for name in done.stdout.decode().split("\0") if name and (REPO / name).is_file()]


class DependencyTests(unittest.TestCase):
    def test_trazo_runs_on_the_standard_library_alone(self):
        config = tomllib.loads((REPO / "packages/trazo/pyproject.toml").read_text())
        self.assertEqual(config["project"]["dependencies"], [], "trazo has no runtime dependencies")
        for path in sorted(SRC.rglob("*.py")):
            if "assets" in path.relative_to(SRC).parts:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                         else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
                for name in names:
                    self.assertIn(name.split(".")[0], {*sys.stdlib_module_names, "trazo"},
                                  f"{path.name}:{node.lineno}: trazo imports only the standard library")

    def test_a_paper_never_depends_on_trazo(self):
        for name in tracked("template/*.py", "template/**/*.py", "template/**/*.py.jinja", "template/pyproject.toml.jinja"):
            self.assertNotRegex((REPO / name).read_text(encoding="utf-8"),
                                r"(?m)^\s*(?:import|from) trazo\b|^dependencies = \[[^\]]*trazo",
                                f"{name}: papers run trazo through .trazo/trazo")


class ContractTests(unittest.TestCase):
    def test_every_setting_is_documented_beside_its_default(self):
        def keys(table: dict, prefix: str = ""):
            for key, value in table.items():
                yield prefix + key
                if isinstance(value, dict) and key != "documents":
                    yield from keys(value, f"{prefix}{key}.")
        missing = [key for key in keys(project.DEFAULTS)
                   if not re.search(rf"\b{re.escape(key.rpartition('.')[2])}\b", project.__doc__)]
        self.assertEqual(missing, [], "describe these trazo.toml settings in the docstring of project.py")

    def test_every_document_setting_is_documented_beside_its_default(self):
        with self.assertRaises(project.ConfigError) as refused:
            project.merge(project.DEFAULTS, {"documents": {"manuscript": {"path": "x", "nonsense": 1}}})
        named = re.search(r"needs (\w+) \(and optional (.+)\)", str(refused.exception))
        for key in [named[1], *re.split(r", | and ", named[2])]:
            self.assertRegex(project.__doc__.split("[paths]")[0], rf"\b{key} = ",
                             f"show documents.{key} in the trazo.toml example at the top of project.py")

    def test_the_diagram_renderer_is_unchanged(self):
        digest = hashlib.sha256((SRC / "assets/diagram/renderer.js").read_bytes()).hexdigest()
        self.assertEqual(digest, RENDERER_SHA256, "renderer.js stamps every diagram export, so this change makes the "
                         "exports of every paper stale. If it is needed: update RENDERER_SHA256, run "
                         "`make template-diagrams template-variants` and add an upgrade note to CHANGELOG.md")

    def test_one_version_everywhere(self):
        found = {name: re.search(pattern, (REPO / name).read_text(encoding="utf-8"), re.M)[1] for name, pattern in {
            "packages/trazo/pyproject.toml": r'^version = "(.+)"',
            "copier.yml": r"^trazo_version:\n(?:  .+\n)*?  default: v(.+)$"}.items()}
        found |= {name: json.loads((REPO / name).read_text())["version"]
                  for name in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json")}
        self.assertEqual(found, dict.fromkeys(found, trazo.__version__))

    def test_the_template_ships_trazos_skills(self):
        for target in ("template/.agents/skills", "template/.claude/skills"):
            for source in sorted((SRC / "skills").rglob("*")):
                if source.is_file() and source.name != ".DS_Store" and "__pycache__" not in source.parts:
                    copy = REPO / target / source.relative_to(SRC / "skills")
                    self.assertTrue(copy.is_file() and copy.read_bytes() == source.read_bytes(),
                                    f"{copy.relative_to(REPO)} is stale: run `make template-agents template-variants`")


class InstructionTests(unittest.TestCase):
    """What a document says exists, exists, and the text an agent always reads stays small."""

    BUDGET = {"AGENTS.md": 1000, "CLAUDE.md": 100, "template/AGENTS.md": 1000, "template/CLAUDE.md": 100}

    def test_always_loaded_text_stays_small(self):
        for name, limit in self.BUDGET.items():
            self.assertLessEqual((REPO / name).stat().st_size, limit,
                                 f"{name}: in a blinded comparison longer instructions did not improve the work. "
                                 "Turn the rule into a check, or cut another line")

    def documents(self) -> dict[str, str]:
        generated = ("template/.agents/", "template/.claude/", "packages/trazo/tests/", "packages/trazo/src/trazo/assets/")
        return {name: (REPO / name).read_text(encoding="utf-8") for name in tracked("*.md", "**/*.md", "*.md.jinja")
                if name != "CHANGELOG.md" and not name.startswith(generated)}

    def test_links_and_make_targets_exist(self):
        targets = set(re.findall(r"^([\w-]+):", (REPO / "Makefile").read_text(), re.M))
        for name, text in self.documents().items():
            for link in re.findall(r"\]\((?!https?:|mailto:|#)([^)\s#]+)", text):
                if not name.startswith(("template/", "packages/trazo/src/")):
                    self.assertTrue((REPO / name).parent.joinpath(link).exists(), f"{name}: broken link {link}")
            for target in re.findall(r"`make ([a-z][\w-]*)", text):
                self.assertIn(target, targets, f"{name}: no `make {target}`")

    def test_repository_paths_exist(self):
        top = {name.split("/")[0] for name in tracked()} - {"template"}
        for name, text in self.documents().items():
            if name.startswith(("template/", "packages/trazo/src/")):
                continue
            for path in re.findall(r"`([\w.-]+/[\w./-]+)`", text):
                if path.split("/")[0] in top and "NAME" not in path:
                    self.assertTrue((REPO / path).exists(), f"{name}: `{path}` does not exist")

    def test_the_commands_an_agent_is_told_to_run_exist(self):
        named = {match for name, text in self.documents().items() if name.startswith(("template/", "packages/", "plugin/"))
                 for match in re.findall(r"\.trazo/trazo ([a-z]+)(?: ([a-z]+)\b)?", text)}
        grouped = {"review", "preview", "diagram", "table", "submission", "abbreviations"}
        for command, action in sorted(named):
            if command == "version":
                continue
            self.assertIn(command, cli.COMMANDS)
            if action and command in grouped:
                with self.assertRaises(SystemExit) as stopped, redirect_stdout(StringIO()):
                    cli.main([command, action, "--help"])
                self.assertEqual(stopped.exception.code, 0, f"no `trazo {command} {action}`")


class ChangeTests(unittest.TestCase):
    def test_a_file_rule_wins_over_its_folder(self):
        for path, tier in {"packages/trazo/src/trazo/assets/diagram/renderer.js": "high",
                           "packages/trazo/src/trazo/assets/preview/preview.js": "low",
                           "template/.claude/skills/comments/SKILL.md": "low", "template/AGENTS.md": "high",
                           "scripts/ci-linux.sh": "high", "scripts/build-logo.py": "low",
                           "packages/trazo/src/trazo/mcp_calls.py": "high",
                           "packages/trazo/src/trazo/counts.py": "medium"}.items():
            self.assertEqual(risk.classify(path)[0], tier, path)

    def test_every_rule_still_names_a_file(self):
        files = tracked()
        patterns = {pattern for pattern, _, _ in risk.RULES} | {p for _, paths in check.CHECKS for p in paths}
        unused = [p for p in sorted(patterns) if not any(risk.matches(p, name) for name in files)]
        self.assertEqual(unused, [], "scripts/risk.py or scripts/check.py names files that are gone")

    def test_a_change_gets_the_checks_it_needs(self):
        self.assertEqual(check.needed([]), ["lint", "typecheck-strict"])
        self.assertIn("test-update", check.needed(["template/AGENTS.md"]))
        self.assertNotIn("test-update", check.needed(["packages/trazo/src/trazo/counts.py"]))
        self.assertIn("test-acceptance", check.needed(["scripts/acceptance/run.py"]))


if __name__ == "__main__":
    unittest.main()
