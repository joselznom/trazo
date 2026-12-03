---
name: paper-table-generation
user-invocable: false
description: "Create or edit a manuscript table (computed from data or typed by hand) and its spec in tables/specs: \"make a table\", \"haz una tabla\", \"import CSV/Word table\". Preview comments go to comments."
---

# Paper Table Generation

1. **Choose the table kind:**
   - **From data:** computed in `tables/scripts/generate_tables.py` into
     `tables/output/data/<name>.json` (unformatted raw values + input
     hashes via `_data.write_data`; never round or format in the generator),
     formatted by `tables/specs/<label>.json`.
   - **Typed by hand:** text or external literature numbers stored directly
     in `tables/specs/<label>.json` (`body` instead of `data`/`rows`).
     Scaffold with `scripts/trazo table new LABEL --hand`. Bold, italic,
     `^sup^`, `~sub~` and citations work; other Markdown is literal; each
     cell is one paragraph.
   - **Imported from CSV, Word or Excel:** read CSVs in `generate_tables.py`
     (computed); paste small static Word/CSV tables into a `--hand` spec via
     `paste` op. For `.xlsx`, ask the user to export CSV (stdlib only).
2. **Bootstrap the first data table on a blank project:** `trazo run tables`
   only runs `generate_tables.py` once at least one spec (besides
   `_shared.json`) exists in `tables/specs/`. For the first table, run
   `uv run python tables/scripts/generate_tables.py` once before
   `scripts/trazo table new LABEL --data NAME`. If a generator needs custom
   inputs, declare a `[[build.steps]]` entry named `tables` in `trazo.toml`.
3. **Edit specs through the CLI** (re-read first; the author may edit in the
   preview's **Edit table** view). Run `scripts/trazo table --help` for all
   spec keys, `patch` ops (including hand-table ops `cell`, `block`,
   `row-add`, `row-remove`, `row-move`, `paste`) and `patch --shared` for
   `tables/specs/_shared.json`:

```bash
scripts/trazo table describe LABEL
scripts/trazo table patch LABEL ops.json   # or "-" for stdin
scripts/trazo run tables && scripts/trazo table check --all --outputs
```

4. **Table editor comment requests:** the editor never changes numbers;
   author comments starting with `"Add a column:"`, `"Add a row:"`,
   `"Change this:"` or `"Change this column:"` mean edit the generator and
   spec, then resolve via `comments` (`scripts/trazo review resolve table:ID`).
5. **In the manuscript:** include with `!include tables/output/md/<label>.md`
   and cite as `[@tbl:<label>]`. Put abbreviations and symbols (`*`, `†`,
   `a`) in the spec's `note` (for raw hand Markdown tables, wrap notes in
   `::: {.table-note custom-style="Table Note"}` ... `:::`).
