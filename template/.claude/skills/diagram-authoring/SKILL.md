---
name: diagram-authoring
user-invocable: false
description: "Draw or edit a declarative boxes-and-arrows diagram (flowchart, CONSORT, patient selection, pipeline) in figures/diagrams: \"draw a flow diagram\", \"dibuja un diagrama\". Not for data plots (paper-figure-generation)."
---

# Diagram Authoring

- Edit `figures/diagrams/<name>.json`; regenerate `figures/external/` via
  export (never edit exports by hand). Open the diagram editor from inside
  the live preview (**Edit diagram** on a figure, or **All diagrams** in
  **Figures & Tables**).
- Reported numbers use `{{v:key}}` from `data/values.json`. Named formats
  (`{{v:key|format}}`) are an error in diagrams; pre-format the `text` in
  `scripts/build_values.py`.
- SVG embeds live in `figures/output/svg/` (`[paths] figure_embeds`).
- Run `scripts/trazo diagram --help` for the JSON schema, `patch` ops,
  `meta.draft` and `describe NAME` (layout in mm).

```bash
scripts/trazo diagram new NAME
scripts/trazo diagram check NAME
scripts/trazo diagram export NAME
```

- Inspect `figures/external/<name>.png`. For drafts, render a preview
  instead: `scripts/trazo diagram render NAME --png .build/diagrams/NAME.png`.
- In a sandboxed app (ChatGPT), `check`, `render`, `export` and `describe`
  need Chrome outside the sandbox; request approval once.
- Answer diagram comments through `comments` (`scripts/trazo review comments`
  and `review resolve diagram:ID "reply"`).
