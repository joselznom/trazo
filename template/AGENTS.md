# AGENTS.md

Instructions for AI agents working in this repository.

## Purpose

An academic paper (or report) written in Markdown and compiled to Word
(`.docx`) with Pandoc via trazo (`scripts/trazo`, version pinned in
`trazo.toml`).

## Rules

- Keep documentation short, practical and in English.
- Re-read target files before editing: the author may have edited them in
  the live preview, caption editor or table editor.
- Edit sources, never generated outputs:
  - figures: `figures/scripts/` (never `figures/output/`);
  - diagrams: `figures/diagrams/<name>.json` (never `figures/external/`);
  - tables: `tables/scripts/` and `tables/specs/<label>.json` (never
    `tables/output/`);
  - prose numbers: `{{v:key}}` computed by `scripts/build_values.py` into
    `data/values.json`.
- Cite only keys present in `bibliography/references.bib`. Preserve Pandoc
  citations (`[@key]`, `@key`, `[@key1; @key2]`), cross-references
  (`[@fig:name]`, `[@tbl:name]`, `[@sec:name]`, `[@eq:name]`) and
  `{{v:key}}` placeholders during rewrites. Keep cross-reference labels
  unique across documents (manuscript and supplementary resolve each
  other's labels automatically). After citation edits, run
  `scripts/trazo build --prepare=inputs && scripts/trazo citations`.
- Run `scripts/trazo abbreviations check` after editing abbreviation lists.
- Use `scripts/trazo counts` as the official word count (never count raw
  Markdown containing `{{v:...}}`). When trimming to a word limit, propose
  cuts with estimated savings before editing.
- During critiques or peer-review feedback, quote the exact file and text
  and edit only when asked.
- Never edit trazo's code or generated skill copies here; project-only
  skills go in `agent-workflows/skills/`.

## Build

Build through trazo (not Make). When trazo MCP tools are available in the
session, use them (`build`, `check`, `preview_start`, `preview_stop`,
`doctor`, `paper_update`); otherwise, and for commands they do not cover,
use `scripts/trazo` from the project root. For the live preview, open and
share only the single URL `preview_start` returns (also in
`.build/preview.json`); the table and diagram editors open from inside the
preview:

```bash
scripts/trazo verify                  # clean, regenerate, build and check
scripts/trazo build                   # every Word file (--doc manuscript for one)
scripts/trazo build --submission      # Word files plus separate submission files
scripts/trazo submission check --strict  # errors/warnings for article submission
scripts/trazo build --prepare=inputs && scripts/trazo preview serve
                                      # live preview at 127.0.0.1:8765
scripts/trazo counts                  # official main-text word/item counts
scripts/trazo citations               # check citation keys after --prepare=inputs
scripts/trazo abbreviations check     # check abbreviation definitions
scripts/trazo doctor                  # check uv, Python, Pandoc and Chrome
scripts/trazo agents                  # regenerate .agents/ and .claude/ skills
```

Required tools are uv, Pandoc and (for diagrams, exports and `verify`)
Chrome, Edge or Chromium (`scripts/trazo doctor` reports what is missing;
`scripts/trazo setup` downloads Pandoc and headless Chrome on macOS,
Windows and Linux x64).

Use uv for Python dependencies (`pyproject.toml` and `uv.lock` together)
and run Python via `scripts/trazo` or `uv run python ...`, never system
Python.

## Workflow

1. Regenerate figures, tables or values when their sources change.
2. Run `scripts/trazo verify` before claiming the paper builds cleanly, and
   report exact commands and results.
3. Commit finished changes when git is available and this folder is a git
   repository.
4. After a template update (`paper_update` or `scripts/trazo update`),
   merge each `<file>.new` into `<file>` keeping project changes, delete
   `<file>.new`, and run `scripts/trazo verify`.

## Manuscript Content

- Main sections: `manuscript/main/` (built in filename order).
- Supplementary sections: `manuscript/supplementary/`.
- Metadata (title, authors, affiliations, keywords): `manuscript/metadata.yaml`
  (see README's "Document metadata" section).
- References: `bibliography/references.bib`.
- Declarations (articles): `manuscript/declarations/*.md` (keep stable
  `decl-` ids; keep unresolved facts as `[PLACEHOLDER: ...]`).

## Skills

| Skill | Trigger |
|---|---|
| `comments` | Answer preview, diagram, table or ChatGPT Annotate comments |
| `import-word-edits` | Bring edits, Track Changes or comments from a `.docx` into Markdown |
| `add-reference` | Add a DOI/PMID/URL to `bibliography/references.bib` or fix missing citations |
| `paper-values` | Compute `{{v:key}}` numbers in `scripts/build_values.py` |
| `paper-figure-generation` | Create or update plot scripts in `figures/scripts/` and `[[build.steps]]` |
| `diagram-authoring` | Create or edit JSON diagrams in `figures/diagrams/` |
| `paper-table-generation` | Create or edit data or hand tables in `tables/` |
| `journal-submission` | Configure journal instructions, CSL, Word template, limits and submission files |
| `reviewer-response` | Draft point-by-point replies to journal peer reviewers |
| `audit-ai-writing` | Audit prose for AI-writing signals |
