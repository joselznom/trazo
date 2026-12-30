"""What a journey can use: `page` (the tab, class Page), `run` (the paper, class Run) and `check(condition, message)`.

Act as an author does, with the mouse, the keyboard and the menus; read `/__status` and files only to
observe. Take a shot of the action and one of the result, check the file on disk (`run.diff()`), and
look again after a reload. The editors need their own `ready` expression in `page.goto`. `page.type`
fires no key events: use `page.key` for Enter, Esc and shortcuts. Journeys change the paper, so launch
a new one for a clean start."""

from __future__ import annotations

import argparse
import base64
import inspect
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from runs import get, load, owner_problem, paper_env, trazo

from trazo.browser import BrowserError, Chrome

MODIFIERS = {"alt": 1, "ctrl": 2, "meta": 4, "shift": 8}
KEYS = {"Enter": 13, "Escape": 27, "Tab": 9, "Backspace": 8, "Delete": 46, "ArrowDown": 40, "ArrowUp": 38,
        "ArrowLeft": 37, "ArrowRight": 39}
PUNCTUATION = {" ": ("Space", 32), "=": ("Equal", 187), "+": ("Equal", 187), "-": ("Minus", 189), "[": ("BracketLeft", 219),
               "]": ("BracketRight", 221), "'": ("Quote", 222), ";": ("Semicolon", 186), ",": ("Comma", 188),
               ".": ("Period", 190)}


class CheckFailed(AssertionError):
    pass


def check(condition: object, message: str) -> None:
    if not condition:
        raise CheckFailed(message)


def physical_key(key: str) -> tuple[str, int]:
    """The `code` and the `keyCode` of the key's event on a US keyboard."""
    if key in PUNCTUATION:
        return PUNCTUATION[key]
    if key.isdigit():
        return f"Digit{key}", ord(key)
    if len(key) == 1:
        return f"Key{key.upper()}", ord(key.upper())
    return key, KEYS.get(key, 0)


class Run:
    def __init__(self, record: dict, evidence: Path) -> None:
        self.evidence = evidence
        self.paper, self.port, self.url = Path(record["paper"]), record["port"], record["url"]
        self.log = (evidence / "journey.log").open("a", encoding="utf-8")

    def note(self, text: str) -> None:
        line = f"{datetime.now().strftime('%H:%M:%S')} {text}"
        print(line, flush=True)
        self.log.write(line + "\n")
        self.log.flush()

    def status(self) -> dict:
        return get(self.port, "/__status")

    def trazo(self, *args: str) -> subprocess.CompletedProcess[str]:
        done = trazo(*args, cwd=self.paper, log=self.evidence / "commands.log")
        self.note(f"trazo {' '.join(args)}: exit {done.returncode}")
        return done

    def read(self, relative: str) -> str:
        return (self.paper / relative).read_text(encoding="utf-8")

    def keep(self, relative: str) -> Path:
        target = self.evidence / "files" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.paper / relative, target)
        self.note(f"kept {relative}")
        return target

    def diff(self) -> str:
        text = subprocess.run(["git", "-C", str(self.paper), "diff"], capture_output=True, text=True,
                              env=paper_env(), check=True, timeout=60).stdout
        (self.evidence / "paper.diff").write_text(text, encoding="utf-8")
        self.note(f"paper.diff: {text.count(chr(10))} lines")
        return text

    def wait(self, condition: Callable[[], object], message: str, timeout: float = 30) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(0.2)
        raise CheckFailed(f"timed out after {timeout}s: {message}")


ERRORS_SCRIPT = """window.__verifyErrors = [];
addEventListener('error', e => window.__verifyErrors.push(String(e.message)));
addEventListener('unhandledrejection', e => window.__verifyErrors.push('unhandled: ' + String(e.reason)));
const __error = console.error;
console.error = (...a) => { window.__verifyErrors.push(a.map(String).join(' ')); __error(...a); };"""


