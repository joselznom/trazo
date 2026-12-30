"""Drive the real `claude` CLI in a sandbox: install the plugin from a folder
marketplace, and run headless sessions that return a Session, which holds a Trace.

    claude = Claude(sb)                        # Skip when claude or its login is missing
    claude.install_from(sb.plugin(folder))     # claude.installed()
    run = claude.run_session("Say ok.", model="haiku")   # run.trace, run.init, run.hook_responses...

Credentials: a temporary CLAUDE_CONFIG_DIR has no login, so the OAuth access
token of the real one is read from the macOS keychain into
CLAUDE_CODE_OAUTH_TOKEN of the child only. It is never printed, logged or
written: Sandbox.run redacts it from what it records and returns, and files
the session wrote are scrubbed of it."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from .. import guard
from ..evidence import redact
from ..registry import Skip
from ..sandbox import Sandbox
from . import claude_events
from .claude_events import Session
from .trace import SessionFailed

BUILTIN_MARKETPLACE = "anthropic-plugin-directory"
PLUGIN = "trazo@trazo"
TOKEN_MARGIN_S = 600  # a token that expires sooner may lapse mid-run; it cannot be refreshed here


def real_config_dir(environ: Mapping[str, str] | None = None) -> Path:
    """The config dir of the account running the harness: $CLAUDE_CONFIG_DIR of this process, else ~/.claude."""
    value = (os.environ if environ is None else environ).get("CLAUDE_CONFIG_DIR")
    return Path(value).expanduser() if value else guard.real_home() / ".claude"


def keychain_services(config_dir: Path, custom: bool) -> list[str]:
    """Keychain items that hold the login: `Claude Code-credentials-<first 8 hex of sha256(dir)>`;
    with the default dir Claude Code also uses the bare `Claude Code-credentials`."""
    suffixed = f"Claude Code-credentials-{hashlib.sha256(str(config_dir).encode()).hexdigest()[:8]}"
    return [suffixed] if custom else [suffixed, "Claude Code-credentials"]


SECURITY = "/usr/bin/security"
CREDENTIAL_ITEM = "Claude Code-credentials"


def keychain_read_argv(service: str) -> list[str]:
    """The one keychain command the harness may run: a read of a Claude Code credentials item.
    The keychain is read-only for the harness (writing, deleting, unlocking or resetting one
    loses the owner's passwords), so anything else is refused here, before a process starts."""
    if service != CREDENTIAL_ITEM and not service.startswith(f"{CREDENTIAL_ITEM}-"):
        raise ValueError(f"refusing a keychain lookup of {service!r}: only '{CREDENTIAL_ITEM}[-<hash>]' may be read")
    return [SECURITY, "find-generic-password", "-s", service, "-w"]


def read_token(environ: Mapping[str, str] | None = None) -> str:
    """The OAuth access token, or Skip. Runs `security` directly: Sandbox.run would put its output in the evidence."""
    environ = os.environ if environ is None else environ
    custom = bool(environ.get("CLAUDE_CONFIG_DIR"))
    for service in keychain_services(real_config_dir(environ), custom):
        done = subprocess.run(keychain_read_argv(service), capture_output=True, text=True, timeout=30)
        if done.returncode:
            continue
        try:
            oauth = json.loads(done.stdout)["claudeAiOauth"]
            token, expires = oauth["accessToken"], oauth.get("expiresAt")
        except (ValueError, KeyError, TypeError):
            continue
        if isinstance(expires, (int, float)) and expires / 1000 < time.time() + TOKEN_MARGIN_S:
            raise Skip("the Claude login in the keychain has expired or is about to: use `claude` once to renew it")
        return token
    raise Skip("no Claude login in the keychain (item 'Claude Code-credentials-...'): run `claude` and log in once")


class Claude:
    """The claude CLI over one sandbox. Construction checks that the CLI is there, that a login can be
    used, and that the sandbox's config knows only the built-in marketplace."""

    def __init__(self, sb: Sandbox) -> None:
        self.sb = sb
        self.binary = shutil.which("claude")
        if self.binary is None:
            raise Skip("the claude CLI is not on PATH")
        self.token = read_token()
        self.env = sb.env({"CLAUDE_CODE_OAUTH_TOKEN": self.token})
        names = self.marketplaces()
        if names != [BUILTIN_MARKETPLACE]:
            raise AssertionError(f"the sandbox's claude is not isolated: marketplaces {names}, "
                                 f"expected only {BUILTIN_MARKETPLACE}")

    # --- running ---------------------------------------------------------------

    def redact(self, text: str) -> str:
        return redact(text, [self.token])

    def run(self, argv: Sequence[str | Path], cwd: Path | None = None, timeout: float = 120,
            check: bool = True) -> subprocess.CompletedProcess:
        """Sandbox.run for claude, with the login in its environment and nothing on stdin."""
        return self.sb.run([self.binary, *argv], env=self.env, cwd=cwd, timeout=timeout, input="", check=check,
                           secrets=[self.token])

    # --- marketplace and plugin --------------------------------------------------

    def marketplaces(self) -> list[str]:
        out = self.run(["plugin", "marketplace", "list"]).stdout
        return [line.split("❯", 1)[1].strip() for line in out.splitlines() if "❯" in line]

    def install_from(self, folder: Path) -> dict:
        """Add `folder` as the marketplace and install trazo from it; the plugin list entry."""
        self.run(["plugin", "marketplace", "add", folder])
        self.run(["plugin", "install", PLUGIN])
        return self.installed() or {}

    def installed(self) -> dict | None:
        plugins = json.loads(self.run(["plugin", "list", "--json"]).stdout)
        return next((p for p in plugins if p.get("id") == PLUGIN), None)

    # --- sessions -----------------------------------------------------------------

    def run_session(self, prompt: str, *, cwd: Path | None = None, model: str = "haiku",
                    max_turns: int = 4, allowed_tools: Sequence[str] = (), timeout: float = 240,
                    resume: str | None = None, tag: str = "session") -> Session:
        """One `claude -p` run with what the config has installed. Without `allowed_tools` every tool call
        is denied in -p mode. A run that outlives `timeout` raises subprocess.TimeoutExpired,
        and one that ends with an error raises SessionFailed."""
        logs = self.sb.root / "logs"
        logs.mkdir(exist_ok=True)
        stamp = f"{tag}-{len(list(logs.iterdir()))}"
        raw, debug = logs / f"{stamp}.jsonl", logs / f"{stamp}.debug.log"
        argv = ["-p", prompt, "--output-format", "stream-json", "--verbose", "--include-hook-events",
                "--debug-file", debug, "--model", model, "--max-turns", str(max_turns)]
        if resume:
            argv += ["--resume", resume]
        if allowed_tools:
            argv += ["--allowedTools", *allowed_tools]  # variadic: last
        started = time.monotonic()
        try:
            done = self.run(argv, cwd=cwd, timeout=timeout, check=False)
        finally:  # a timeout too: the log may be kept as evidence
            log = debug.read_text(encoding="utf-8", errors="replace") if debug.exists() else ""
            if self.token in log:  # not expected; never leave it in a file that may be kept as evidence
                debug.write_text(self.redact(log), encoding="utf-8")
                log = self.redact(log)
        seconds = time.monotonic() - started
        raw.write_text(done.stdout, encoding="utf-8")
        session = claude_events.build_session(claude_events.parse_lines(done.stdout), raw, seconds)
        session.connect_ms = claude_events.connect_ms(log)
        result = session.result
        if result.get("is_error") or (done.returncode and not result):
            reason = (result.get("result") or "\n".join(result.get("errors", [])) or result.get("subtype")
                      or f"exit {done.returncode} without a result\n{done.stderr[-500:]}")
            raise SessionFailed(f"claude session failed: {reason}\nlog: {raw}")
        return session
