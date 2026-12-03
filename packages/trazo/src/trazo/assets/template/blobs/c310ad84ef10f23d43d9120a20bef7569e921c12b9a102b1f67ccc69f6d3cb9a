---
name: paper-values
user-invocable: false
description: "Compute or update study numbers in prose, captions or diagrams (counts, means, %, p-values, CIs, sample size) via {{v:key}}, analysis/build_values.py and data/values.json: \"use sample size in text\", \"añade este valor\"."
---

# Paper Values

- Compute every reported number in `compute()` in `analysis/build_values.py`
  from data files listed in `INPUTS`. Map each key `<dataset>.<quantity>`
  (such as `cohort.n`, `model.auc`) to `{"value", "text", "source"}`, where
  `value` is a raw number or object (`{mean, sd}`, `{est, low, high}`) and
  `text` is what `{{v:key}}` prints.
- Register new data files in `INPUTS` so `.trazo/trazo build` reruns on
  changes (for custom dependencies, declare a `[[build.steps]]` entry named
  `values` in `trazo.toml`, as shown in `paper-figure-generation`).
- Regenerate and check:

```bash
.trazo/trazo run values && uv run python analysis/build_values.py --check
```

- In Markdown: `{{v:key}}` prints `text`; `{{v:key|format}}` applies a
  format from `tables/specs/_shared.json` (edit via
  `.trazo/trazo table patch --shared`) so prose and tables share rounding.
  Code spans keep placeholders literal.
- Unknown keys, mismatched formats or stale `values.json` fail the build:
  fix the script or ask the user for missing source data.
