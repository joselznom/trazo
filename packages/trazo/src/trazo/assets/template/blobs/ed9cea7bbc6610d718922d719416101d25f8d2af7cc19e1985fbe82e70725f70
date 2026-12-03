---
name: journal-submission
user-invocable: false
description: "Prepare an article for a target journal: instructions for authors, CSL/Word template, limits, title page, declarations, cover letter, submission files: \"format for journal X\", \"prepara el envío\". Articles only."
---

# Journal Submission

For article projects only (`kind = "article"`). Ask for the target journal
and its instructions-for-authors URL. Fetch and read the live page (never
rely on memory), summarize required files, headings, order, limits and
form-only fields with the URL, or ask the author for the text if blocked.

1. **Configure `trazo.toml`:**
   - `[submission]`: `journal`, `guidelines`, `title_page` (`manuscript` or
     `separate`) and `declarations` (`end`, `separate` or `form`).
   - `[limits]` (`words`, `abstract`, `figures`, `tables`, `references`,
     `keywords`; `0` = none) and `[counts]` exclusions.
   - `[documents.supplementary]`: `number_prefix` (`"S"` -> "Figure S1";
     `""` -> "Figure 1") and `title_prefix` (`"Supplementary"` ->
     "Supplementary Figure 1").
   - Journal format under `[paths]`: place the journal's CSL in
     `bibliography/csl/` (`csl = ...`) and Word template in `templates/`
     (`reference_doc = ...`). Verify Word styles keep trazo's headings and
     captions intact.
2. **Edit `manuscript/declarations/*.md`** in filename order. Rename and
   reorder headings to match the journal while keeping the canonical ids
   (`decl-ethics`, `decl-consent-publication`, `decl-data`, `decl-code`,
   `decl-competing-interests`, `decl-funding`, `decl-contributions`,
   `decl-ai`, `decl-acknowledgements`; new sections use `decl-*`). Mark
   form-only headings with `.form-only` (excluded from every Word file).
   Write `"Not applicable."` rather than dropping required headings. Leave
   `[PLACEHOLDER: …]` for facts the authors must confirm.
3. **Review metadata, title page and cover letter:** check authors,
   affiliations, corresponding email, equal contributors and ORCIDs in
   `manuscript/metadata.yaml`. With `title_page = "separate"`, optional
   `manuscript/title-page/*.md` follows the generated title page; use
   `scripts/trazo build --authors` only for a coauthor copy (the next build
   without it removes authors again). Moving authors alone is not full
   anonymization. Edit `manuscript/cover-letter/` and ask approval before
   editing highlights, graphical abstract, abstract structure or checklists.
4. **Match `[abbreviations]`** (`style` `"table"`, `"list"` or `"inline"`,
   `sort`, `ignore`) and list position (`#abbreviations` heading) to the
   journal, then run `scripts/trazo abbreviations check`. Define terms at
   first use separately in abstract and main text.
5. **Restart the preview** after changing `[submission]` or adding/removing
   submission folders (documents register at startup).
6. **Build and check:** run MCP `build` with `submission: true` then `check`
   (or `scripts/trazo build --submission && scripts/trazo submission check --strict`).
   Always use `--submission` so `manuscript.docx` matches submission rules.
   Read `errors` from `check` (the MCP call succeeds even with errors),
   report remaining items and point the author to the preview's
   **Submission** menu (Checklist and copy-ready form fields).
