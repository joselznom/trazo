# trazo verification map

The maintained source for verifying what an author does in trazo's preview. Read this index,
find the features whose paths your diff touches, then follow their files. Paths are relative to
`packages/trazo/src/trazo/`.

## Baseline preconditions

- A run from `verify launch` (the example article) and `verify doctor` ending `worth driving`.
- The run was launched from the checkout under test (doctor checks it).
- Never drive a preview the run did not start, and never one on port 8765.

## Driving conventions

- One fresh `launch` per mutating journey when a clean baseline matters. Launching takes about
  2 seconds, so do not undo mutations by hand.
- The paper is the example article: `manuscript/main/00_abstract.md` to `05_conclusion.md`, figure
  `fig1_trend` (a plot from data), diagram `fig2_workflow`, table spec `summary`, one reference.
- Paragraph handles are `p[data-label="<Section> ¶N"]`, as the ¶ markers show them.
- The agent's side of a flow goes through the CLI (`run.trazo(...)`), as the agent runs it.

## Proof and skip reporting

- Shots of the action and the end state; `--record` for anything with more than two steps.
- The disk side effect, read back: Markdown diff, `notes/review/comments.json`, `output/`,
  `figures/external/`.
- A second view: reload, or the CLI that lists the same state.
- Name every entry point in the feature file you did not drive, and why.

## Features

- [Review comments](./review-comments.md) (`assets/preview/preview-new-comments.js`,
  `assets/preview/preview-comment-*.js`, `preview_comments.py`, `review.py`, `review_comments.py`,
  `review_history.py`, `review_storage.py`). Journey: `journeys/review-comments.py`.
- [Writing on the page](./write-on-page.md) (`assets/preview/preview-writing.js`,
  `assets/preview/preview-format.js`, `assets/preview/preview-mentions.js`, `preview_blocks.py`,
  `preview_block_save.py`, `preview_block_format.py`, `preview_block_patch.py`, `preview_mentions.py`,
  `docs/preview-writing.md` at the repo root). Journey: `journeys/write-on-page.py`.
- [Word export](./word-export.md) (`assets/preview/preview-export.js`,
  `assets/preview/preview-export-picker.js`, `preview_export.py`, `preview_full_build.py`,
  `background.py`, `builds.py`, `build_graph.py`, `pandoc_*.py`, `docx_indexes.py`, `crossref*.py`,
  `numbering.py`, `citations.py`, `expand.py`). Journey: `journeys/word-export.py`.
- [Diagram editor](./diagram-editor.md) (`assets/diagram/`, `diagram_editor.py`, `diagram_save.py`,
  `diagram.py`, `svg_export.py`). Journey: `journeys/diagram-export.py`.

A change to the shared preview (`preview.py`, `server.py`, `local_server.py`, `preview_status.py`,
`preview_watch.py`, `preview_render.py`, `preview_inputs.py`, `assets/preview/preview-shell.js`,
`preview-page.js`, `preview-model.js`, `assets/app/`) can break every feature: run all four journeys.

Not mapped yet (drive them by hand from the README's "Live preview" section and add a file when you
do): Figures & Tables view (`?view=figures`, `preview-figures.js`), Submission view
(`?view=submission`, `preview_submission.py`), the table editor (`/tables#summary`,
`table_editor.py`, `assets/table/`), the Source tab and edit review (`preview-source.js`,
`preview-edits.js`, `preview-edit-batches.js`, `preview_edit_review.py`), and the Diff tab (`preview-diff.js`).
