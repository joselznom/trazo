# AGENTS.md

Instructions for AI agents working in this repository.

## Purpose

An academic paper (or report) written in Markdown and compiled to Word
(`.docx`) with Pandoc via trazo (`.trazo/trazo`, version pinned in
`trazo.toml`). Visible folders hold the paper; `.trazo/` holds trazo's
internal files.

## Folder rules

| Folder | Contents | How the agent works here |
|---|---|---|
| `manuscript/main/`, `supplementary/` | Numbered Markdown sections (`00-abstract.md`, `05-abbreviations.md`, `10-introduction.md`...) | Re-read before editing. Preserve citations, cross-references and `{{v:key}}`. Use steps of 10 and `kebab-case` for new sections. |
| `manuscript/metadata.yaml`, `declarations/`, `cover-letter/`, `title-page/` | Metadata and journal submission files (`article` only) | Keep stable `decl-` ids; keep unresolved facts as `[PLACEHOLDER: ...]`. Create `title-page/` only when the journal requires one. |
| `data/raw/` | Original study datasets | Read-only. Never modify or overwrite files here. |
| `data/processed/`, `data/values.json` | Cleaned datasets and `{{v:key}}` numbers | Never edit `data/values.json` by hand. Generate derived datasets from `analysis/`; update `values.json` via `analysis/build_values.py` and `.trazo/trazo run values`. |
| `analysis/` | Study analysis code and `build_values.py` | Put data cleaning, statistics and value scripts here. Register reproducible steps in `[[build.steps]]` of `trazo.toml`. |
| `figures/scripts/`, `diagrams/`, `images/` | Plot scripts, diagram JSONs and static author images | Edit plot scripts (registered in `[[build.steps]]`) and diagram JSONs. Never modify author images in `figures/images/`. |
| `figures/output/` | Generated `plots/` and `diagrams/` | Read-only (inspect PNGs after building). Never edit by hand. Not in git: `.trazo/trazo build` regenerates it; `--prepare=inputs` skips the diagram exports. |
| `tables/scripts/`, `specs/` | `generate_tables.py`, `_data.py` and table specs | Edit numbers in `generate_tables.py` and presentation via `.trazo/trazo table patch` on `specs/`. Never edit `_data.py`. |
| `tables/output/` | Generated `data/` and `md/` | Read-only. Never edit by hand. |
| `bibliography/` | `references.bib` and `csl/` styles | Add entries only from a verified DOI, PMID or URL (never from memory). Verify with `.trazo/trazo citations`. |
| `templates/` | Journal Word templates (`.docx`) | Place journal `.docx` templates here and point `[paths] reference_doc` in `trazo.toml` to them. |
| `notes/` | `decisions.md`, `ideas.md`, `reviews/` | Store human notes and reviewer-response drafts in `notes/reviews/` (both `article` and `report`). Never put trazo state here. |
| `output/` | Compiled Word deliverables (`.docx`) | Read-only. Rebuild with `.trazo/trazo build`. |
| `.trazo/`, `.agents/`, `.claude/` | Trazo internals and generated skill copies | Never edit `manifest.json`, `trazo`, `trazo.cmd`, `fonts/`, `templates/`, `build/`, `review/` or generated skill copies. Only edit `.trazo/style/tokens.json` for diagram theme changes or add project-only skills in `.trazo/skills/<name>/SKILL.md`. |

## Rules

- Keep documentation short, practical and in English.
- Re-read target files before editing: the author may have edited them in
  the live preview, caption editor or table editor.
- Cite only keys present in `bibliography/references.bib`. Preserve Pandoc
  citations (`[@key]`, `@key`, `[@key1; @key2]`), cross-references
  (`[@fig:name]`, `[@tbl:name]`, `[@sec:name]`, `[@eq:name]`) and
  `{{v:key}}` placeholders during rewrites. Keep cross-reference labels
  unique across documents (manuscript and supplementary resolve each
  other's labels automatically). After citation edits, run
  `.trazo/trazo build --prepare=inputs && .trazo/trazo citations`.
- Run `.trazo/trazo abbreviations check` after editing abbreviation lists.
- Use `.trazo/trazo counts` as the official word count (never count raw
  Markdown containing `{{v:...}}`). When trimming to a word limit, propose
  cuts with estimated savings before editing.
- During critiques or peer-review feedback, quote the exact file and text
  and edit only when asked.
- Never edit trazo's code or generated skill copies here; project-only
  skills go in `.trazo/skills/` (then run `.trazo/trazo agents`).

## Build

Build through trazo (not Make). When trazo MCP tools are available in the
session, use them (`build`, `check`, `preview_start`, `preview_stop`,
`doctor`, `paper_update`); otherwise, and for commands they do not cover,
use `.trazo/trazo` from the project root. For the live preview, open and
share only the single URL `preview_start` returns (also in
`.trazo/build/preview.json`); the table and diagram editors open from inside
the preview:

```bash
.trazo/trazo verify                     # clean, regenerate, build and check
.trazo/trazo build                      # every Word file (--doc manuscript for one)
.trazo/trazo build --submission         # Word files plus separate submission files
.trazo/trazo submission check --strict  # errors/warnings for article submission
.trazo/trazo build --prepare=inputs && .trazo/trazo preview serve
                                        # live preview at 127.0.0.1:8765
.trazo/trazo counts                     # official main-text word/item counts
.trazo/trazo citations                  # check citation keys after --prepare=inputs
.trazo/trazo abbreviations check        # check abbreviation definitions
.trazo/trazo doctor                     # check uv, Python, Pandoc and Chrome
.trazo/trazo agents                     # regenerate .agents/ and .claude/ skills
```

Required tools are uv, Pandoc and (for diagrams, exports and `verify`)
Chrome, Edge or Chromium (`.trazo/trazo doctor` reports what is missing;
`.trazo/trazo setup` downloads Pandoc and headless Chrome on macOS,
Windows and Linux x64).

Use uv for Python dependencies (`pyproject.toml` and `uv.lock` together)
and run Python via `.trazo/trazo` or `uv run python ...`, never system
Python.

## Workflow

1. Regenerate figures, tables or values when their sources change.
2. Run `.trazo/trazo verify` before claiming the paper builds cleanly, and
   report exact commands and results.
3. Commit finished changes when git is available and this folder is a git
   repository.
4. After a template update (`paper_update` or `.trazo/trazo update`),
   merge each `<file>.new` into `<file>` keeping project changes, delete
   `<file>.new`, and run `.trazo/trazo verify`.

## Skills

| Skill | Trigger |
|---|---|
| `comments` | Answer preview, diagram, table or ChatGPT Annotate comments |
| `import-word-edits` | Bring edits, Track Changes or comments from a `.docx` into Markdown |
| `add-reference` | Add a DOI/PMID/URL to `bibliography/references.bib` or fix missing citations |
| `paper-values` | Compute `{{v:key}}` numbers in `analysis/build_values.py` |
| `paper-figure-generation` | Create or update plot scripts in `figures/scripts/` and `[[build.steps]]` |
| `diagram-authoring` | Create or edit JSON diagrams in `figures/diagrams/` |
| `paper-table-generation` | Create or edit data or hand tables in `tables/` |
| `journal-submission` | Configure journal instructions, CSL, Word template, limits and submission files |
| `reviewer-response` | Draft point-by-point replies to reviewers in `notes/reviews/` |
| `audit-ai-writing` | Audit prose for AI-writing signals |