class Page:
    def __init__(self, chrome: Chrome, session: str, run: Run, record: bool) -> None:
        self.chrome, self.session, self.run = chrome, session, run
        self.shots = 0
        self.earlier_errors: list[str] = []
        self.frames: list[tuple[float, Path]] = []
        self.frame_dir = run.evidence / "frames" if record else None
        if self.frame_dir:
            self.frame_dir.mkdir(exist_ok=True)
        self.call("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 800, "deviceScaleFactor": 1,
                                                         "mobile": False})
        self.call("Page.enable")
        self.call("Page.addScriptToEvaluateOnNewDocument", {"source": ERRORS_SCRIPT})

    def call(self, method: str, params: dict | None = None) -> dict:
        return self.chrome.call(method, params or {}, self.session)

    def eval(self, expression: str) -> object:
        reply = self.call("Runtime.evaluate", {"expression": expression, "awaitPromise": True, "returnByValue": True})
        if "exceptionDetails" in reply:
            details = reply["exceptionDetails"]
            raise CheckFailed(f"{expression[:100]}: {details.get('exception', {}).get('description', details)}")
        return reply["result"].get("value")

    def frame(self) -> None:
        if self.frame_dir:
            data = self.call("Page.captureScreenshot", {"format": "jpeg", "quality": 70})["data"]
            path = self.frame_dir / f"{len(self.frames):05d}.jpg"
            path.write_bytes(base64.b64decode(data))
            self.frames.append((time.monotonic(), path))

    def goto(self, path: str = "/", ready: str = "document.querySelector('.pv-app-root .pv-scroller')") -> None:
        url = self.run.url.rstrip("/") + "/" + path.lstrip("/")
        self.run.note(f"goto {url}")
        self.earlier_errors += self.errors_here()
        self.call("Page.navigate", {"url": url})
        self.wait_for(f"document.readyState === 'complete' && ({ready})")

    def wait_for(self, expression: str, timeout: float = 30) -> None:
        deadline, last = time.monotonic() + timeout, ""
        while time.monotonic() < deadline:
            try:
                if self.eval(f"Boolean({expression})"):
                    self.frame()
                    return
            except (CheckFailed, BrowserError) as exc:
                if self.chrome.proc.poll() is not None:
                    raise
                last = str(exc)
            self.frame()
            time.sleep(0.2)
        raise CheckFailed(f"timed out after {timeout}s waiting for: {expression}" + (f" ({last})" if last else ""))

    def locate(self, selector: str, text: str | None) -> list[float]:
        found = json.dumps([selector, text])
        point = self.eval(f"""(() => {{
          const [selector, text] = {found};
          const el = [...document.querySelectorAll(selector)].find(e => e.getClientRects().length &&
            (text === null || e.textContent.trim() === text || e.getAttribute('aria-label') === text));
          if (!el) return null;
          el.scrollIntoView({{block: 'nearest', inline: 'nearest'}});
          const r = el.getBoundingClientRect();
          return [r.left + r.width / 2, r.top + r.height / 2];
        }})()""")
        if not point:
            raise CheckFailed(f"no visible element: {selector} {text or ''}")
        return point

    def mouse(self, kind: str, x: float, y: float, buttons: int = 1, count: int = 1) -> None:
        self.call("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left",
                                               "buttons": buttons, "clickCount": count})

    def click(self, selector: str, text: str | None = None) -> None:
        point = self.settled(selector, text)
        self.run.note(f"click {selector} {text or ''}".rstrip())
        self.press(*point)

    def settled(self, selector: str, text: str | None, still_for: float = 0.3, timeout: float = 30) -> list[float]:
        point, still = self.locate(selector, text), time.monotonic()
        deadline = still + timeout
        while time.monotonic() - still < still_for:
            if time.monotonic() > deadline:
                raise CheckFailed(f"{selector} {text or ''} kept moving for {timeout}s")
            time.sleep(0.05)
            moved = self.locate(selector, text)
            if moved != point:
                point, still = moved, time.monotonic()
        return point

    def press(self, x: float, y: float) -> None:
        self.mouse("mouseMoved", x, y, buttons=0)
        self.mouse("mousePressed", x, y)
        self.mouse("mouseReleased", x, y, buttons=0)
        self.frame()

    def select_text(self, selector: str, text: str) -> None:
        ends = self.text_ends(selector, text)
        self.run.note(f"select {text!r} in {selector}")
        self.mouse("mouseMoved", ends[0], ends[1], buttons=0)
        self.mouse("mousePressed", ends[0], ends[1])
        for step in range(1, 6):
            self.mouse("mouseMoved", ends[0] + (ends[2] - ends[0]) * step / 5, ends[1] + (ends[3] - ends[1]) * step / 5)
        self.mouse("mouseReleased", ends[2], ends[3], buttons=0)
        self.frame()

    def click_after(self, selector: str, text: str) -> None:
        ends = self.text_ends(selector, text)
        self.run.note(f"click after {text!r} in {selector}")
        self.press(ends[2], ends[3])

    def text_ends(self, selector: str, text: str) -> list[float]:
        found = json.dumps([selector, text])
        ends = self.eval(f"""(() => {{
          const [selector, text] = {found};
          for (const el of document.querySelectorAll(selector)) {{
            const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
            for (let node; (node = walker.nextNode());) {{
              const at = node.data.indexOf(text);
              if (at < 0) continue;
              el.scrollIntoView({{block: 'center'}});
              const range = document.createRange();
              range.setStart(node, at); range.setEnd(node, at + text.length);
              const rects = range.getClientRects(), a = rects[0], b = rects[rects.length - 1];
              return [a.left + 1, a.top + a.height / 2, b.right - 1, b.top + b.height / 2];
            }}
          }}
          return null;
        }})()""")
        if not ends:
            raise CheckFailed(f"text not found in {selector}: {text!r}")
        return ends

    def type(self, text: str) -> None:
        self.run.note(f"type {text!r}")
        self.call("Input.insertText", {"text": text})
        self.frame()

    def key(self, key: str, *modifiers: str) -> None:
        mask = sum(MODIFIERS[m] for m in modifiers)
        code, key_code = physical_key(key)
        self.run.note(f"key {'+'.join([*modifiers, key])}")
        base = {"key": key, "code": code, "windowsVirtualKeyCode": key_code, "modifiers": mask}
        self.call("Input.dispatchKeyEvent", {"type": "keyDown", **base})
        self.call("Input.dispatchKeyEvent", {"type": "keyUp", **base})
        self.frame()

    def shot(self, name: str, selector: str | None = None) -> Path:
        params: dict = {"format": "png"}
        if selector:
            box = self.eval(f"(() => {{ const r = document.querySelector({json.dumps(selector)})"
                            "?.getBoundingClientRect(); return r && [r.x, r.y, r.width, r.height]; })()")
            check(box, f"nothing to capture: {selector}")
            params["clip"] = {"x": box[0], "y": box[1], "width": box[2], "height": box[3], "scale": 1}
        self.shots += 1
        path = self.run.evidence / f"{self.shots:02d}-{name}.png"
        path.write_bytes(base64.b64decode(self.call("Page.captureScreenshot", params)["data"]))
        self.run.note(f"screenshot {path.name}")
        return path

    def errors(self) -> list[str]:
        return [*self.earlier_errors, *self.errors_here()]

    def errors_here(self) -> list[str]:
        return self.eval("window.__verifyErrors || []")

    def video(self, name: str) -> Path | None:
        if not self.frames or not self.frame_dir:
            return None
        listing = self.frame_dir / "frames.txt"
        lines = []
        for (at, path), following in zip(self.frames, [*self.frames[1:], (self.frames[-1][0] + 1.0, None)]):
            lines += [f"file '{path.name}'", f"duration {max(following[0] - at, 0.04):.3f}"]
        listing.write_text("\n".join([*lines, f"file '{self.frames[-1][1].name}'"]) + "\n")
        target = self.run.evidence / f"{name}.mp4"
        if not shutil.which("ffmpeg"):
            self.run.note(f"no ffmpeg: frames kept in {self.frame_dir}")
            return None
        done = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                               "-vf", "fps=10,format=yuv420p", str(target)], capture_output=True, text=True, timeout=300)
        if done.returncode:
            self.run.note(f"ffmpeg failed, frames kept: {done.stderr.strip()[:300]}")
            return None
        shutil.rmtree(self.frame_dir)
        self.run.note(f"video {target.name}")
        return target


