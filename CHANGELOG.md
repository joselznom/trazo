# Changelog

<!--
Written for users: each section becomes the notes of its GitHub release
(scripts/release-notes.py). A pull request that changes what users see adds
its line under "Unreleased"; a release renames that heading to
"## vX.Y.Z (YYYY-MM-DD)". Shape of a section:

  One sentence: what this release brings.

  ### New / ### Changed / ### Fixed / ### Removed   (only those with entries)
  - What changed for the user, in the product's words (#PR).

  ### Upgrade notes   (only when the user must do more than update)

Internal changes (tests, CI, refactoring) stay out.
-->

## Unreleased

A paper now carries much shorter agent instructions.

### Changed

- `trazo table new LABEL --data NAME` says which command writes the data when
  it does not exist yet.
- The metadata of a new paper no longer has `numbersections`, a setting that
  had no effect (#81).
- A `trazo table patch` operation that names a list position that does not
  exist says that the index is out of range (#88).
- A label in a table's `maps` also applies to a whole number in an ordinary
  cell, for example visit 1 shown as "Baseline". Before, it applied only in
  block rows and pivot headers (#89).
- The short notices of the preview and of the table and diagram editors look
  the same and stay for the same time: 2.4 seconds, or 6 with a button (#90).
- A resolved comment is one line with the same look in the preview and in both
  editors (#90).

### Fixed

- A build or a Word download stops and names the file when the
  `reference_doc` set in `trazo.toml` does not exist. Before, the Word file
  came out without the journal's styles and nothing said so.
- Cmd+Z pressed while Backspace was still joining two paragraphs no longer
  takes back an earlier save behind the page, which left the page and the
  file with different text.
- A sentence typed before a paragraph and followed by Enter no longer shows
  twice after the next build, and a build that lands after breaking one
  paragraph and joining two others no longer hides one of them.
- Writing next to a pending edit no longer accepts part of it, removes reviewed
  words or joins two paragraphs when you accept or reject it later.
- A line that starts with `#` inside a paragraph shows as written, without
  `{.pv-head …}` after it.
- Pending edits no longer break lettered, example and task lists, HTML and
  TeX blocks or a citation next to a deleted word.
- An included file with damaged text shows its error in the preview instead
  of stopping the build.
- The table editor no longer raises an error after an undo that finds the
  table changed by another program.
- Resizing the window while the preview loads no longer stops it from
  starting.
- The caption of a table written in Markdown can be edited in a file with
  Windows line endings.
- On Windows, a save no longer loses what another program writes to the same
  file at that moment: the text is kept beside the paper's other conflict copies.
- Git no longer skips research files without a message. The paper's
  `.gitignore` hid folders named `lib`, `build`, `downloads`, `parts`, `var`,
  `target` or `cover` and files such as `*.log` and `*.spec`, so a coauthor's
  copy lacked them. It still hides credentials, caches, virtual environments
  and `output/` (#81).
- A paper created without the example no longer shows the values A and B of a
  column named `group` as "Group A" and "Group B" in its tables (#81).
- The example paper's declaration names the data file that exists,
  `data/raw/example.csv`, and its cover letter no longer says that every
  figure is generated from the data (#81).
- The Problems table in the paper's README quotes the message trazo prints
  when the preview's port is taken, and says how to use another port (#81).
- When the trazo install on your computer is damaged, the plugin says that
  trazo is not set up and asks the agent to run setup. Before, it said that
  trazo was too old and asked for an update (#83).
- The paper's README and the `import-word-edits` skill no longer send you to
  the Diff tab, which is gone. They point to the changes marked in the
  preview's text and to **Edits** above the page (#84).
- In the Source tab, **Overwrite** writes your text even when you had undone
  your edit. Before, the file kept the other program's text while the tab said
  "saved". A build no longer replaces your text while you decide which version
  to keep (#85).
- Text typed in the **Edit Markdown** box while it is being saved is no longer
  lost: the box stays open with it and says that it is not saved (#85).
- Pasting several paragraphs into a list item that has a nested list no longer
  joins the last word of one to the first of the next, and pasting a single
  space puts it in (#85).
- When a save is refused, pressing **Edit Markdown** again returns to the box
  that is already open, with what you typed. Before, it opened a second box
  and left the first one stuck on the page (#85).
- When the comments cannot be read, the Comments panel gives the reason and
  keeps trying. Before, it said "No comments". If a deletion is refused, its
  question closes (#85).
- After one failed request, the preview asks again for the paper's values and
  references. Before, values read "Unknown key" and the `@` menu had no
  references until the next build. The menu also opens again on the next `@`
  after you close it with Esc (#85).
- **Go to text** in an enlarged figure or table goes to the right place when a
  build changed it meanwhile (#85).
- Copying a paragraph's label says when the copy failed. Before, it always
  said "copied" (#85).
- The Export menu keeps the full build disabled for a document that has none
  (#85).
- The preview stops its pulse and slides when your system asks for less
  motion, the **Accept** and **Reject** buttons follow the preview's style,
  **Go to** shows no empty tooltip, and the build status dot has its full size
  (#85).
- A figure, table or equation added at the end of a chapter, after a short
  paragraph, no longer shows as a pending deletion. Rejecting that deletion
  wrote a second copy of it into the chapter (#86).
- If the comments file cannot be written while you undo a comment change, you
  can undo it again. Before, the undo was lost (#86).
- A Word build no longer deletes a folder of yours beside the Word file when
  its name starts with `.trazo-` (#86).
- You can edit a figure or table caption that follows an inline `<!--` or
  stands between two LaTeX-style quotes, and a table caption that starts with
  code shows whole in its editor (#86).
- Clicking a paragraph finds its source in a file with an unfinished
  `!include` line, and no longer opens an example inside a code block (#86).
- The `@` menu shows the title and year of every valid BibTeX entry, such as
  one with a year without braces or a title over several lines, and ignores
  commented-out lines (#86).
- An edit to the text right under a heading that is underlined with dashes
  shows as pending. Before, the preview took the two for a table and accepted
  the edit by itself (#86).
- In a file with Windows line endings, a new simple table is no longer part of
  the pending edit beside it, and a table note is saved with the file's own
  line endings (#86).
- When a table or diagram save keeps text that another program wrote at the
  same moment, trazo says where it kept it (#86).
- `trazo review word` counts a passage moved with Track Changes once (#86).
- On Windows, the preview tries again when the browser is reading the page
  that a build replaces, instead of showing a build error (#86).
- `trazo agents` and `trazo update` no longer replace a skill you wrote in
  `.claude/skills` or `.agents/skills` that has the name of one trazo copies
  there. They stop and tell you to move yours to `.trazo/skills` or rename it.
  They also accept a skill copy that is a link to another one (#87).
- The Word file no longer loses the rest of the manuscript after a list of
  abbreviations followed by a line that starts with code in triple backticks.
  After such a line, values and includes are filled in, and paragraphs and
  captions can be edited in the preview. trazo now takes as code blocks the
  ones Pandoc does, so a fence that nothing closes is text (#87).
- A list of abbreviations is found when the text before it shows `<!--` as
  code, and one with another abbreviations heading inside it no longer cuts
  into the next section (#87).
- A file in `tables/specs` whose name is no table label, such as
  `cohorts copy.json`, no longer stops every build (#87).
- An `!include` line with two spaces before the path works in the preview and
  in `trazo abbreviations check` (#87).
- A paragraph that opens with a citation and a colon, such as
  `[@smith2020]: said`, stays on the preview page and can be edited (#87).
- When the values file is damaged, for example after a merge conflict, trazo
  names the file and the command that builds it again (#87).
- With `linkReferences: true`, a reference to a figure or table of another
  document is plain text in Word, not a link to a page readers do not have
  (#87).
- `[browser] chrome` can be a path inside the paper, also for the Claude and
  ChatGPT apps (#87).
- The submission check notices a changed image with a space in its path, counts
  a placeholder once when a declaration includes its file, and shows the error
  in the Abbreviations field when a value is unknown (#87).
- `trazo abbreviations check` reports metadata it cannot read, instead of
  calling an abbreviation of the abstract unused (#87).
- On a separate title page, an ORCID pasted as `http://orcid.org/...` or
  `orcid.org/...` links to the author's record (#87).
- `TRAZO_CHROME` and `[browser] chrome` accept a command name such as
  `google-chrome` for every export. When the Chrome they name does not exist,
  setup says so instead of reporting that Chrome was found (#87).
- Two setups started at the same time, for example from Claude and from
  ChatGPT, no longer break each other's download of Pandoc or Chrome (#87).
- Updating a paper with the old folder layout no longer stops halfway when its
  `.gitignore` is not saved as UTF-8 (#87).
- In the diagram editor, the comment box keeps the cursor when the agent
  answers or another comment changes. Before, your next keys could delete the
  selected shape or change the tool (#88).
- The diagram editor does not overwrite a change that an agent or another
  program writes at the moment the editor opens or reloads the diagram. It
  keeps your edit and asks which version to keep (#88).
- Opening a shape's text in the diagram editor and closing it without typing no
  longer changes the text. Non-breaking spaces, as in "5 mm", also stay when
  you edit it (#88).
- When you move between diagrams faster than the server answers, the diagram
  editor shows the one you chose, and a late answer no longer changes another
  diagram (#88).
- In the diagram editor, Undo after a refused save lets the diagram save and
  export again. **Keep mine** and **Load theirs** say when the preview does not
  answer (#88).
- In the diagram editor, a new bend of an arrow goes where the line already
  passes, and double-clicking a bend removes it, as the help says (#88).
- In the diagram editor, a double click on the centre or on a connection point
  of a box opens the box's text (#88).
- In the diagram editor, paste style, a fill or stroke for several shapes, and
  the panel layouts leave locked elements as they are. Deleting every shape in
  a group no longer removes a locked arrow attached to it (#88).
- In the diagram editor, align and distribute no longer move a shape twice when
  its panel or group is selected too, and a group goes to the position you type
  (#88).
- In the diagram editor, dragging the X, Y, W or H label changes the value for
  as long as you drag, and one undo restores it (#88).
- In the diagram editor, a box or panel drawn with Alt stays where you draw it,
  and a shape drawn over a hidden panel no longer joins that panel and
  disappears (#88).
- The diagram editor can ungroup a group together with a group inside it, and
  can select and move shapes whose id is a name such as `constructor` (#88).
- In the diagram editor, you can select and copy the text of a comment, a click
  on a resolved comment opens its thread, and Enter presses the focused button
  (#88).
- In the diagram editor, the stroke list says "Mixed" when the selected shapes
  have different strokes, and short notices no longer end with the word "null"
  (#88).
- The diagram editor says why it cannot start when the design tokens file is
  missing or damaged, and the list of diagrams shows the server's error instead
  of an empty list (#88).
- **New diagram** starts at the widest column of your paper, also when you
  changed the column widths. You can paste a shape into a diagram file that has
  no list of nodes (#88).
- An SVG plot embedded in a diagram panel keeps its look: gradients and clips
  referenced with quotes, and style rules that name the plot's own class or an
  id, as R's svglite writes them (#88).
- An embedded SVG that gives its size in mm, cm, pt or inches and has no
  `viewBox` is drawn whole. Before, it was enlarged and cropped (#88).
- A labelled arrow between two boxes that touch no longer stops the whole
  diagram from being drawn, checked or exported (#88).
- `trazo diagram patch` with `"cascade"` leaves the shapes of a removed panel
  where they were on the figure, and removes the arrows of a group with its
  last shape (#88).
- `trazo diagram patch` and `trazo table patch` say that the operations file
  cannot be read when it is not UTF-8, for example when older PowerShell saved
  it (#88).
- `trazo diagram render` refuses a `--dpi` that is not above 0. Before, `--dpi
  0` reported ok and wrote no picture (#88).
- `trazo diagram export --all` exports a diagram whose file name has letters
  outside ASCII, such as `año.json`, and the title inside the PDF is correct
  for names with parentheses (#88).
- A line break at the end of a name, an id or a path in a diagram's file is an
  error in the first check (#88).
- When a diagram changed on disk, the answer to "Load theirs" or "Keep mine"
  can no longer reach another diagram or discard what you typed while waiting
  (#88).
- Undoing a change while the server was refusing it saves the rest of your
  edits. Before, the page stayed at "Not saved" (#88).
- `trazo diagram patch` refuses to remove a shape while a locked arrow is
  attached to it or to its emptied group (#88).
- Styles of an embedded plot that name an escaped id, the plot's own id or an
  attribute with `#` or a comma keep working (#88).
- Dragging a number's label is one step to undo, also with a pause in the drag
  (#88).
- Editing one paragraph of a text in a diagram leaves the others as they were,
  also empty ones (#88).
- A tokens file without its sections shows the error in the diagram editor.
  Before, the page stayed at "Loading" (#88).
- A table cell with an emoji such as ⚠️, or with an invisible character pasted
  from another program, no longer merges the columns of its row in the page and
  in Word (#89).
- Table text such as "(1) OLS" or "a. Low" is published as you wrote it.
  Before, it became a numbered list, and in Word the number was no longer part
  of the text (#89).
- NaN or Infinity in a table's data is an error that names the record and the
  field. Before, the table printed "nan" and could show it in bold as the best
  result (#89).
- In the table editor, the question about where a renamed label applies closes
  when you open another table. Before, answering it there saved the new label
  in the wrong table (#89).
- In the table editor, a label that you type back to its old text right after a
  rename is saved (#89).
- In the table editor, after you close the notice that a table changed
  elsewhere, any further edit shows it again and says "Not saved". Before, the
  edit looked accepted and was lost (#89).
- In the table editor, a double click on **Create table** makes one table, and
  sending a comment twice in a row sends it once. In a table typed by hand, two
  quick clicks on **+ Row**, **+ Block**, **+ Column** or the decimals buttons
  count as two (#89).
- Undoing the creation of a table also deletes its rendered file, so a chapter
  that includes it can no longer publish it, and the table editor opens another
  table instead of showing an error (#89).
- The table editor no longer reloads every second while a table's spec or data
  file has an error, and shows the table again once it is repaired (#89).
- The table editor opens by itself once the preview server answers again.
  Before, it could stay on "Loading…" (#89).
- When the comments of a table cannot be loaded, the **Comments** tab of the
  table editor says so and tries again. A new comment no longer points at a
  column or row that was just deleted (#89).
- A table made with **New table** no longer takes the label of a table already
  in your documents, which stopped the next page build with "Duplicate label"
  (#89).
- `trazo table patch` can rename a value that contains a dot, for example with
  the path `maps.site.St. John`. It refuses a path that cuts the name of a
  field with a dot, and says what to set instead (#89).
- `trazo table check` warns when `rows.order` names a field that is not a row
  key, because that order has no effect. Removing a row key in the table editor
  also removes its order (#89).
- `trazo table new --data` refuses a data file without records, and gives every
  column a valid id of its own (#89).
- `trazo table describe` prints the errors of a table typed by hand, not only
  how many there are (#89).
- In the table editor, a table's note is shown as plain text, not as a warning,
  and the table's number is updated as soon as the document is built (#89).
- In the table editor, what you type while the page waits to open another table
  is saved, and a comment being sent no longer stops or clears the same comment
  on another table (#89).
- Quick clicks in the table editor add up while an earlier edit is still being
  saved: moves, new rows and columns, row keys, values shown and rules (#89).
- The notice of a failed save in the table editor closes when you save that
  field again, or make an edit after the notice appears. A refused field keeps its
  error until you correct it (#89).
- If your last edit in the table editor cannot be saved, opening another table
  keeps the page and tells you. Before, the edit was lost (#89).
- `trazo table patch` refuses a path such as `maps.site.name.A` when two fields
  fit it. The shared file also takes the whole `maps` (#89).
- With the Auto theme, the selection outline of the diagram editor follows the
  system when it switches between light and dark (#90).
- The button that confirms **Make editable** has the accent colour, like the
  main button of the other questions, and keeps a readable label under the
  pointer (#90).

### Removed

- The `add-reference`, `paper-values`, `paper-table-generation` and
  `diagram-authoring` skills, and most of the paper's `AGENTS.md`. Agents did
  those jobs equally well without them. Ask for a reference, a number, a table
  or a diagram in your own words, as before.
- Web addresses of the preview that none of its pages used:
  `/__table-comments`, `/__table-status`, `/__diagrams/comments`,
  `/__diagrams/status` and `/__diagrams/cancel-export` (#80).
- The copy of the preview drawn inside the chat (the MCP Apps view), with its
  two extra tools. The Claude and ChatGPT plugins already had it turned off:
  the preview opens in the browser, as before (#82).
- Fields that no page read in the replies of the preview's `/__catalog` and
  `/__workspace` (#86).

### Upgrade notes

- `trazo update` removes the four skill copies. To keep one, copy its folder
  from `.claude/skills/` to `.trazo/skills/` before you update.
- If you edited `AGENTS.md`, the update writes the new one as `AGENTS.md.new`:
  keep the rules you added and delete the rest.
- If a build now stops at `paths.reference_doc`, correct the path in
  `trazo.toml`, or delete the line to use trazo's own Word styles.
- Only if a script of yours calls the preview's web addresses: read comments
  from `/__review?scope=table` or `/__review?scope=diagram`, change them by
  sending `"scope": "table"` or `"scope": "diagram"` to `/__review`, and read
  the state from `/__workspace`. `/__build-docx` now needs the document in
  `doc`. For the options `exports=1` and `force`, run
  `trazo diagram check NAME --exports` and `trazo diagram export NAME --force`.
  The lists of diagrams and embedded charts and the reply to a diagram save no
  longer include the fields no page read (#80).
- `trazo update` replaces the paper's `.gitignore` if you never edited it, so
  files that git hid until now, such as logs, databases or large downloads, may
  show up. Run `git status` before your next `git add -A`, and add a line to
  `.gitignore` for each file you do not want to save. If you had edited the
  file, the new version arrives as `.gitignore.new` (#81).
- A paper created without the example keeps its old table labels. If its tables
  show "Group A" and "Group B" where your data says A and B, delete the `group`
  entry under `maps` in `tables/specs/_shared.json` (#81).
- If a paper already shows a figure, table or equation at the end of a chapter
  as a pending deletion that nobody made, accept that edit once to clear it.
  Do not reject it (#86).
- The part that draws the diagrams changed, so every diagram export is out of
  date once. Run `trazo diagram export --all`, or build the paper. A diagram
  without an embedded plot keeps the same picture (#88).
- If your analysis script writes missing results as NaN in
  `tables/output/data`, write `null` instead: the table check and the build now
  stop with an error (#89).
- If a table has `maps` entries for whole numbers and shows that field as an
  ordinary column, its cells change from the number to the label at the next
  build. Remove the entry to keep the number (#89).

## v1.3.0 (2026-12-04)

Write and review your paper on the preview itself, with tracked changes, tables typed by hand and coauthor edits brought back from Word.

### New

- Write directly on the preview's text, with no Markdown in sight. Click a
  paragraph, a list item or a heading and type: leaving it saves your words
  to the Markdown, Esc discards what you typed since the last save and
  "Saved" appears by the build status. Citations, numbers from your data,
  formulas, code and images stay locked. Enter breaks a paragraph or opens a
  new one, Backspace at its start joins the one before, and blank lines in a
  paste make paragraphs. Select text and press ⌘B or ⌘I, or B or I in the
  selection bar, to toggle bold and italic. While you write, ⌘Z takes back
  your typing and then Enter, Backspace and styles, one at a time, and
  ⌘⇧Z does them again. `@` opens a list of your references,
  figures, tables and values. If trazo cannot place a change exactly in the
  Markdown, it saves nothing, keeps your text and asks what to do (#20,
  #21, #22, #23, #24, #25).
- The preview marks what changed in your text since you last reviewed it,
  like tracked changes: inserted words in green, deleted ones struck
  through, new paragraphs with a bar. Click a mark to accept or reject it,
  or use **Edits** above the page to step through them or take them all at
  once. Your own saves from the preview are accepted as you make them.
  Works without git (#16).
- Tables typed by hand: **+ New table** in the table editor makes a table
  that is not computed from your data, empty or pasted from Excel, Word or
  Sheets, and adds it to the section you choose. Type in its cells, add rows
  and columns, and format text; it goes to Word like any table (#17).
- **Make editable** on a Markdown table turns it into a table typed by hand,
  with its caption, note and cross-references. A table that would lose
  something says why and keeps **Edit source** (#18).
- The Comments list groups comments by the section their text is in now,
  with a header and a count for each. Click a header to fold it; j and k
  and a click on commented text open a folded section. Comments whose text
  is gone sit under "Not found in the text", and the Figures & Tables view
  groups them by document.
- Bring coauthor edits back from Word: `trazo review word FILE.docx`
  extracts tracked changes, highlights and open comment threads (filtering
  resolved comments and keeping title-block comments), and the new
  `import-word-edits` skill applies them to Markdown without breaking
  citations, `{{v:key}}` values or generated tables.

### Changed

- New papers have a simpler folder layout. Visible folders hold the paper
  and trazo's own files live in a hidden `.trazo/` folder: the launcher is
  `.trazo/trazo` (it was `scripts/trazo`), and the build cache and lock, preview
  comments, diagram styles and fonts, the default Word template and the
  paper's own agent skills moved there too. Analysis code goes in
  `analysis/` (with `build_values.py`), data in `data/raw/` and
  `data/processed/`, author images in `figures/images/`, and everything
  generated in an `output/` folder (`figures/output/plots/`,
  `figures/output/diagrams/`), which git ignores. Sections are named
  `00-abstract.md`, `10-introduction.md`, `20-methods.md` and so on, and
  reviewer replies go in `notes/reviews/` in reports too. References in the
  Word file and the preview are justified.
- The agent has 14 skills instead of 16: the overlapping writing, citation
  and critique skills are gone, and the rest are shorter and answer to
  requests in English and Spanish. Asking to open or close the preview in
  your own words now opens or closes it.
- The preview shows what you saved sooner: leaving a paragraph brings its new
  build in about 0.7 s instead of about 2 s.
- The preview no longer reloads after a save: only the paragraphs that
  changed are replaced, with the paragraph numbers, citations and counts after
  them, so your place, caret and open panels stay. This goes on while you
  write: only the paragraph you are in waits until you leave it. A new
  section or a rebuilt image still reloads the page, and if you were writing
  with nothing unsaved, the caret comes back where it was.
- Saved changes appear sooner in a visible preview, especially in longer papers.
- An open preview asks the server half as often while nothing changes, and
  still shows a saved change as soon as it is built.
- A change saved while the preview is still opening shows at once: its page
  builds before the other documents finish their first build.
- The preview's selection bar tells apart what reaches Word from what does
  not. **Underline**, the reading mark, is now **Highlight** and paints the
  text violet; it still stays out of Word and out of the agent's list, and
  your existing marks show as highlights. While you write, a separator is
  followed by **B**, **I** and the new **U** (⌘U), a real underline that
  reaches Word; each one shows pressed when the selected text already has
  that style.
- ⌘Z in the preview, outside the text, undoes your latest change in the
  document, a comment or a saved paragraph, where before it undid only
  comments (#25).
- Deleting a review comment now removes it for good, after a warning, in
  the preview and in the table and diagram editors. A comment shown in full
  has a trash button, shown when you point at it. Under Resolved, **Select**
  next to the filter lets you tick several comments, or **All**, and delete
  them together. The Deleted list is gone: comments left in it show as
  resolved, so you can delete them too. The agent can delete resolved
  comments when you ask it to (`trazo review delete`) (#14, #40).
- A second click on a resolved comment folds it back to one line (#40).
- The table editor speaks plainly: double-click a header or a row label to
  rename it, change decimals with − and +, add marks (a, *, †) and bold
  cells from a format bar, and ask the agent for new columns, rows or
  numbers with one click. Numbers from your data stay locked, and a cell
  tells you where its number comes from. A label or format that other
  tables or the text also use asks whether to change it in this table only
  or everywhere. Technical settings move under **Advanced** (#15).
- The diagram editor exports the figure on its own a moment after each
  save, so the preview shows what you drew without pressing **Export**.
  Drafts and diagrams with errors are not exported.
- While you write in a paragraph, text marked as deleted stays in place,
  dimmed, instead of disappearing. A click in the next paragraph no longer
  lands somewhere else as the page shifts.
- While edits wait for your review, a banner over the page says how many
  there are, with **Next**, **Reject all** and **Accept all**. Edits the
  agent made minutes apart form a batch: the banner and the **Edits** menu
  list the batches, with their time and sections, to accept or reject one
  alone. **Undo** in the notice, or ⌘Z, takes back the last accept.
- Changes to figures, tables and display equations are no longer marked for
  review: the preview takes them as they are. Their caption text is still
  marked word by word.
- A click on a reference or citation inside a change selects the change;
  **Go to** in its bar, or ⌘-click (Ctrl-click), follows the link.

### Fixed

- Opening the live preview now shows and opens one URL; the diagram editor
  opens from inside the preview instead of being listed as a second `/diagrams`
  address.
- A table saved in the table editor shows in the preview at once in a
  project with its own tables stage; the stage still runs afterwards.
- Correcting a word the agent had just added no longer joins it to the word
  before it, which showed a false change to review.
- A save from the preview no longer stays, now and then, on the page as an
  edit to review instead of your text: a build that read it while it was
  being saved runs again.
- A preview page no longer keeps an older text when a build lands while it
  loads: it reloads to the new one.
- A corrupt manuscript undo history is preserved in a separate file and shown as
  an error. Retrying resumes saving and undoing new changes without repairing
  the old history by hand.
- Broken table data or specs now show an error in the preview and keep the last
  good page. Fixing them refreshes the page, including manuscript edits made meanwhile.
- A build, check or paper update run by the agent that hangs now stops after
  20 minutes with an error, instead of waiting forever.
- A failed table or diagram save keeps the last saved text and its undo history,
  including when a diagram autosave is interrupted.
- The table editor no longer shows "null" under a table without a note (#15).
- A Word file is published only from sources, bibliography, metadata and
  figures that held still while it was built. When one changes mid-build,
  trazo builds it again once; if it changes again, the build fails and keeps
  the earlier Word file. A step or diagram export whose inputs change while it
  runs fails too, and the next build runs it again, instead of reporting
  "up to date" with stale output. Undoing such an edit now rebuilds the file.
- A save from the preview, the table editor or the diagram editor no longer
  overwrites a change that an agent, an editor or a sync app makes to the same
  file while it is saved, on a Mac's APFS disk or Linux's ext4, XFS, Btrfs or
  tmpfs: that version stays in the file, your text is copied to
  `.trazo/review/conflicts/`, and the editor's conflict message says where the
  copy is. On other disks the Source tab says once that a write at the instant
  of saving can still be lost.
- When the preview cannot rebuild for an unexpected reason (a file it cannot
  read, a tables command whose output it cannot decode), it now says so on the
  page instead of claiming "Build OK" or staying on "building..." forever, and
  it rebuilds by itself once the cause is fixed, edits made meanwhile included.
  A table output re-saved in another encoding is flagged as edited by hand and
  rebuilt by the next table render (`trazo table check` no longer crashes on
  it), and closing the headless Chrome no longer leaves it or its temporary
  folder behind.
- A preview, table editor or diagram editor page whose script or stylesheet
  failed to load (seen now and then on Windows) reloads itself once instead of
  staying half started or unstyled; if the file fails again, the page says to
  reload it.
- Nothing trazo runs can hang forever any more, and what it stops leaves
  nothing behind. A build whose Pandoc stalls stops after 10 minutes, a
  metadata read after 1 minute, `uv sync` after 30 minutes and your own build
  steps and commands after 1 hour (`[build] timeout` in trazo.toml), each with
  an error that says what stopped and keeps the earlier Word file. The
  preview's tables command stops after 20 minutes and says so on the page; a
  build running elsewhere no longer freezes the preview (it catches up as soon
  as that build ends), and a table save during one fails after 20 seconds
  instead of waiting. Pandoc that could not finish a page is retried by itself. A build
  whose script leaves a helper program running is no longer reported as
  timed out after 20 minutes, nor stuck "running" in the preview. Stopping
  the preview, Ctrl+C or a cancelled agent call also ends the programs they
  started. `TRAZO_PANDOC_TIMEOUT`, `TRAZO_UV_TIMEOUT` and
  `PREVIEW_TABLES_TIMEOUT` set other limits in seconds.
- A save, build or paper update that is killed (a crash, a forced quit) no
  longer leaves its temporary files behind for good: the next save of the same
  file, or the next Word build, removes them once they are 10 minutes old, and
  new papers' `.gitignore` hides them from git meanwhile. A failed save at the
  undo limit (200 table or diagram changes, 50 manuscript saves) no longer
  drops the oldest undo, and after a failed manuscript save Undo save works at
  once instead of first reporting a changed file. A damaged table or diagram
  undo history is set aside in a separate file, as the manuscript's already
  is, instead of blocking every save. Saves now reach the disk before trazo
  reports them (on a Mac, past the drive's cache for the files you write), and
  a paper update killed midway leaves `.trazo/trazo` executable.
- The word counts no longer fail on a manuscript whose `::: abstract` block
  holds a raw HTML `<header>`; clearing a table note whose closing `:::` line
  ends in a stray carriage return or non-breaking space removes it instead of
  answering "server error"; and a comment change sent without a comment id is
  refused as an invalid request instead of "no comment with id None".
- After a save from the preview, the page waits for the build that has the
  save before it shows it. It could show an older build first, without the
  words you had just written.
- The diagram editor keeps the notice that says where your version was kept
  when another program wrote the diagram during a save. A second notice,
  about inputs it could not read again, could replace it.

### Removed

- The preview's Diff tab, which compared a file with the last git commit:
  the marks in the text replace it (`git diff` still shows it) (#16).

### Upgrade notes

- Run `.trazo/trazo` instead of `scripts/trazo` after `trazo update`. The
  update moves `.build/`, `notes/review/` and the skills in
  `agent-workflows/skills/` into `.trazo/`. Your sections keep their
  names, and the paths your paper already uses (`scripts/build_values.py`,
  `figures/external/`) are written in `trazo.toml` `[paths]`. Files your
  `[paths]` point at stay where they are. If `trazo.toml` does not parse,
  the update stops before it changes anything: fix it and run it again.
- `trazo update` adds the lines that hide trazo's temporary files to
  `.gitignore`; if you changed that file, merge `.gitignore.new` into it.

## v1.2.0 (2026-11-02)

trazo now keeps itself up to date: the agent checks for a new version and installs it for you.

### Changed

- The agent now checks for a new trazo each time you ask it for trazo or
  paper work, and installs it: the plugin first, through the app (the
  Claude app never updated it by itself), then, in a new chat, trazo and
  your paper. It tells you only what changes for you. Ask it to *"update
  trazo"* to check at once (#13).

### Removed

- The version pill in the preview's top bar: it could miss a new release,
  and it could not update the plugin (#13).

### Fixed

- In the ChatGPT app, opening the preview shows it once, in the app's
  browser. Before, some accounts also got a full-screen copy of it (#12).

### Upgrade notes

- In the Claude app, update the trazo plugin by hand this one time: earlier
  versions cannot check for updates. Choose **+** next to the prompt box ›
  **Plugins**, uninstall **trazo**, then add it again from **Browse
  plugins**, and start a new chat; your papers stay as they are. With the
  Claude Code CLI installed, `claude plugin marketplace update trazo` and
  then `claude plugin update trazo@trazo` in a terminal do the same. The
  ChatGPT app updates the plugin when it starts.

## v1.1.0 (2026-11-01)

trazo now runs on Linux, Windows and Intel Macs, and the preview is more reliable.

### New

- The plugin now works on Linux (x64 and ARM) in Claude Code and Codex:
  setup downloads uv, Python and Pandoc into `~/.local/share/trazo`
  (`$XDG_DATA_HOME/trazo` when that is set), and a headless Chrome on x64
  when no Chrome, Edge or Chromium is installed. The session hook and the
  MCP server's launcher now find a Linux install too (#5).
- trazo runs on Windows 10 and 11 (x64; not Windows on Arm) in the Claude
  and ChatGPT desktop apps. Setup installs into `%LOCALAPPDATA%\trazo`,
  with no admin rights, and uses the preinstalled Edge for diagrams and
  PNG and PDF exports. Papers get `scripts/trazo.cmd`, so their commands
  run from PowerShell and cmd too, and a `.gitattributes` that keeps LF line
  endings in a clone on Windows; update a paper with the plugin's
  `paper_update` to get them (#7).
- trazo is now tested on Intel Macs as well as Apple silicon: setup, the
  Word build, diagram export and the preview (#4).
- When setup finishes in a paper's folder and that paper was made with an
  earlier trazo, the agent suggests updating it (#10).

### Fixed

- In the Claude app, `/trazo:open` shows the preview only in the Browser
  pane. Before, it also showed an "Open full screen" card that could not load
  the paper ("IPC not available for MCP tool call") (#8).
- The preview starts at once on a Mac whose network is slow to answer name
  lookups; before, it could give up after 20 seconds with an empty message (#3).
- On a busy computer, moving between pages of the preview no longer fades
  into a blank page before the paper appears (#3).
- Setup and the tools check say when the Chrome they found does not start
  (on Linux, a computer without a desktop's libraries) instead of showing
  it as ready (#5).

## v1.0.0 (2026-10-31)

First public release. trazo turns a paper written in Markdown, with help
from an AI agent, into a Word document ready for coauthors or a journal:

- formatted citations, numbered figures and tables, and cross-references
  that renumber themselves;
- figures made by scripts, a diagram editor, tables computed from data,
  and numbers in the text that come from the data;
- a live preview in the browser to read the paper, leave review comments
  for the agent, edit the text and see what changed;
- skills that teach the agent to write, cite, make figures and tables, and
  review the paper;
- a plugin for the Claude and ChatGPT desktop apps on macOS, with a
  one-step setup that downloads everything it needs.
