# Word export

The author builds the Word file from the preview: **Export > Full manuscript** (Cmd+B) runs the full
build in the background, the menu and a banner show progress and the result, and
`output/manuscript.docx` is written. The menu also exports the current section or chosen sections
as one DOCX download.

## Sub-features

- `export-full` builds `output/<document>.docx` for the open document, with optional indexes.
- `export-cancel` stops a running full build from the menu.
- `export-current` downloads the section in view as a DOCX.
- `export-choose` builds a DOCX from sections picked in a dialog (Cmd+E).
- `export-cli` builds the same files from the terminal with `scripts/trazo build`.

## How to get to it (user POV)

- The **Export** button in the top bar, then **Full manuscript** (Full supplementary on that tab).
- Cmd+B anywhere in the preview.
- **Choose sections…** or Cmd+E opens the section picker.
- Terminal: `scripts/trazo build` or `scripts/trazo build --doc manuscript --toc --lof --lot`.

## Driving it with verify

Preconditions:

- A run with no `output/manuscript.docx` yet (any fresh launch, blank papers too).

- **Open menu.** Run `page.click(".pv-export-toggle")`. `#pv-export-menu` shows **Full manuscript**
  ("Builds output/manuscript.docx"), **Current section** and **Choose sections…**.
- **Build.** Run `page.click('.pv-docx[data-act="build"]')`. `run.status()["docx"]["state"]` becomes
  `running`, then `ok` with `exit_code` 0, in about a second for the example.
- **File.** `output/manuscript.docx` exists, is an intact zip, and `word/document.xml` contains the
  paper's title. Keep it with `run.keep`.
- **Second view.** Reopen the menu. The banner reads `DOCX built at HH:MM:SS (exit 0).` and the menu
  foot reads `Last build HH:MM:SS`.
- **Keyboard.** `page.key("b", "meta")` starts the same build. Not covered by the journey.
- **Choose sections.** `page.click('.pv-mi[data-act="choose"]')` opens `#pv-export-panel`. Tick
  sections and export. A DOCX download with only those sections results. Not covered by the
  journey; headless downloads need `Browser.setDownloadBehavior` first.
- **CLI.** `run.trazo("build")` exits 0 and rewrites `output/manuscript.docx` and
  `output/supplementary.docx`. Not covered by the journey.

## Gotchas

- The build state is `ok` or `error`, never `done`.
- **Current section** and **Choose sections…** download a file and never write `output/`. Do not
  look for them there.
- A second build while one runs is refused. Wait for `state != "running"` between builds.
- Indexes (Contents, Figures, Tables) are off at first and remembered per document. A fresh run
  shows **No indexes** under Full manuscript.
