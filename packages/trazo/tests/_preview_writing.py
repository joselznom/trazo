"""What the writing tests in Chrome share: a chapter on the real page, and real clicks and keys."""

import json
import time

import _support
from _preview_browser import PreviewBrowserTestCase

from trazo import preview

CHAPTER = "manuscript/main/02_writing.md"
META = 4  # the modifier bit of Cmd in Input.dispatchKeyEvent
TEXT = """# Writing

The quick brown fox [@smith2020] jumps over the *lazy* dog in {{v:cohort.n}} fields.

A second paragraph with plain words in it.

- A list item with words.
"""


class WritingCase(PreviewBrowserTestCase):
    def setUp(self):
        super().setUp()
        self.chapter = _support.ROOT / CHAPTER
        self.keep_files(self.chapter, preview.FILE_HISTORY_PATH, _support.ROOT / ".trazo/review/edits.json")

    def build(self, text=TEXT):
        self.chapter.write_text(text, encoding="utf-8")
        self.assertEqual(preview.render("manuscript", preview.OUT_DIR)[0], "")
        self.open()
        self.wait_for_banners()
        self.wait_for("!JSON.parse(document.querySelector('#pv-edit-ids')?.textContent || '[]').length || edits.length > 0")

    def built_again(self, text):
        """The watcher's work after a change: the page built, `synced` past the write.
        Returns the new version."""
        self.chapter.write_text(text, encoding="utf-8")
        self.assertEqual(preview.render("manuscript", preview.OUT_DIR)[0], "")
        with preview.LOCK:
            preview.STATE["manuscript"]["version"] += 1
            preview.WATCHER["synced"] = time.time()
            return preview.STATE["manuscript"]["version"]

    def shown_again(self, text):
        """built_again(), once the page has taken that build in place."""
        version = self.built_again(text)
        self.wait_for(f"loaded?.manuscript === {version}")

    def new_value(self, text):
        """The paper's one value (cohort.n, shown in the first paragraph) now reads `text`."""
        values = _support.ROOT / "data/values.json"
        self.keep_files(values)
        values.write_text(values.read_text().replace('"value": 120, "text": "120"', f'"value": {text}, "text": "{text}"'))

    def wait_for_banners(self):
        """Wait for the page's first status, which draws the banners above the page and moves its text."""
        self.wait_for("loaded !== null")

    def mark_reviewed(self):
        """Take the page's text as reviewed: later builds mark what changed since."""
        preview.edits_payload("manuscript")

    def source(self):
        return self.chapter.read_text(encoding="utf-8")

    def saved(self, text):
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved' && !saves")
        self.assertEqual(self.source(), text)

    def word_at(self, word):
        """Where a word of the page's text is on the screen."""
        return self.evaluate(f"""(() => {{
          const walker = document.createTreeWalker(document.querySelector('.pv-page'), NodeFilter.SHOW_TEXT);
          while (walker.nextNode()) {{
            const at = walker.currentNode.data.indexOf({json.dumps(word)});
            if (at < 0) continue;
            const range = document.createRange();
            range.setStart(walker.currentNode, at); range.setEnd(walker.currentNode, at + {len(word)});
            const box = range.getBoundingClientRect();
            return [box.left + box.width / 2, box.top + box.height / 2];
          }}
        }})()""")

    def select_word(self, word):
        self.mouse_double_click(*self.word_at(word))
        self.wait_for("document.querySelector('.pv-writing') && !getSelection().isCollapsed")

    def write_in(self, word):
        self.click_at(*self.word_at(word))
        self.wait_for("document.activeElement.classList.contains('pv-writing')")

    def chord(self, key, code, modifiers=META, command=None):
        """Cmd with a key; `command` is what the browser runs for it when the page lets it."""
        for kind in ("keyDown", "keyUp"):
            event = {"type": kind, "key": key, "code": f"Key{key.upper()}", "modifiers": modifiers,
                     "windowsVirtualKeyCode": code}
            if kind == "keyDown" and command:
                event["commands"] = [command]
            self.chrome.call("Input.dispatchKeyEvent", event, self.session)

    def caret_before(self, word):
        self.caret_at(word, 0)

    def caret_after(self, word):
        self.caret_at(word, len(word))

    def caret_at(self, word, offset):
        """The caret in the paragraph being written, `offset` characters after the start of `word`."""
        self.evaluate(f"""(() => {{
          const walker = document.createTreeWalker(document.querySelector('.pv-writing'), NodeFilter.SHOW_TEXT);
          while (walker.nextNode()) {{
            const at = walker.currentNode.data.indexOf({json.dumps(word)});
            if (at >= 0) {{ getSelection().collapse(walker.currentNode, at + {offset}); return; }}
          }}
        }})()""")

    def hold_saves(self):
        """The page's saves wait in `window.held` until release_saves()."""
        self.evaluate("""(() => {
          const fetch = window.fetch;
          window.held = [];
          window.fetch = (url, options) => {
            if (!String(url).includes('/__block') || window.released) return fetch(url, options);
            return new Promise((resolve) => window.held.push(() => resolve(fetch(url, options))));
          };
        })()""")

    def release_saves(self):
        self.evaluate("window.released = true; window.held.splice(0).forEach((go) => go())")

    def type(self, text):
        self.chrome.call("Input.insertText", {"text": text}, self.session)

    def leave(self):
        point = self.evaluate("""(() => {
          const box = document.querySelector('.pv-page').getBoundingClientRect();
          return [box.left + 4, Math.min(box.top + 300, innerHeight - 20)];
        })()""")  # the page's margin
        self.click_at(*point)
        self.wait_for("!document.querySelector('.pv-writing')")
