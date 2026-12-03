---
name: diagram-authoring
user-invocable: false
description: "Draw or edit a declarative boxes-and-arrows diagram (flowchart, CONSORT, patient selection, pipeline) in figures/diagrams: \"draw a flow diagram\", \"dibuja un diagrama\". Not for data plots (paper-figure-generation)."
---

# Diagram Authoring

- Edit `figures/diagrams/<name>.json`; regenerate `figures/output/diagrams/` via
  export (never edit exports by hand). Open the diagram editor from inside
  the live preview (**Edit diagram** on a figure, or **All diagrams** in
  **Figures & Tables**).
- Reported numbers use `{{v:key}}` from `data/values.json`. Named formats
  (`{{v:key|format}}`) are an error in diagrams; pre-format the `text` in
  `analysis/build_values.py`.
- SVG embeds live in `figures/output/plots/` (`[paths] figure_embeds`).
- Run `.trazo/trazo diagram --help` for the JSON schema, `patch` ops,
  `meta.draft` and `describe NAME` (layout in mm).

```bash
.trazo/trazo diagram new NAME
.trazo/trazo diagram check NAME
.trazo/trazo diagram export NAME
```

- Inspect `figures/output/diagrams/<name>.png`. For drafts, render a preview
  instead: `.trazo/trazo diagram render NAME --png .trazo/build/diagrams/NAME.png`.
- In a sandboxed app (ChatGPT), `check`, `render`, `export` and `describe`
  need Chrome outside the sandbox; request approval once.
- Answer diagram comments through `comments` (`.trazo/trazo review comments`
  and `review resolve diagram:ID "reply"`).
