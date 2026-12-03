# Review comments

The author selects text in the preview and leaves a comment for the agent. The agent answers it
from the CLI, the comment shows "To check" with the reply, and the author resolves it, replies to
reopen it, or undoes the change. Comments live in `.trazo/review/comments.json` and survive reloads.

## Sub-features

- `comment-add` adds a comment on selected text, with the quote and paragraph.
- `comment-cancel` closes the composer without storing anything.
- `comment-agent-reply` shows the agent's `trazo preview resolve` reply on the card as "To check".
- `comment-resolve` moves a comment to Resolved from its card.
- `comment-reply` sends a follow-up and reopens the comment for the agent.
- `comment-undo` takes back the last comment change from the toast or with Cmd+Z.
- `highlight` leaves a reading mark that is not a comment and that the agent's list leaves out.
- `comment-step` moves between open comments with `j` / `k` or the arrow buttons.

## How to get to it (user POV)

- Select text in a paragraph, then choose **Comment** in the toolbar that appears under it.
- In the composer, Cmd+Enter saves and Esc cancels.
- The **Comments** tab of the right sidebar, with the **Active** and **Resolved** filters.
- The agent side: `.trazo/trazo preview comments` lists, and `.trazo/trazo preview resolve ID "reply"` answers.

## Driving it with verify

Preconditions:

- A fresh example-article run, with no `.trazo/review/comments.json` yet (the journey checks it).

- **Select.** Run `page.select_text('p[data-label="Abstract ¶1"]', "minimal template for drafting academic papers")`.
  The toolbar `.pv-fab` (aria-label `Selected text`) appears with `Comment` and `Highlight`.
- **Open composer.** Run `page.click('.pv-fab button[data-select="comment"]')`. The dialog
  `.pv-editor` (aria-label `Add comment`) shows `Abstract ¶1` and the quote.
- **Write and save.** Run `page.click(".pv-editor textarea")`, `page.type(NOTE)` and
  `page.click('.pv-editor button[data-op="save"]')` (or `page.key("Enter", "meta")`). A `.pv-card.open`
  holds the note, the quote is painted (`CSS.highlights.get('pv-open')` or `pv-open-sel` is non-empty)
  and a toast says `Comment added` with `Undo`.
- **Stored.** `.trazo/review/comments.json` has one entry with `quote`, `para: "Abstract ¶1"`,
  `status: "open"`; `run.trazo("preview", "comments")` prints the note.
- **Agent reply.** Run `run.trazo("preview", "resolve", ID, "reply")`. Without a reload, the card
  becomes `.pv-card.review` with the reply under `Claude` and the label `To check`.
- **Resolve.** Run `page.click('.pv-card.review button[data-op="resolve"]')`. The stored status becomes
  `done` and no `.pv-card.review` remains.
- **Second view.** `page.goto("/")`, then `page.click('.pv-cfilter button[data-filter="resolved"]')`.
  A `.pv-card.done` shows the note.
- **Cancel.** In the composer, `page.click('.pv-editor button[data-op="cancel"]')` or `page.key("Escape")`.
  The composer hides and `comments.json` is unchanged. Not covered by the journey.
- **Reply.** On a `review` card, `page.click('.pv-card.review button[data-op="reply"]')`, type, then
  `button[data-op="save-edit"]` (labelled `Send`). The status goes back to `open`. Not covered by the
  journey.
- **Highlight.** Select text, then `page.click('.pv-fab button[data-select="highlight"]')`. A
  `pv-mark` highlight appears, and `trazo preview comments` does not list it. Not covered by the
  journey.

## Gotchas

- Resolved cards are compact: they show the note, not the quote. Assert on the note.
- The toolbar appears on mouseup over the document text only. A selection made with JavaScript and
  no mouse never opens it, so use `select_text`.
- A selection that starts on the ¶ marker or a link does not offer Comment.
- A journey that failed halfway leaves comments behind. Relaunch before you run it again: it finds
  its comment by quote.
- `trazo preview resolve` takes the comment id from `comments.json`, not the paragraph label.
