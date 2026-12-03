# Writing on the page

The author clicks into a paragraph, list item or heading and types there. Leaving it, or Cmd+Enter,
saves the changed words to the section's Markdown, and the preview rebuilds. Citations, values,
math and images stay locked chips. `docs/preview-writing.md` describes the full behavior.

## Sub-features

- `write-save` saves typed words to the Markdown on Cmd+Enter or on leaving the paragraph.
- `write-discard` drops unsaved typing with Esc.
- `write-split-join` splits a paragraph with Enter and joins with Backspace at its start.
- `write-format` applies bold, italic and underline with Cmd+B, Cmd+I, Cmd+U or the selection toolbar.
- `write-mention` inserts a reference, figure, table or value chip from the `@` menu.
- `write-undo` takes back the last save with Cmd+Z.

## How to get to it (user POV)

- Click anywhere in the text of a paragraph marked writable (`.pv-p.pv-can-write`).
- Keys while writing: Cmd+Enter saves, Esc discards, Enter splits, `@` opens the mention menu.
- Selecting text while writing shows `B`, `I` and `U` in the selection toolbar.

## Driving it with verify

Preconditions:

- A fresh example-article run. `manuscript/main/10-introduction.md` is unchanged (`run.diff()` is empty).

- **Enter the paragraph.** Run `page.click_after('p[data-label="Introduction ¶2"]', "still works.")`.
  The paragraph gets the class `pv-writing`.
- **Type and save.** Run `page.type(" Verification adds this sentence.")` and `page.key("Enter", "meta")`.
- **Markdown changed.** `run.diff()` shows one changed line in `10-introduction.md`: the sentence
  appended to `paper-generation path still works.`, with the line wrapping kept.
- **Rebuilt.** `run.status()["manuscript"]["version"]` increases. After `page.goto("/")`, the paragraph
  text includes the sentence (`page.shot("after-rebuild", PARAGRAPH)`).
- **Discard.** Click into a paragraph, type, press `page.key("Escape")`. The paragraph shows the old
  text and `run.diff()` is unchanged. Not covered by the journey.
- **Format.** While writing, `page.select_text(PARAGRAPH, "words")` and `page.key("b", "meta")`. The
  Markdown gets `**words**`. Not covered by the journey.
- **Mention.** While writing, `page.type("@")`. A menu lists references, figures, tables and values.
  Choosing one inserts a chip, and the Markdown gets its `@key` or `{{v:key}}`. Not covered by the
  journey.

## Gotchas

- `click` in the middle of a paragraph puts the caret mid-word. Use `click_after` to place it.
- `type` inserts text and fires no key events. Use `key` for Enter, Esc and shortcuts.
- The save checks that the paragraph rebuilt alone reads what is on the page. When it does not, the
  paragraph is flagged (`pv-write-failed`) and nothing is written. That is a correct refusal, not a
  driver bug.
- New headings, tables, figures and equations cannot be written on the page. They belong in the
  Source tab.
