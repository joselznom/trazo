"""Rules for trazo's own past mistakes that ruff and mypy have no check for.

    python scripts/lint/rules.py [FILE...]     (default: every tracked Python file)

A line that breaks a rule on purpose says so with `# allow <rule>: <reason>` on the
statement's first line; an allow that no longer matches anything is an error too.
"""

from __future__ import annotations

import ast
import io
import re
import subprocess
import sys
import tokenize
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
ALLOW = re.compile(r"#\s*allow ([a-z-]+)(?:: *(\S.*))?")
SOURCE = "packages/trazo/src/trazo/"
TEMPLATE = ("template/", SOURCE + "assets/template/")
RULES = {
    "unbounded-wait": "waits forever if the other side hangs: pass a timeout",
    "unbounded-poll": "sleeps in a loop with no deadline: compare time.monotonic() with one",
    "raw-write": "a crash or a full disk leaves half a file: use review_storage.write_atomic",
    "undecodable": "the handler misses ValueError, so a damaged or re-encoded file crashes the caller",
    "patched-process": "patches the whole process, so a thread of another test sees it: inject it instead",
    "git-environment": "inside a git hook GIT_DIR points at another repository: pass env=",
}
WAITS = {"wait", "communicate", "join", "acquire"}
RUNNERS = {"run", "call", "check_call", "check_output", "urlopen"}
DEADLINE = re.compile(r"deadline|timeout|monotonic|until|expires|limit|stop|closed|attempt|range|tries", re.I)
CHECKED = (SOURCE, ".agents/")  # what users and agents run; tests and scripts have a runner with a limit
SCRATCH = {"TemporaryDirectory", "scratch_folder", "mkdtemp"}
SHARED = re.compile(r"(?:time\.(?:sleep|time|monotonic)|os\.(?:replace|kill|fsync)|threading\.\w+)")


class Finding(NamedTuple):
    path: str
    line: int
    rule: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.rule}: {RULES.get(self.rule, 'unknown rule, or nothing to allow')}"


def _name(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def _calls(node: ast.AST) -> Iterator[ast.Call]:
    return (n for n in ast.walk(node) if isinstance(n, ast.Call))


def _is_module(node: ast.expr, *names: str) -> bool:
    return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in names


def _unbounded(call: ast.Call) -> bool:
    name, given = _name(call.func), {k.arg for k in call.keywords}
    if given & {"timeout", None}:
        return False
    if name in WAITS:
        return isinstance(call.func, ast.Attribute) and not call.args and not given - {"input"}
    return name in RUNNERS and (name == "urlopen" or _is_module(call.func, "subprocess"))


def _writes(call: ast.Call) -> bool:
    name = _name(call.func)
    if name in ("write_text", "write_bytes"):
        return True
    modes = [a for a in (*call.args[:2], *(k.value for k in call.keywords if k.arg == "mode"))
             if isinstance(a, ast.Constant) and isinstance(a.value, str)]
    return name == "open" and any(re.fullmatch(r"wb?\+?", str(m.value)) for m in modes)


def _caught(handler: ast.ExceptHandler) -> set[str]:
    kind = handler.type
    return {_name(n) for n in (kind.elts if isinstance(kind, ast.Tuple) else [kind])} if kind else {"BaseException"}


def _misses_decode_errors(node: ast.Try) -> bool:
    caught = set().union(*(_caught(h) for h in node.handlers)) if node.handlers else set()
    if not caught & {"OSError", "FileNotFoundError", "JSONDecodeError", "TOMLDecodeError"}:
        return False
    if caught & {"ValueError", "Exception", "BaseException"}:
        return False
    return "UnicodeDecodeError" not in caught and any(_decodes(c) for part in node.body for c in _calls(part))


def _decodes(call: ast.Call) -> bool:
    """Reads bytes as text strictly: a file, or bytes given to json.loads."""
    name = _name(call.func)
    if name in ("read_text", "decode"):
        return not any(k.arg == "errors" for k in call.keywords)
    return name == "loads" and any(_name(c.func) in ("read_bytes", "read") for a in call.args for c in _calls(a))


def _scratch_calls(tree: ast.Module) -> set[ast.Call]:
    """The calls of functions that make a temporary folder: what they write there is thrown away."""
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    return {c for f in functions if any(_name(c.func) in SCRATCH for c in _calls(f)) for c in _calls(f)}


def _patched(call: ast.Call) -> bool:
    if _name(call.func) == "patch" and call.args and isinstance(call.args[0], ast.Constant):
        return bool(SHARED.fullmatch(str(call.args[0].value)))
    if _name(call.func) == "object" and len(call.args) > 1 and isinstance(call.args[1], ast.Constant):
        return bool(SHARED.fullmatch(f"{ast.unparse(call.args[0]).rsplit('.', 1)[-1]}.{call.args[1].value}"))
    return False


def _plain_git(call: ast.Call) -> bool:
    if not (_is_module(call.func, "subprocess") and call.args and isinstance(call.args[0], ast.List)):
        return False
    first = call.args[0].elts[0] if call.args[0].elts else None
    return isinstance(first, ast.Constant) and first.value == "git" and not {k.arg for k in call.keywords} & {"env", None}


def broken(tree: ast.Module, path: str) -> Iterator[tuple[int, str]]:
    checked, scratch = path.startswith(CHECKED), _scratch_calls(tree)
    in_source, in_tests = path.startswith(SOURCE), "/tests/" in path or Path(path).name.startswith("test_")
    for node in ast.walk(tree):
        if isinstance(node, ast.While):
            sleeps = [c for c in _calls(node) if _name(c.func) == "sleep"]
            if checked and sleeps and not DEADLINE.search(ast.unparse(node)):
                yield node.lineno, "unbounded-poll"
        elif isinstance(node, ast.Try) and _misses_decode_errors(node):
            yield node.handlers[0].lineno, "undecodable"
        elif isinstance(node, ast.Call):
            if checked and _unbounded(node):
                yield node.lineno, "unbounded-wait"
            if in_source and node not in scratch and _writes(node):
                yield node.lineno, "raw-write"
            if in_tests and _patched(node):
                yield node.lineno, "patched-process"
            if checked and _plain_git(node):
                yield node.lineno, "git-environment"


def check(text: str, path: str) -> list[Finding]:
    comments = [t for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT]
    allowed = {(t.start[0], m[1]): bool(m[2]) for t in comments for m in ALLOW.finditer(t.string)}
    found = set(broken(ast.parse(text), path))
    kept = [Finding(path, line, rule) for line, rule in found if not allowed.get((line, rule))]
    return sorted(kept + [Finding(path, line, f"allow {rule}") for line, rule in allowed if (line, rule) not in found])


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", "*.py"], cwd=ROOT, capture_output=True, check=True, timeout=60)
    return [p for p in out.stdout.decode().split("\0") if p and not p.startswith(TEMPLATE) and (ROOT / p).is_file()]


def main(paths: list[str]) -> int:
    findings = [f for path in paths or tracked() for f in check((ROOT / path).read_text(encoding="utf-8"), path)]
    print("\n".join(map(str, findings)) or "trazo rules: clean")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
