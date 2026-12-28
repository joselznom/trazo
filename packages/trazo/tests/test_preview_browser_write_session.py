"""Random writing on the page, in Chrome: whatever the order and the speed, the page shows what the
file says, and no word is lost or doubled."""

import random
import time
import unittest
from collections.abc import Callable
from typing import Any
from unittest.mock import patch

from _preview_undo import UndoCase
from _random_prose import sentence

from trazo import preview

SEEDS, LENGTH = 10, 8
ACTIONS = ("type", "type", "enter", "join", "bold", "undo", "redo", "move", "build", "theirs")
# What each paragraph says, without its number and the struck words of a pending edit.
SHOWN = """[...document.querySelectorAll('.pv-page p.pv-can-write')].map(p => {
  const copy = p.cloneNode(true);
  copy.querySelectorAll('.pv-edit-del, .pv-para').forEach(gone => gone.remove());
  return copy.textContent.replace(/\\s+/g, ' ').trim();
})"""


class WriteSessionTests(UndoCase):
    def test_a_random_session_keeps_page_and_file_together(self) -> None:
        for seed in range(SEEDS):
            with self.subTest(seed=seed):
                self.session_of(random.Random(seed))

    def session_of(self, rng: random.Random) -> None:
        self.close_page()
        self._open_tab()
        for kept in (preview.EDITS_PATH, preview.FILE_HISTORY_PATH):  # nothing of the session before
            kept.unlink(missing_ok=True)
        words = [f"start{n}" for n in range(4)]
        text = "\n\n".join(f"The {sentence(rng, word)}." for word in words) + "\n"
        text = text.replace("`code`", "code")  # a paragraph cannot start with it, so a break there is refused
        self.build(text)
        did: list[str] = []
        with patch.object(preview, "change_block", self.slowly(rng, preview.change_block)):
            self.go_to(words[0])
            for n in range(LENGTH):
                action = rng.choice(ACTIONS)
                did.append(self.act(action, rng, words, f"typed{n}"))
                if rng.random() < 0.5:
                    self.settled()
            self.settled()
            self.leave()
            self.settled()
            self.built_again(self.source())
            for n, action in enumerate(did):
                if action == "theirs":
                    self.wait_for(f"document.querySelector('.pv-page').textContent.includes('typed{n} added')")
        shown, saved = self.evaluate(SHOWN), self.source()
        for word in words:
            if word.startswith("start") or "undo" not in did:
                self.assertEqual(saved.count(word), 1, (word, did, saved))
        self.build(saved)
        self.assertEqual(self.evaluate(SHOWN), shown, did)

    def go_to(self, word: str) -> None:
        self.write_in(word)
        self.caret_after(word)

    def act(self, action: str, rng: random.Random, words: list[str], new: str) -> str:
        """One thing an author does, with real keys."""
        shown = [word for word in words if self.evaluate(f"document.querySelector('.pv-page').textContent.includes({word!r})")]
        word = rng.choice(shown)
        if action == "move":
            self.settled()
            self.go_to(word)
            return f"move {word}"
        if action == "type":
            self.wait_for("writing && !writing.joining")  # no key is taken meanwhile
            self.type(f" {new}")
            words.append(new)
        elif action == "enter":
            self.enter()
        elif action == "join":
            self.evaluate("getSelection().collapse(document.querySelector('.pv-writing'), 0)")
            self.key("Backspace", 8)
        elif action == "bold":
            self.chord("b", 66)
        elif action == "undo":
            self.undo()
        elif action == "build":
            self.settled()
            self.built_again(self.source())
        elif action == "theirs":  # another program adds a paragraph, and the watcher builds it
            self.settled()
            self.built_again(f"{self.source()}\nThe {new} added elsewhere.\n")
            words.append(new)
        else:
            self.redo()
        return action

    @staticmethod
    def slowly(rng: random.Random, real: Callable[..., Any]) -> Callable[..., Any]:
        """A save takes as long as it may on a busy machine."""
        waits = [rng.choice((0, 0.02, 0.1)) for _ in range(40)]

        def save(request: Any) -> Any:
            time.sleep(waits.pop() if waits else 0)
            return real(request)
        return save


if __name__ == "__main__":
    unittest.main()
