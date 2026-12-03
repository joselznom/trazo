---
name: paper-figure-generation
user-invocable: false
description: "Create or update data plots and charts via Python scripts in figures/scripts and [[build.steps]]: \"plot X by Y\", \"haz una gráfica\", \"update figure 1\". Not for boxes-and-arrows diagrams (diagram-authoring)."
---

# Paper Figure Generation

- Put plot scripts in `figures/scripts/` and read inputs from `data/`
  (never hardcode study numbers in the script). Put static author-supplied
  images (photos, microscopy) in `figures/images/`, and SVG sub-panels
  embedded by diagrams in `figures/output/svg/`.
- Register each figure script as a `[[build.steps]]` entry in `trazo.toml`,
  listing every input it reads (the script itself is automatic) and every
  output it writes:

```toml
[[build.steps]]
name = "fig2_name"
run = ["figures/scripts/fig2_name.py"]
inputs = ["figures/scripts/_style.py", "data/example.csv"]
outputs = ["figures/output/png/fig2_name.png"]
before = "diagrams"
```

- Run `scripts/trazo run fig2_name` after changes and inspect the PNG. Keep
  caption text out of the image itself.
- Insert figures in Markdown with `[...]{.caption-title}` and `{#fig:name}`,
  and cite as `[@fig:name]`:

```markdown
![[Short title.]{.caption-title} Legend text.](figures/output/png/fig2_name.png){#fig:name width=4.5in}
```

- If a script needs a new package, tell the user the `uv add <package>`
  command rather than installing silently.
