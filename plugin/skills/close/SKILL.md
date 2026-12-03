---
name: close
description: "Close trazo's live preview server: \"close preview\", \"cierra trazo\", \"stop the preview\". Not for opening it (open)."
---

# Close the trazo Preview

Use only trazo's MCP `preview_stop` (never the Claude app Browser pane's
own `preview_stop`).

1. Locate the paper folder holding `trazo.toml`; ask and stop if none.
2. If trazo's `preview_stop` tool is missing, tell the user a chat with
   trazo's tools closes it (it also stops when the app quits) and stop.
3. Call trazo's `preview_stop` with the paper folder's absolute path as
   `project`.
4. Reply in one line: preview closed (and the browser tab can be closed too
   when `stopped` is true), or none was running.
