---
name: setup
user-invocable: false
description: "Install or repair trazo when setup_status.next is \"setup\" or \"update\", the hook says trazo is not set up, Pandoc/uv/Chrome is missing, or the user asks to set up/repair trazo. If next is \"plugin\" or \"paper\", use update."
---

# Set Up trazo

The user is a researcher, not a developer: run setup quietly without asking
once they ask for trazo, paper work, setup or repair (a hook note alone in
an unrelated chat does not start setup). Keep commands, paths, versions and
terminal output inside tool calls; reply only with plain status. Setup only
installs tools; creating or editing a paper is a separate task.

1. Call trazo's `setup_status` (no `project` needed) unless already called.
   If no trazo tool exists at all (minimal Linux without Perl modules),
   continue to step 2 with an empty `plugin.root`. Follow `next`:
   - `"plugin"` or `"paper"`: run `trazo:update` instead.
   - `"restart"`: tell the user to start a new chat and stop.
   - `"ok"`: continue only if the user asked to repair, or `chrome.path`
     is empty and they asked to set up trazo or need diagrams/PNG/PDF
     exports; otherwise reply in one line that trazo is ready and stop.
   - `"setup"` or `"update"`: continue.
   If `chrome.found` is false but `chrome.path` is set, setup cannot fix it:
   the setting in `chrome.where` (`TRAZO_CHROME`, or for `project setting`
   `[browser] chrome` in `trazo.toml`) names a Chrome that is not there. In
   your last reply, give the setting and its path, say that it must be
   corrected or removed, and that diagrams and PNG/PDF exports stay off
   until then.
2. Tell the user in one sentence that you are getting trazo ready (about a
   minute).
3. Run verbatim (no pipes such as `| tail`) using `plugin.root` from step 1
   (or three levels above this skill folder if empty). When the chat's or
   named folder holds `trazo.toml`, append `--paper "<absolute path>"`.
   - macOS / Linux: `sh "<plugin.root>/plugin/scripts/setup.sh"`
   - Windows (x64):
     `powershell -NoProfile -ExecutionPolicy Bypass -File "<plugin.root>\plugin\scripts\setup.ps1"`
   In ChatGPT's sandbox, request approval for network and writing outside
   the workspace.
4. On error, retry once (it resumes missing downloads). If it fails again,
   explain the last error line in plain words and stop.
5. Read the output's last lines, then tell the user trazo is ready and a
   new chat loads it, adding only relevant notes:
   - Had no trazo tool at all (step 1): in Claude Code, `/mcp` -> trazo ->
     Reconnect loads tools immediately without waiting ~15 minutes.
   - Missing Chrome line: explain the download error (or ARM Linux needs
     Chromium via the system package manager); diagrams and PNG/PDF exports
     stay off; give the Chrome download URL from that line.
   - `"Chrome does not start"` line: Linux lacks Chrome system libraries;
     installing Google Chrome or Chromium via the package manager supplies
     them.
   - `"paper: older template"` line: the new chat will also update the
     paper (`trazo:update`) while keeping their writing intact.
   - `"quarantine:"` other than `none` (macOS) or missing Pandoc version:
     the OS blocked a downloaded binary; report that instead of "ready" and
     stop.

## If asked what setup installs

Only what is missing: uv, Python 3.12, Pandoc (official checksummed
releases), trazo from the plugin, and headless Chrome for Testing when no
Chrome, Edge or Chromium is installed. Everything stays inside one user
folder (`~/Library/Application Support/trazo` on macOS,
`%LOCALAPPDATA%\trazo` on Windows, `~/.local/share/trazo` on Linux);
deleting it undoes setup.
