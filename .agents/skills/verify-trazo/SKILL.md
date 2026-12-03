---
name: verify-trazo
description: Launch trazo's live preview from this checkout on a throwaway paper, drive it in headless Chrome the way an author does (comments, writing on the page, Word export, diagram editor) and capture screenshots, video and file evidence. Use to prove a change to the preview, the editors or the build works in the real app, beyond unit tests; for plugin install and MCP behavior use the acceptance harness instead.
---

# Verify trazo

The surface an author touches is the **preview**: a local web page (`trazo preview serve`) with the
paper, review comments, writing on the page, the Export menu, Figures & Tables, and the diagram
(`/diagrams`) and table (`/tables`) editors served by the same server. The agent-facing surface
(MCP over `plugin/mcp.sh`, the SessionStart hook, `claude`/`codex` installs) is covered by the
acceptance harness (`scripts/acceptance/README.md`, `make acceptance`); do not rebuild that here.

Everything runs through one helper. Run it from the root of the checkout or worktree you are
verifying; it uses that checkout's `packages/trazo`, so it tests your code, not an installed trazo:

```bash
.agents/skills/verify-trazo/verify <command>
```

Needs: `uv`, Pandoc, Chrome (or Chromium/Edge) where trazo finds it, `git`. `ffmpeg` only for video.
The first launch on a machine downloads the example paper's Python packages into the uv cache.

## Launch

```bash
.agents/skills/verify-trazo/verify launch                    # example article (what the journeys need)
.agents/skills/verify-trazo/verify launch --no-example       # blank article
.agents/skills/verify-trazo/verify launch --kind report      # report (no Submission, no cover letter)
```

It makes a run `<id>` (UTC timestamp and process id) and:

1. `trazo new` a paper into `<system temp>/trazo-verify/<id>/paper`, then `git init` and one commit,
   so `run.diff()` and the preview's Diff tab have a base.
2. `trazo build --prepare=inputs` in it. Without this the manuscript fails to build
   (`include not found: tables/output/md/summary.md`).
3. `trazo preview serve --port <free port>` in its own process group, logging to
   `.build/verify/<id>/serve.log`.
4. Waits until `/__status` reports every document built (`version > 0`, `ok`) and nothing building.

Ready line: `ready: run <id> at http://127.0.0.1:<port>/ (documents: manuscript, supplementary, cover_letter)`.
A failed build exits non-zero with the Pandoc error; run `stop --run <id>` then.
It takes about 2 seconds with a warm uv cache.

Runs are isolated: each has its own paper folder and a free port, so several can run side by side.
Drive only previews that `launch` started: the owner may have a real paper open in the desktop
apps' preview on port 8765.

## Doctor

```bash
.agents/skills/verify-trazo/verify doctor [--run <id>]
```

Read-only. It checks that the run was launched from this checkout, that `trazo` imports from this
checkout, that the recorded pid is a `trazo preview serve`, that `/__status` on the port answers with
that same pid and paper (the port is ours, not another preview), and that every document is built.
It prints the trazo version and the paper's pin. Last line `doctor: worth driving`, exit 0; anything
else lists `PROBLEM:` lines, exit 1. Run it first whenever a journey behaves oddly.

## Drive

A journey is a short Python file run against a run's preview in a fresh headless Chrome tab at
1280x800:

```bash
.agents/skills/verify-trazo/verify drive .agents/skills/verify-trazo/journeys/review-comments.py [--run <id>] [--record]
```

Ready-made journeys in `journeys/` (each one passed on this checkout): `review-comments.py`,
`write-on-page.py`, `word-export.py`, `diagram-export.py`. They mutate the paper, so start each
from a fresh `launch` when a clean baseline matters (the comment and export journeys check for one).
Write new journeys next to them, or in your scratch folder for a one-off, following
`features/README.md` and the feature file for the area you changed.

A journey sees three names:

