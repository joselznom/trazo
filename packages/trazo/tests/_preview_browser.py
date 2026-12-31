"""Shared setup for the viewer regressions in Chrome, against the real preview HTTP handler.

Each test_preview_browser_* module holds the tests of one feature in a subclass of
PreviewBrowserTestCase.
"""

import json
import sys
import tempfile
import threading
import time
import traceback
import unittest
from pathlib import Path
from unittest.mock import patch

import _browser_trace as trace
import _support  # noqa: F401  (sets TRAZO_ROOT before trazo loads)

from trazo import diagram, preview
from trazo.browser import BrowserError


@unittest.skipUnless(diagram.CHROME and Path(diagram.CHROME).exists(), "needs Chrome")
class PreviewBrowserTestCase(unittest.TestCase):
    @classmethod
    def _start_chrome(cls):
        cls.chrome = diagram.Chrome()
        # 6 of the 9 Windows label timeouts were in the first two tests of a class, the
        # first pages this Chrome opens: record each page's place in its Chrome's life.
        cls.chrome_started, cls.pages = trace.record(event="chrome", cls=cls.__name__)["t"], 0

    @classmethod
    def _restart_chrome(cls):
        cls.chrome.discard()
        cls._start_chrome()

    @classmethod
    def setUpClass(cls):
        cls._start_chrome()
        cls.addClassCleanup(lambda: cls.chrome.close())

    def setUp(self):
        self.trace_start = trace.record(event="test", id=self.id().split(".", 1)[-1])["t"]
        folder = tempfile.TemporaryDirectory(prefix="trazo-viewer-")
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name, value in {
            "OUT_DIR": root,
            "COMMENTS_PATH": root / "comments.json",
            "HISTORY_PATH": root / "history.json",
            "EDITS_PATH": root / "edits.json",
            "STATE": {name: dict(state) for name, state in preview.STATE.items()},
            # No watcher runs here: a test that builds a save sets `synced` as it would.
            "WATCHER": {"synced": 0.0, "written": 0.0, "rebuild": set(), "outputs": []},
        }.items():
            patcher = patch.object(preview, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name in preview.DOCS:
            body = '''<section class="level1" id="intro"><h1>Introduction</h1>
<p>A <em>word</em>, H<sub>2</sub>O.</p><p>Another paragraph.</p>
<figure id="fig:external"><img src="figures/output/diagrams/ordinary.png">
<figcaption>Figure 1. External image.</figcaption></figure>
<figure id="fig:diagram"><img src="figures/output/diagrams/example.png">
<figcaption>Figure 2. Diagram caption.</figcaption></figure></section>'''
            config = {"PREVIEW_DOC": name, "PREVIEW_TITLES": preview.PROJECT.titles,
                      "PREVIEW_NUMBER_PREFIXES": preview.PROJECT.number_prefixes,
                      "PREVIEW_FILES": [],
                      "PREVIEW_DIAGRAMS": {"sources": {"figures/output/diagrams/example.png": "example"}}}
            script = "".join(f"window.{key} = {json.dumps(value)};" for key, value in config.items())
            (root / f"{name}.html").write_text(
                '<!doctype html><html><head><meta charset="utf-8">'
                '<link rel="stylesheet" href="/__assets/preview/preview.css"></head><body>'
                + body + f"<script>{script}</script>"
                '<script src="/__assets/preview/preview-model.js"></script>'
                + "".join(f'<script src="/__assets/preview/{script}"></script>' for script in preview.VIEWER_SCRIPTS)
                + '</body></html>',
                encoding="utf-8")
        server = self.server = trace.TracedServer(("127.0.0.1", 0), trace.TracedHandler)
        server.daemon_threads = False  # server_close waits for the requests in flight
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}/manuscript.html"
        self.context = None
        self.addCleanup(self.close_page)
        if self.chrome.proc.poll() is not None:
            type(self)._restart_chrome()
        try:
            self._open_tab()
        except BrowserError:
            self.context = None
            type(self)._restart_chrome()
            self._open_tab()

    def _open_tab(self):
        context = self.chrome.call("Target.createBrowserContext")["browserContextId"]
        self.context = context
        target = self.chrome.call("Target.createTarget", {"url": "about:blank", "browserContextId": context})["targetId"]
        self.session = self.chrome.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        self.resize(1280)
        # The tests expect motion; a Mac with Reduce Motion on (GitHub's macOS runners) turns off view
        # transitions and smooth scrolling. Tests of reduced motion emulate it themselves.
        self.chrome.call("Emulation.setEmulatedMedia", {"features": [
            {"name": "prefers-reduced-motion", "value": "no-preference"}]}, self.session)
        # Chrome's pipe client discards events, so retain page errors before navigation
        # for the failure report, including errors that prevent the viewer from starting.
        self.chrome.call("Page.enable", None, self.session)
        self.chrome.call("Page.addScriptToEvaluateOnNewDocument", {"source": """
          window.__trazoTestErrors = [];
          const note = (error) => {
            window.__trazoTestErrors.push(error);
            if (error.resource || error.message?.startsWith('ResizeObserver loop')) return;
            const uncaught = JSON.parse(sessionStorage.getItem('trazoUncaught') ?? '[]');
            sessionStorage.setItem('trazoUncaught', JSON.stringify([...uncaught, error]));
          };
          addEventListener('error', e => note({
            kind: 'error', message: e.message, file: e.filename, line: e.lineno,
            stack: e.error?.stack, resource: e.target?.src || e.target?.href}), true);
          addEventListener('unhandledrejection', e => note({
            kind: 'rejection', message: String(e.reason), stack: e.reason?.stack}));
        """ + trace.PAGE_SCRIPT}, self.session)

    def evaluate(self, expression, session=None):
        reply = self.chrome.call("Runtime.evaluate", {
            "expression": expression, "awaitPromise": True, "returnByValue": True}, session or self.session)
        self.assertNotIn("exceptionDetails", reply, reply.get("exceptionDetails"))
        return reply["result"].get("value")

    def wait_for(self, expression, session=None):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            remaining = max(1, int((deadline - time.monotonic()) * 1000))
            try:
                ready = self.evaluate(f"""(async () => {{
                  const deadline = Date.now() + {remaining};
                  while (Date.now() < deadline) {{
                    if ({expression}) return true;
                    await new Promise(resolve => setTimeout(resolve, 25));
                  }}
                  return false;
                }})()""", session)
            except BrowserError as exc:
                if "navigated or closed" not in str(exc):
                    raise
                continue  # the next check belongs to the destination document
            if not ready:
                self.fail(f"{expression}\n{self.what_the_page_waits_for(session)}")
            return
        self.fail(f"{expression}\n{self.what_the_page_waits_for(session)}")

    def open(self, query=""):
        type(self).pages += 1
        trace.record(event="navigate", url=self.url + query, page_of_chrome=self.pages,
                     chrome_age=round(trace.now() - self.chrome_started, 3))
        self.chrome.call("Page.navigate", {"url": self.url + query}, self.session)
        self.wait_for("document.querySelector('.pv-bs-label')?.textContent.length > 0")
        self.wait_for("document.readyState === 'complete'")
        # On load the page restores its reading position in the first frame
        # after document.fonts.ready; wait for that frame (callbacks run in
        # order) so it cannot undo a test's own scrolling.
        self.evaluate("document.fonts.ready.then(() => new Promise(requestAnimationFrame))")

    def what_the_page_waits_for(self, session=None):
        """Capture page errors and state at a failed wait, before cleanup closes the tab."""
        try:
            page = self.evaluate("""({url: location.href, ready: document.readyState,
              shell: !!document.querySelector('.pv-build'),
              status: document.querySelector('.pv-bs-label')?.textContent,
              active: document.activeElement?.outerHTML.slice(0, 1000),
              errors: window.__trazoTestErrors ?? 'not recorded in this tab',
              finished: performance.getEntriesByType('resource').map(e => new URL(e.name).pathname)})""", session)
        except (BrowserError, AssertionError) as exc:
            page = f"unavailable: {exc}"
        try:
            traced = self.evaluate(trace.PAGE_STATE, session)
        except (BrowserError, AssertionError) as exc:
            traced = f"unavailable: {exc}"
        server_log = trace.report(self.trace_start)
        page = (f"{page}\ntraced page: {json.dumps(traced)}\nserver probe: {trace.probe(self.server.server_port)}"
                f"\nat {trace.now()} s; server log since the test started:\n{server_log}")
        frames = sys._current_frames()
        running = ["".join(traceback.format_stack(frames[t.ident])) for t in threading.enumerate()
                   if "process_request_thread" in t.name and t.ident in frames]
        return f"page: {page}\nrequests still running: {len(running)}\n" + "\n".join(running)

    def resize(self, width, height=800):
        self.chrome.call("Emulation.setDeviceMetricsOverride", {
            "width": width, "height": height, "deviceScaleFactor": 1, "mobile": False}, self.session)

    def fail_fetches(self, *paths):
        """In pages opened next, fetches to these paths fail like a reset
        connection until the test sets window.serverUp; window.failed counts them."""
        self.chrome.call("Page.addScriptToEvaluateOnNewDocument", {"source": f"""
          window.failed = 0;
          (() => {{
            const fetch = window.fetch;
            window.fetch = (url, options) => {{
              if (window.serverUp || !{json.dumps(paths)}.some(p => String(url).startsWith(p)))
                return fetch(url, options);
              window.failed += 1;
              return Promise.reject(new TypeError('Failed to fetch'));
            }};
          }})();"""}, self.session)

    def new_build(self, old, new, doc="manuscript"):
        """Change the text of the page served for `doc` and raise its version, as a build does; returns the version."""
        page = preview.OUT_DIR / f"{doc}.html"
        page.write_text(page.read_text().replace(old, new))
        with preview.LOCK:
            preview.STATE[doc]["version"] += 1
            return preview.STATE[doc]["version"]

    def select_second_paragraph(self):
        # A scroll the test just made fires its event on the next frame, and that hides the
        # selection button; let it fire first.
        self.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        self.evaluate('''(() => {
          const p = document.querySelector('[data-label="Introduction ¶2"]');
          const range = document.createRange(); range.selectNodeContents(p);
          const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range);
          p.dispatchEvent(new MouseEvent('mouseup', {bubbles:true}));
        })()''')
        self.wait_for("document.querySelector('.pv-fab').hidden === false")

    def submit_comment(self, text):
        """Type the comment in the open editor and send it with Cmd+Enter."""
        self.evaluate(f"""(() => {{
          const area = document.querySelector('.pv-editor textarea');
          area.value = {json.dumps(text)};
          area.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter', metaKey: true, bubbles: true}}));
        }})()""")

    def comment_on_text(self, quote, comment, para="Introduction ¶2", doc="manuscript", **fields):
        """Save a comment on `quote`, without the page; returns its id."""
        return preview.change_comments({"op": "add", "doc": doc, "para": para, "section": "Introduction",
                                        "quote": quote, "comment": comment, **fields})["comments"][-1]["id"]

    def mouse(self, kind, x, y):
        self.chrome.call("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y,
            "button": "left", "buttons": 0 if kind == "mouseReleased" else 1,
            "clickCount": 1}, self.session)

    def click_at(self, x, y):
        self.mouse("mousePressed", x, y)
        self.mouse("mouseReleased", x, y)

    def mouse_double_click(self, x, y):
        for count in (1, 2):
            for kind in ("mousePressed", "mouseReleased"):
                self.chrome.call("Input.dispatchMouseEvent", {
                    "type": kind, "x": x, "y": y, "button": "left", "clickCount": count,
                    "buttons": 0 if kind == "mouseReleased" else 1}, self.session)

    def double_click(self, selector, text):
        """A real double click on the element with this text: the first click may redraw it."""
        self.mouse_double_click(*self.evaluate(f"""(() => {{
          const el = Array.from(document.querySelectorAll({json.dumps(selector)})).find(x => x.textContent.trim() === {json.dumps(text)});
          const box = el.getBoundingClientRect();
          return [box.left + box.width / 2, box.top + box.height / 2];
        }})()"""))

    def click_text(self, selector):
        self.evaluate("Promise.all(document.getAnimations().filter(a => a.effect.getComputedTiming().iterations !== Infinity).map(a => a.finished.catch(() => {})))")
        # A layout change (a sidebar toggled, say) refits the page from a
        # ResizeObserver in the next frame; measure after it, not before.
        self.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        point = self.evaluate(f"""(() => {{
          const range = document.createRange();
          range.selectNodeContents(document.querySelector({json.dumps(selector)}));
          const rect = range.getClientRects()[0];
          return [rect.left + rect.width / 2, rect.top + rect.height / 2];
        }})()""")
        self.click_at(*point)

    def close_page(self):
        context, self.context = self.context, None
        if context:
            try:
                self.chrome.call("Target.disposeBrowserContext", {"browserContextId": context})
            except BrowserError:
                type(self)._restart_chrome()

    expected_page_error = None

    def assert_no_uncaught_errors(self):
        try:
            errors = self.evaluate("location.protocol === 'http:' ? sessionStorage.getItem('trazoUncaught') : null")
        except BrowserError as exc:
            if "navigated or closed" not in str(exc):
                raise
            return
        unexpected = [error for error in json.loads(errors or "[]")
                      if self.expected_page_error is None or self.expected_page_error not in error["message"]]
        self.assertEqual(unexpected, [], "the page raised errors no script handled")

    def tearDown(self):
        try:
            if self.context:
                self.assert_no_uncaught_errors()
        finally:  # before the cleanups delete files: Windows refuses to delete one a request is reading
            self.close_page()
            self.server.shutdown()
            self.server.server_close()

    def keep_files(self, *paths):
        """Restore these files (or remove them) after the test."""
        for path in paths:
            data = path.read_bytes() if path.exists() else None
            self.addCleanup(lambda p=path, d=data: p.write_bytes(d) if d is not None else p.unlink(missing_ok=True))

    def table_settled(self):
        """The table's comments came and redrew it: a click in that redraw would be lost."""
        self.wait_for("document.readyState === 'complete' && performance.getEntriesByType('resource')"
                      ".some(e => e.name.includes('/__review?scope=table'))")
        self.evaluate("new Promise(resolve => setTimeout(resolve, 100))")

    def open_table(self):
        self.chrome.call("Page.navigate", {"url": self.url.replace("/manuscript.html", "/tables#results")},
                         self.session)
        self.wait_for("document.querySelector('thead th[data-id=\"method\"]')")
        self.table_settled()

    def edit_header(self, text):
        """Type the header of the open table's Method column in its panel."""
        self.evaluate(f"""(() => {{
          document.querySelector('thead th[data-id="method"]').click();
          const field = document.querySelector('input[aria-label="Header"]');
          field.value = {json.dumps(text)};
          field.dispatchEvent(new Event('input', {{bubbles: true}}));
          field.blur();
        }})()""")

    def type_enter(self, text):
        """Type in the field open on a cell of the table, and press Enter."""
        self.evaluate(f"""(() => {{
          const input = document.querySelector('.te-cellin');
          input.value = {json.dumps(text)};
          input.dispatchEvent(new KeyboardEvent('keydown', {{key: 'Enter', bubbles: true}}));
        }})()""")

    def paste(self, text, html=None, target="document.activeElement"):
        set_html = "" if html is None else f"data.setData('text/html', {json.dumps(html)});"
        self.evaluate(f"""(() => {{
          const data = new DataTransfer();
          data.setData('text/plain', {json.dumps(text)});
          {set_html}
          {target}.dispatchEvent(new ClipboardEvent('paste', {{clipboardData: data, bubbles: true, cancelable: true}}));
        }})()""")

    def key(self, key, code, **event):
        for kind in ("keyDown", "keyUp"):
            self.chrome.call("Input.dispatchKeyEvent", {"type": kind, "key": key, "code": key,
                                                        "windowsVirtualKeyCode": code, **event}, self.session)
