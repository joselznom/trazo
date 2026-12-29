---
name: comments
description: "Answer review comments left in trazo's live preview, diagram editor, table editor or ChatGPT Annotate: \"answer my comments\", \"resuelve mis comentarios\". Not for journal peer-reviewer replies (reviewer-response) or Word files (import-word-edits)."
---

# Preview review comments

```bash
.trazo/trazo review comments                  # open ones (--all: every state)
.trazo/trazo review resolve SCOPE:ID "reply"  # SCOPE: document, diagram or table
```

Edit the source, then `resolve` each comment with a short reply saying what
changed. The author closes comments; delete them only when asked.

## ChatGPT browser comments (Annotate)

These arrive in the user's message under `# Browser comments:`. Map each to
its source, and report per comment what changed; there is nothing to resolve
in trazo.

- `Page URL`: `/NAME.html` is `[documents.NAME] path` or the matching
  `[paths]` folder in `trazo.toml`; `/diagrams` is `figures/diagrams/`,
  `/tables` is `tables/specs/`.
- `Target selector`: heading id, or `#fig\:NAME` / `#tbl\:NAME` for
  `{#fig:NAME}` / `{#tbl:NAME}`.
- `Nearby text` or `Selected text`: search the source for its words, never
  for rendered numbers or citations.
