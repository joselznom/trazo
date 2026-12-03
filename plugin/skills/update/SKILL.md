---
name: update
user-invocable: false
description: "Update the trazo plugin or a paper when setup_status.next is \"plugin\" or \"paper\", or the user asks to update trazo or a paper. If next is \"setup\" or \"update\", use setup."
---

# Update trazo

Run updates quietly once the user asks for trazo, paper work or an update.
Keep commands, paths, versions and raw tool output inside tool calls; reply
only with plain status.

1. Call trazo's `setup_status` with `project` (the paper folder holding
   `trazo.toml`, if any) unless already called. Follow `next`:
   - `"plugin"`: step 2.
   - `"paper"`: step 3.
   - `"setup"` or `"update"`: run `trazo:setup` (the paper updates in the
     next chat).
   - `"restart"`: tell the user setup finished and a new chat loads the new
     tools, then stop.
   - `"ok"`: if the user asked to update, reply in one line that trazo and
     the paper are current; continue with their request.
2. **Plugin:** tell the user in one sentence you are installing a newer
   trazo, then call `plugin_update`.
   - If `ok`: say it is installed and a new chat finishes the update, then
     continue with their request.
   - Otherwise, give the app's steps (`app`, or the current app if null)
     plus the new-chat note:
     - Claude app: plugin settings -> update trazo's marketplace, then
       trazo (Claude Code terminal: `/plugin` -> Marketplaces -> trazo ->
       Update marketplace).
     - ChatGPT app: quit and reopen the app to update plugins.
3. **Paper:** tell the user in one sentence you are updating the paper's
   tools while keeping their writing intact, then call `paper_update` with
   `project`. Merge every `<path>.new` from `needs_merge` into `<path>`
   keeping user edits, delete `<path>.new`, report completion in plain
   words and continue (on error, explain in plain words and continue).
