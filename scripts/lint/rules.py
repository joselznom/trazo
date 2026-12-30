"""Rules for trazo's own past mistakes that ruff and mypy have no check for.

    python scripts/lint/rules.py     (every tracked Python file)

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
TIMEOUT_POSITION = {"wait": 0, "join": 0, "communicate": 1, "acquire": 1}
RUNNERS = {"run", "call", "check_call", "check_output"}
DEADLINE = re.compile(r"deadline|timeout|monotonic|until|expires|limit|stop|closed|attempt|range|tries", re.I)
SHIPPED = (SOURCE, ".agents/")
SCRATCH = {"TemporaryDirectory", "scratch_folder"}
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


def _in_subprocess(node: ast.expr) -> bool:
    return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "subprocess"


def _is(node: ast.expr | None, value: object) -> bool:
    return isinstance(node, ast.Constant) and node.value is value


def _unbounded(call: ast.Call) -> bool:
    name, given = _name(call.func), {k.arg: k.value for k in call.keywords}
    waits = name in TIMEOUT_POSITION and isinstance(call.func, ast.Attribute)
    if not (waits or name == "urlopen" or (name in RUNNERS and _in_subprocess(call.func))):
        return False
    if "timeout" in given:
        return _is(given["timeout"], None)
    if None in given:
        return False
    if waits:
        polls = name == "acquire" and any(_is(blocking, False) for blocking in (*call.args[:1], given.get("blocking")))
        timeout = call.args[TIMEOUT_POSITION[name]:]
        return not polls and (not timeout or _is(timeout[0], None))
    return True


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
    caught = set().union(*(_caught(h) for h in node.handlers))
    if not caught & {"OSError", "FileNotFoundError", "JSONDecodeError", "TOMLDecodeError"}:
        return False
    if caught & {"UnicodeDecodeError", "UnicodeError", "ValueError", "Exception", "BaseException"}:
        return False
    return any(_decodes(c) for part in node.body for c in _calls(part))


def _decodes(call: ast.Call) -> bool:
    """Reads bytes as text strictly: a file, or bytes given to json.loads."""
    name = _name(call.func)
    if name in ("read_text", "decode"):
        return not any(k.arg == "errors" for k in call.keywords)
    return name == "loads" and any(_name(c.func) in ("read_bytes", "read") for a in call.args for c in _calls(a))


def _scratch_calls(tree: ast.Module) -> set[ast.Call]:
    """The calls inside the `with` of a temporary folder: what they write there is thrown away."""
    blocks = [n for n in ast.walk(tree) if isinstance(n, ast.With)]
    return {c for block in blocks if any(_name(c.func) in SCRATCH for item in block.items for c in _calls(item))
            for part in (*block.items, *block.body) for c in _calls(part)}


def _patched(call: ast.Call) -> bool:
    if _name(call.func) == "patch" and call.args and isinstance(call.args[0], ast.Constant):
        return bool(SHARED.fullmatch(str(call.args[0].value)))
    if _name(call.func) == "object" and len(call.args) > 1 and isinstance(call.args[1], ast.Constant):
        return bool(SHARED.fullmatch(f"{ast.unparse(call.args[0]).rsplit('.', 1)[-1]}.{call.args[1].value}"))
    return False


def _plain_git(call: ast.Call) -> bool:
    if not (_in_subprocess(call.func) and call.args and isinstance(call.args[0], ast.List)):
        return False
    first = call.args[0].elts[0] if call.args[0].elts else None
    return isinstance(first, ast.Constant) and first.value == "git" and not {k.arg for k in call.keywords} & {"env", None}


def broken(tree: ast.Module, path: str) -> Iterator[tuple[int, str]]:
    shipped, scratch = path.startswith(SHIPPED), _scratch_calls(tree)
    in_source, in_tests = path.startswith(SOURCE), "/tests/" in path or Path(path).name.startswith("test_")
    for node in ast.walk(tree):
        if isinstance(node, ast.While):
            sleeps = [c for c in _calls(node) if _name(c.func) == "sleep"]
            if shipped and sleeps and not DEADLINE.search(ast.unparse(node)):
                yield node.lineno, "unbounded-poll"
        elif isinstance(node, ast.Try) and _misses_decode_errors(node):
            yield node.handlers[0].lineno, "undecodable"
        elif isinstance(node, ast.Call):
            if shipped and _unbounded(node):
                yield node.lineno, "unbounded-wait"
            if in_source and node not in scratch and _writes(node):
                yield node.lineno, "raw-write"
            if in_tests and _patched(node):
                yield node.lineno, "patched-process"
            if shipped and _plain_git(node):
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


def main() -> int:
    findings = [f for path in tracked() for f in check((ROOT / path).read_text(encoding="utf-8"), path)]
    print("\n".join(map(str, findings)) or "trazo rules: clean")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
