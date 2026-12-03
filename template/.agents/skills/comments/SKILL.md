---
name: comments
description: "Answer review comments left in trazo's live preview, diagram editor, table editor or ChatGPT Annotate: \"answer my comments\", \"resuelve mis comentarios\". Not for journal peer-reviewer replies (reviewer-response) or Word files (import-word-edits)."
---

# Preview Review Comments

Comments live in the workspace's scoped review files (git-ignored) with
states `open` (author), `review` (agent answered) and `done` (author only).

```bash
scripts/trazo review comments                  # open ones (--all: every state)
scripts/trazo review resolve SCOPE:ID "reply"  # SCOPE: document, diagram or table
```

- Re-read every target file before editing: the author may have edited it
  in the preview, caption editor or table editor.
- Edit the Markdown source (for tables, `scripts/trazo table patch` via
  `paper-table-generation`), then `resolve` each comment with a short reply
  saying what changed.
- The author sees your edits marked on the page and accepts or rejects them
  directly on the marks or from the Edits menu, separately from resolving
  comments.
- Undo with `scripts/trazo review undo SCOPE [NAME]`. Delete resolved
  comments only when the user asks: `scripts/trazo review delete SCOPE:ID`
  or `--resolved` (permanent; refuses `open` and `review` comments).

## ChatGPT browser comments (Annotate)

Annotate comments arrive in the user's message under `# Browser comments:`
(`## Comment N` or `## Requested annotation N` with `Page URL`,
`Target selector`, `Nearby text` or `Selected text`). Map each to source:

- `Page URL`: `/NAME.html` maps to `[documents.NAME] path` or matching
  `[paths]` folder in `trazo.toml`; `/diagrams` is `figures/diagrams/`,
  `/tables` is `tables/specs/`.
- `Target selector`: heading id, or `#fig\:NAME` / `#tbl\:NAME` for
  `{#fig:NAME}` / `{#tbl:NAME}` (cells live in the table spec, diagrams in
  their JSON).
- Search the source with distinctive words from `Nearby text` or
  `Selected text` (never rendered numbers from `{{v:key}}` or citations).

Edit the source and report per comment what changed; there is nothing to
resolve in trazo.
