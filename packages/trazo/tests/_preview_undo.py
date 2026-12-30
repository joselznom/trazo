"""What the tests of Cmd+Z while writing share: real keys, and saves whose answers wait."""

import threading
from contextlib import contextmanager
from unittest.mock import patch

from _preview_writing import META, WritingCase

from trazo import preview

SHIFT = 8  # modifier bit of Input.dispatchKeyEvent
TEXT = "One sentence. Two sentences here.\n\nNext paragraph.\n"
PARAGRAPHS = "[...document.querySelectorAll('.pv-page p.pv-can-write')].map(p => p.textContent.replace(/¶\\d+/, '').trim())"
BOLD = "[...document.querySelectorAll('.pv-page p strong')].map(e => e.textContent)"


class UndoCase(WritingCase):
    def undo(self):
        self.chord("z", 90, command="undo")

    def redo(self):
        self.chord("z", 90, META | SHIFT, command="redo")

    def enter(self):
        self.key("Enter", 13, text="\r")

    def settled(self):
        self.wait_for("!saves && document.querySelector('.pv-save-state').textContent !== 'Saving…'")

    def saved_now(self):
        self.wait_for("document.querySelector('.pv-save-state').textContent === 'Saved' && !saves")

    @contextmanager
    def held(self, route):
        """The answers of `route` (a function of trazo.preview) wait until the block ends."""
        gate, real = threading.Event(), getattr(preview, route)
        def later(request):
            gate.wait(10)
            return real(request)
        with patch.object(preview, route, later):
            try:
                yield
            finally:
                gate.set()
                self.settled()

    def paragraphs(self):
        return self.evaluate(PARAGRAPHS)
