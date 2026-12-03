---
name: open
description: "Open trazo's live preview in the app's browser: \"open preview\", \"abre trazo\", \"vuelve a abrir trazo\". Not for closing it (close)."
---

# Open the trazo Preview

Use trazo's MCP `preview_start` to start or reuse the preview server. Use
the app's own browser tools (Claude's Browser pane `preview_start` /
`navigate`, or ChatGPT's `open_in_codex`) only to display the URL.

1. Locate the paper folder (the chat's folder or the named folder holding
   `trazo.toml`); ask and stop if none exists.
2. Call trazo's `setup_status` with that absolute path as `project`.
   - If trazo's `preview_start` tool is missing (stand-in server):
     `restart` means setup finished; `setup` or `update`, run `trazo:setup`.
     In both cases tell the user to start a new chat and open the preview
     there (only a new chat loads trazo's tools), then stop.
   - Otherwise, if `next` is not `"ok"`, run `trazo:update` first, then
     continue.
3. Call trazo's `preview_start` with `project`. It starts or reuses the
   running server (`reused: true`), picking a free port when 8765 is busy.
4. Open only the single returned `url` verbatim (the document, table editor
   and diagram editor all open from that page):
   - Claude app: Browser pane's `preview_start` or `navigate` with `url`
     (note the user can click the toolbar's Browser button if the pane stays
     hidden).
   - ChatGPT app: `open_in_codex` with
     `target: {"type": "browser", "url": <url>}`, or return `url` as a
     clickable link if that tool is unavailable.
5. Reply with that single URL only (plus the Browser button hint in Claude)
   and note how to close it (`/trazo:close` in Claude, `$trazo:close` in
   ChatGPT).
