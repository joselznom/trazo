"""Run a journey file against a run's preview in headless Chrome, with evidence."""

from __future__ import annotations

import argparse
import base64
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
from typing import TYPE_CHECKING

from runs import get, load, trazo

if TYPE_CHECKING:
    from trazo.browser import Chrome

MODIFIERS = {"alt": 1, "ctrl": 2, "meta": 4, "shift": 8}
KEYS = {"Enter": 13, "Escape": 27, "Tab": 9, "Backspace": 8, "Delete": 46, "ArrowDown": 40, "ArrowUp": 38,
        "ArrowLeft": 37, "ArrowRight": 39}


class CheckFailed(AssertionError):
    pass


def check(condition: object, message: str) -> None:
    if not condition:
        raise CheckFailed(message)


class Run:
    """The instance under test: its paper, its server and where evidence goes."""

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
        """`git diff` of the paper since it was created, also saved as evidence/paper.diff."""
        text = subprocess.run(["git", "-C", str(self.paper), "diff"], capture_output=True, text=True,
                              check=True).stdout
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
    """One headless Chrome tab at 1280x800 on the run's preview."""

    def __init__(self, chrome: Chrome, session: str, run: Run, record: bool) -> None:
        self.chrome, self.session, self.run = chrome, session, run
        self.shots = 0
        self.frames: list[tuple[float, Path]] = []
        self.frame_dir = run.evidence / "frames" if record else None
        if self.frame_dir:
            self.frame_dir.mkdir(exist_ok=True)
        self.call("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 800, "deviceScaleFactor": 1,
                                                         "mobile": False})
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
        """Open a path of the preview and wait until it loaded and `ready` holds (default: the preview's shell;
        pass the editor's own condition for /diagrams or /tables)."""
        url = self.run.url.rstrip("/") + "/" + path.lstrip("/")
        self.run.note(f"goto {url}")
        self.call("Page.navigate", {"url": url})
        self.wait_for(f"document.readyState === 'complete' && ({ready})")

    def wait_for(self, expression: str, timeout: float = 30) -> None:
        deadline, last = time.monotonic() + timeout, ""
        while time.monotonic() < deadline:
            try:
                if self.eval(f"Boolean({expression})"):
                    self.frame()
                    return
            except Exception as exc:  # a page mid-navigation answers with errors: not yet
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
        """A real mouse click on the first visible match (whose text or aria-label is `text`),
        once it has stood still for 0.3 s: the preview moves things after it loads."""
        point, still = self.locate(selector, text), time.monotonic()
        while time.monotonic() - still < 0.3:
            time.sleep(0.05)
            moved = self.locate(selector, text)
            if moved != point:
                point, still = moved, time.monotonic()
        self.run.note(f"click {selector} {text or ''}".rstrip())
        self.press(*point)

    def press(self, x: float, y: float) -> None:
        self.mouse("mouseMoved", x, y, buttons=0)
        self.mouse("mousePressed", x, y)
        self.mouse("mouseReleased", x, y, buttons=0)
        self.frame()

    def select_text(self, selector: str, text: str) -> None:
        """Drag the mouse across `text` inside the first element matching `selector`, as a reader selects."""
        ends = self.text_ends(selector, text)
        self.run.note(f"select {text!r} in {selector}")
        self.mouse("mouseMoved", ends[0], ends[1], buttons=0)
        self.mouse("mousePressed", ends[0], ends[1])
        for step in range(1, 6):
            self.mouse("mouseMoved", ends[0] + (ends[2] - ends[0]) * step / 5, ends[1] + (ends[3] - ends[1]) * step / 5)
        self.mouse("mouseReleased", ends[2], ends[3], buttons=0)
        self.frame()

    def click_after(self, selector: str, text: str) -> None:
        """Click on the last character of `text`, which puts the caret right after it."""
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
        """Press a key: key('Enter'), key('s', 'meta') for Cmd+S."""
        mask = sum(MODIFIERS[m] for m in modifiers)
        code = KEYS.get(key, ord(key.upper()) if len(key) == 1 else 0)
        self.run.note(f"key {'+'.join([*modifiers, key])}")
        base = {"key": key, "windowsVirtualKeyCode": code, "modifiers": mask,
                "code": f"Key{key.upper()}" if len(key) == 1 else key}
        self.call("Input.dispatchKeyEvent", {"type": "keyDown", **base})
        self.call("Input.dispatchKeyEvent", {"type": "keyUp", **base})
        self.frame()

    def shot(self, name: str, selector: str | None = None) -> Path:
        """A PNG of the viewport, or of one element, in evidence/NN-name.png."""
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
                               "-vf", "fps=10,format=yuv420p", str(target)], capture_output=True, text=True)
        if done.returncode:
            self.run.note(f"ffmpeg failed, frames kept: {done.stderr.strip()[:300]}")
            return None
        shutil.rmtree(self.frame_dir)
        self.run.note(f"video {target.name}")
        return target


def drive(args: argparse.Namespace) -> None:
    folder, record = load(args.run)
    journey = Path(args.journey).resolve()
    stamp = datetime.now(UTC).strftime("%H%M%SZ")
    evidence = folder / "evidence" / f"{journey.stem}-{stamp}"
    evidence.mkdir(parents=True)
    shutil.copy2(journey, evidence / journey.name)
    run = Run(record, evidence)
    os.environ["TRAZO_ROOT"] = record["paper"]  # the paper's Chrome settings, as the preview uses
    from trazo.browser import Chrome
    outcome = "PASS"
    with Chrome() as chrome, chrome.target() as session:
        page = Page(chrome, session, run, args.record)
        run.note(f"journey {journey.name} on run {record['id']} ({record['url']})")
        try:
            exec(compile(journey.read_text(), str(journey), "exec"),
                 {"page": page, "run": run, "check": check, "__name__": "__journey__"})
        except Exception as exc:
            outcome = f"FAIL: {exc}"
            run.log.write(traceback.format_exc())
            try:
                page.shot("failure")
            except Exception as shot_error:
                run.note(f"no failure screenshot: {shot_error}")
        try:
            errors = page.errors()
        except Exception:
            errors = ["(page unreachable)"]
        if errors:
            run.note(f"page errors: {errors}")
            (evidence / "page-errors.json").write_text(json.dumps(errors, indent=2))
        page.video(journey.stem)
    run.note(outcome)
    print(f"evidence: {evidence}")
    sys.exit(0 if outcome == "PASS" else 1)


