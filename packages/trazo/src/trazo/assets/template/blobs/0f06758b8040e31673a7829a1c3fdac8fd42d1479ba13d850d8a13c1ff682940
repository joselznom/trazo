---
name: add-reference
user-invocable: false
description: "Add a BibTeX entry to bibliography/references.bib from a DOI, PMID, URL or title, or fix a missing citation key: \"add this DOI\", \"añade esta referencia\", \"missing citation\". Always fetches metadata; never from memory."
---

# Add Reference

Add only sources the user gave or approved, fetched from the identifier
rather than memory. When a needed citation is missing from
`bibliography/references.bib`, ask for its DOI and add it through this flow.

1. Fetch metadata from the identifier (in Windows PowerShell use `curl.exe`;
   in a sandboxed app request network approval):

```bash
curl -sLH "Accept: application/x-bibtex" https://doi.org/<DOI>
```

   For a PMID, resolve its DOI via `https://pubmed.ncbi.nlm.nih.gov/<PMID>/`.
   For a source without a DOI (software, web page), build the entry from the
   page itself and note any unconfirmed fields.
2. Confirm title, first author and year match the work the user meant; if
   not, stop and ask.
3. Reuse the existing key if the same DOI is already in
   `bibliography/references.bib`. Otherwise set a unique lowercase ASCII key
   `<firstauthor><year><firstword>` (such as `smith2021deep`).
4. Keep `author`, `title`, `journal` or `booktitle`, `year` or `date`,
   `volume`, `number`, `pages` and `doi`; drop `url` when a DOI exists, drop
   `abstract` and `month`, and protect acronyms in titles (`{MRI}`).
5. Append to `bibliography/references.bib`, then verify:

```bash
scripts/trazo build --prepare=inputs && scripts/trazo citations
```
