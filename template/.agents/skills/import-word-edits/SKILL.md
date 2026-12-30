---
name: import-word-edits
user-invocable: false
description: "Apply edits, Track Changes, highlights and comments from a reviewed Word (.docx) file back into trazo Markdown: \"import Word changes\", \"trae los cambios del Word\", \"sync reviewed docx\". Not for peer-reviewer rebuttal letters (reviewer-response)."
---

# Import Word Edits

Bring coauthor modifications from a `.docx` file back into the paper's
sources while preserving trazo's generated syntax.

1. **Snapshot the baseline before building.** Copy `output/manuscript.docx`
   (and `output/supplementary.docx` if relevant) to a temporary path before
   running any build. If the `.docx` came from journal peer reviewers rather
   than coauthors, switch to `reviewer-response` instead of editing.
2. **Extract changes and open comment threads:**

```bash
.trazo/trazo review word FILE.docx --base BASE.docx   # always pass --base when the sent copy exists
.trazo/trazo review word FILE.docx                    # when no sent baseline exists
```

   Pass `--base` whenever you have the copy sent to the coauthor, even if
   the file also has Track Changes, so untracked edits are caught too. This
   filters out resolved Word comments, groups reply threads, keeps
   title-block comments and preserves `(#ref-KEY)` citation links. When
   `HEAD` moved since sending, locate the sent commit with
   `git log -S "<phrase>"` and separate real edits from stale-version
   differences or Word typos.
3. **Re-read target files first** (the author may have saved edits in the
   live preview). Map each hunk to its source using distinctive untouched
   words (never rendered numbers or citations).
4. **Apply unambiguous prose edits minimally**, without reflowing paragraphs
   or pasting raw Pandoc output (`\[…\]`, grid tables, `media/…`), and
   protect generated syntax:
   - `{{v:key}}`: never replace with a typed number; flag changed or frozen
     numbers and route data updates to `analysis/build_values.py`.
   - Citations `[@key]`: delete only when the removed span carries
     `(#ref-KEY)`; list newly typed citations, to add from their DOI.
   - Cross-references (`[@fig:]`, `[@tbl:]`, `[@sec:]`, `[@eq:]`) and
     `[...]{.caption-title}`: keep labels and caption syntax intact.
   - `!include tables/output/md/...`: edit titles, headers or notes via
     `.trazo/trazo table patch`, computed cells in the generator, and hand
     tables via `cell` ops.
   - `metadata.yaml`, `manuscript/declarations/` (keep `decl-*` ids) and
     `05-abbreviations.md`: edit in their own files. Ignore Word-only
     artifacts (citation renumbering, grouped `[3-5]`, journal layout,
     rescaled images).
5. **Classify open Word comments** in the reply: concrete edit (applied),
   question/discussion (needs author decision), or touches protected data
   (flagged). Note any yellow highlights (`{.mark}`).
6. **Verify:** run `.trazo/trazo build --prepare=inputs`,
   `.trazo/trazo citations` and `.trazo/trazo verify`, then diff the
   rebuilt `.docx` against the reviewed file's accepted text so only flagged
   items remain. Point the author to the preview, which marks each change
   in the text; **Edits** above the page steps through them.
