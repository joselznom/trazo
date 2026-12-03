# Diagram editor

The author edits a declarative diagram (`figures/diagrams/<name>.json`) on a canvas at `/diagrams`,
with layers, an inspector, issues and comments. Edits autosave after 1.5 s, and **Export** writes the
SVG, PDF and PNG that the manuscript uses to `figures/output/diagrams/`.

## Sub-features

- `diagram-open` opens a diagram from the preview or from the list of all diagrams.
- `diagram-edit` adds and moves boxes, pills, text and panels, then autosaves (Cmd+S saves now).
- `diagram-export` writes `figures/output/diagrams/<name>.svg`, `.pdf` and `.png`.
- `diagram-issues` lists lint problems in the **Issues** tab.
- `diagram-comments` adds comments on elements with the Comment tool (C).
- `diagram-return` goes back to the preview with **← Preview**.

## How to get to it (user POV)

- In the preview, **Edit diagram** on a diagram figure, or on its card in **Figures & Tables**.
- **All diagrams** in Figures & Tables, or `/diagrams` directly.
- The toolbar tools (`data-tool="select|box|pill|text|panel|comment"`) and the **Export** button.

## Driving it with verify

Preconditions:

- A fresh example-article run. The paper has `figures/diagrams/fig2_workflow.json` and its three exports.

- **Open.** Run `page.goto("/diagrams#fig2_workflow", ready="document.querySelector('#docname')?.textContent.includes('fig2_workflow') && document.querySelector('#paper svg')")`.
  The bar shows `Diagrams / fig2_workflow`, `Saved` and `Export current`. Layers lists 4 nodes and
  3 edges.
- **Export.** Run `page.click('button[data-action="exportDiagram"]')`. `GET /__diagrams/export`
  reaches `state: "ok"`, the toast reads `Exported SVG, PDF and PNG to figures/output/diagrams`, and the
  three files have a newer modification time. Wait for `Export current` in `#bar` before the
  final shot: the page shows `Exporting fig2_workflow…` for a moment after the files are written.
- **From the preview.** On `/?view=figures`, the `fig2_workflow` card has an **Edit diagram** link to
  `/diagrams#fig2_workflow`. Not covered by the journey.
- **Edit.** Choose the Box tool (`page.click('button[data-tool="box"]')`) and click the canvas. A new
  node appears in Layers, `Saved` returns after about 1.5 s, and `run.diff()` shows the JSON change.
  Not covered by the journey.

## Gotchas

- The editor has no preview shell. `goto` needs the editor's own `ready` expression, or it times out.
- Export runs even when the export is current, and rewrites all three files.
- As of develop `f6451a4`, the export toast ends in a stray `null`. `notices.js` passes `null` to
  `replaceChildren`. Do not assert on the exact toast text until that is fixed.
- The editor's handles are ids and `data-action` / `data-tool`, not `pv-*` classes.