- `page`: the tab.
  - `goto(path="/", ready=...)` opens a preview path and waits for the preview shell. For
    `/diagrams#NAME` or `/tables#LABEL`, pass the editor's own `ready` expression.
  - `click(selector, text=None)` is a real mouse click on the first visible match, once it stops
    moving. `text` matches the element's text or its `aria-label`.
  - `select_text(selector, text)` drags the mouse across `text`, as a reader selects.
  - `click_after(selector, text)` puts the caret right after `text`.
  - `type(text)` inserts text at the caret. `key("Enter", "meta")` presses a key with modifiers
    (`meta`, `ctrl`, `alt`, `shift`); `key("s", "meta")` is Cmd+S.
  - `wait_for(js_expression, timeout=30)` polls until the expression is truthy. `eval(js)` returns
    a value.
  - `shot(name, selector=None)` writes `NN-name.png` of the viewport or of one element.
  - `errors()` returns the page's console errors and uncaught exceptions so far.
- `run`: the instance.
  - `paper` is a `Path`; `url` is the preview's URL.
  - `status()` returns `/__status`.
  - `read(rel)` reads a paper file.
  - `trazo(*args)` runs this checkout's CLI in the paper and logs it to `commands.log`.
  - `diff()` returns `git diff` of the paper and saves `paper.diff`.
  - `keep(rel)` copies a paper file into the evidence.
  - `wait(fn, message, timeout)` polls a Python condition.
  - `note(text)` adds a line to `journey.log`.
- `check(condition, message)` fails the journey with that message.

A journey that raises ends `FAIL: <message>` with a `NN-failure.png`, exit 1; otherwise `PASS`, exit 0.
Handles to prefer, in this order: `data-label="<Section> ¶N"` on paragraphs, `data-*` attributes
(`data-op`, `data-select`, `data-act`, `data-tab`, `data-filter`, `data-action`, `data-doc`),
`aria-label`, ids, then `pv-*` classes. Never coordinates.

## Evidence

Each `drive` writes `.build/verify/<id>/evidence/<journey>-<HHMMSSZ>-<pid>/` (`.build/` is git-ignored):

- `NN-<name>.png` screenshots, in the order taken;
- `<journey>.mp4` with `--record` (a frame after every action and while waiting, real timing;
  without ffmpeg the frames stay in `frames/`);
- `journey.log` with every action, `PASS` or `FAIL` and the traceback;
- `commands.log` with CLI calls and their output, `paper.diff`, `files/` from `run.keep`;
- `page-errors.json` when the page logged errors;
- a copy of the journey itself.

Proof standards:

- Drive the user's path: mouse, keyboard and the menus. Do not POST to `/__*` endpoints or call
  page functions to make something happen. Reading `/__status` and files to observe is fine.
- Capture the action and the result: a shot before or during the action and one of the end state.
- Check the side effect on disk too: the Markdown (`run.diff()`), `.trazo/review/comments.json`,
  `output/*.docx`, `figures/output/diagrams/*`. A toast alone is not proof.
- Confirm from a second view: reload the page, or read it back with the CLI
  (`run.trazo("preview", "comments")`).
- The agent's side of a flow (answering a comment) goes through the CLI the agent uses
  (`trazo preview resolve`), not by editing JSON.
- Report what you skipped, and every `page-errors.json`, even on a pass.

## Cleanup

```bash
.agents/skills/verify-trazo/verify stop [--run <id>]
.agents/skills/verify-trazo/verify list        # every run: up, stopped, or DEAD (needs stop)
```

`stop` sends SIGTERM to the run's own process group (the server it started and its Pandoc
children), SIGKILL after 10 s, deletes `<system temp>/trazo-verify/<id>/`, and marks the run
stopped. It keeps `.build/verify/<id>/` with all evidence. Chrome exits at the end of each `drive`.
Stop every run you launched, including after a failed attempt. Never kill by process name: the
owner may have real previews and editors running.