def journey_help() -> str:
    lines = [str(__doc__)]
    for name, owner in (("page", Page), ("run", Run)):
        for method, function in inspect.getmembers(owner, inspect.isfunction):
            if not method.startswith("_"):
                signature = inspect.signature(function)
                own = [p.replace(annotation=p.empty) for key, p in signature.parameters.items() if key != "self"]
                lines.append(f"    {name}.{method}{signature.replace(parameters=own, return_annotation=signature.empty)}")
    return "\n".join(lines)


def drive(args: argparse.Namespace) -> None:
    folder, record = load(args.run)
    try:
        problem = owner_problem(record, get(record["port"], "/__status"))
    except OSError as exc:
        problem = f"nothing answers on port {record['port']}: {exc}"
    if problem:
        sys.exit(f"verify: {problem}; run `doctor --run {record['id']}`")
    journey = Path(args.journey).resolve()
    stamp = datetime.now(UTC).strftime("%H%M%SZ") + f"-{os.getpid()}"
    evidence = folder / "evidence" / f"{journey.stem}-{stamp}"
    evidence.mkdir(parents=True)
    shutil.copy2(journey, evidence / journey.name)
    run = Run(record, evidence)
    outcome = "PASS"
    with Chrome() as chrome, chrome.target() as session:
        page = Page(chrome, session, run, args.record)
        run.note(f"journey {journey.name} on run {record['id']} ({record['url']})")
        try:
            exec(compile(journey.read_text(), str(journey), "exec"),
                 {"page": page, "run": run, "check": check, "__name__": "__journey__"})
        except Exception as exc:  # noqa: BLE001
            outcome = f"FAIL: {exc}"
            run.log.write(traceback.format_exc())
            try:
                page.shot("failure")
            except Exception as shot_error:  # noqa: BLE001
                run.note(f"no failure screenshot: {shot_error}")
        try:
            errors = page.errors()
        except Exception as exc:  # noqa: BLE001
            errors = [f"(page unreachable: {exc})"]
        if errors:
            run.note(f"page errors: {errors}")
            (evidence / "page-errors.json").write_text(json.dumps(errors, indent=2))
        page.video(journey.stem)
    run.note(outcome)
    print(f"evidence: {evidence}")
    sys.exit(0 if outcome == "PASS" else 1)
