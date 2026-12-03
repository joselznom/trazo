<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/svg/trazo-wordmark-white.svg">
    <img alt="trazo" src="brand/svg/trazo-wordmark.svg" width="280">
  </picture>
</p>

<p align="center">
  <b>Write your paper in plain text with an AI agent.<br>
  Get a Word file with formatted citations, numbered figures and tables,
  and numbers that come from your data.</b>
</p>

<p align="center">
  For researchers · Works in the Claude and ChatGPT desktop · Free and open source
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#your-first-paper-in-5-minutes">Your first paper</a> ·
  <a href="#questions">Questions</a> ·
  <a href="#problems">Problems</a>
</p>

<p align="center">
  <img alt="The trazo preview: the paper in the middle, its sections on the left and a review comment for the agent on the right" src="docs/images/preview.png" width="900">
</p>

## What you get

trazo is for writing a scientific paper or a report, with an
AI agent at your side. You write the text in plain files and talk to the
agent in the Claude or ChatGPT app; trazo does the bookkeeping. Add a
figure, cite a new paper or update your data, and the numbers, references and cross-references in the Word
file follow along, with nothing to fix by hand.

Along the way you get:

- **A Word file you can send** to coauthors or a journal, with formatted
  citations, numbered figures and tables, and cross-references that
  renumber themselves.
- **A live preview** where you read the paper as it will look, leave
  comments for the agent on any sentence, write on the page itself and
  see what changed since your last version.
- **Figures and tables made from your data**, a diagram editor, and numbers
  in the text that are computed from the data instead of typed.
- **An agent that knows academic writing**: it drafts sections, adds and
  checks references, makes figures and tables, reviews the paper as a peer
  reviewer would and helps you answer the reviewers.

## Install

You need a Mac or a Windows PC and either the [Claude desktop app](https://claude.com/download)
or the [ChatGPT desktop app](https://chatgpt.com/download). On Linux, use Claude Code or
Codex in a terminal and follow
"Install from a terminal" below.

> [!IMPORTANT]
> Both apps need git to add the plugin. On a Mac that has never had
> developer tools, open the Terminal app, run `xcode-select --install` and accept
> Apple's dialog. 
> On Windows, install [Git for Windows](https://git-scm.com/downloads/win).

### Claude app

1. Open the **Code** tab and start a local session.
2. Choose **+** next to the prompt box, then **Plugins** › **Browse
   plugins** › **Add plugin** › **Add marketplace**, and enter this repo
   (`https://github.com/joselznom/trazo`).
3. Select **trazo** and add it. The app warns you that the plugin runs a
   local server on this computer; that is expected.
4. Start a new chat and ask the agent to *"set up trazo"*.

### ChatGPT app

1. Go to **Plugins** › **Add** › **Add a marketplace**, and enter the source
   `https://github.com/joselznom/trazo` with Git ref `main`.
2. Install **trazo** from that marketplace.
3. Start a new chat and ask the agent to *"set up trazo"*. When the app
   asks, allow the setup command and trust trazo's hook.

<details>
<summary>Install from a terminal</summary>

```bash
claude plugin marketplace add joselznom/trazo
claude plugin install trazo@trazo

codex plugin marketplace add joselznom/trazo
codex plugin add trazo@trazo
```

Then ask the agent to set up trazo, as above.

</details>

## Your first paper in 5 minutes

The best way to work is one paper per project: a folder you open in the
app, with your experiment's data inside or next to it. That way the agent can read
your data when it makes figures, tables and the numbers in the text.

1. **Create the paper.** Ask the agent something like *"create a new paper
   called 'My study' in Documents"*. It asks you three things:

   | Question | Answer |
   |---|---|
   | Kind | Article (for a journal: submission files and checklist) or report |
   | Example paper | Yes for sample text, data, a figure, a diagram, a table and a citation; no for empty sections |
   | Title | The paper's title; you can change it later |

2. **Open it as a project.** Open the new folder in the app.
3. **Open the preview.** Ask the agent to open the preview (`/trazo:open`).
4. **Review and edit.** Select a sentence, choose **Comment** and write
   what should change, then ask the agent to answer your comments
   (or `/trazo:comments`). To change the text yourself, click it in the
   preview and type: leaving the paragraph saves it to the Markdown.
   Citations, numbers from your data and formulas stay locked, and `@`
   inserts a reference, a figure, a table or a value. The preview's
   **Source** tab and any text editor still work for the Markdown itself.
5. **Get the Word file.** In the preview, click **Export** and choose the
   full document (**Full manuscript** in an article, or press ⌘B), or ask
   the agent to build the Word files.
   They are saved in the paper's `output/` folder.

To keep versions you can go back to, ask the agent to make the folder a
git repository. The preview's **Diff** tab then shows what changed since
the last saved version.

### What is in a paper's folder

Each paper is an ordinary folder on your computer. You will mostly work in
three places: `data/` for your files, `manuscript/` for the text, and
`output/` to pick up the Word file. The agent keeps the rest up to date.

| Folder | What it holds | Who works there |
|---|---|---|
| `manuscript/` | The text: numbered Markdown sections in `main/` (`00-abstract.md`, `10-introduction.md`...), and title, authors and keywords in `metadata.yaml` | You and the agent |
| `data/` | `raw/` for original datasets, `processed/` for cleaned data, and `values.json` for computed prose numbers | You add raw data; scripts compute the rest |
| `analysis/` | Study analysis scripts and `build_values.py` | You and the agent |
| `figures/` | `scripts/` (plots), `diagrams/` (JSON), `images/` (your photos) and `output/` (generated) | Mostly the agent; diagrams also in the diagram editor |
| `tables/` | `scripts/` (numbers), `specs/` (formatting) and `output/` (generated) | Mostly the agent; formatting also in the table editor |
| `bibliography/` | Your references (`references.bib`, which Zotero can export) and citation styles (`csl/`) | Mostly the agent |
| `templates/` | Optional Word style templates (`.docx`) from your journal | You or the agent, when a journal provides one |
| `notes/` | `decisions.md`, `ideas.md` and `reviews/` (responses to reviewers) | You and the agent |
| `output/` | The Word files, ready to send | Nobody: they are rebuilt every time, so do not edit them |

Trazo's own internal files (launcher, build cache, preview review state,
default Word template, diagram styles and fonts) stay hidden in `.trazo/`.
The paper's own `README.md` opens with the full folder map and guide.

## Questions

- **Is it free?** Yes, trazo is free and open source. The agent runs on
  your Claude or ChatGPT account, within that plan's limits.
- **Do I need to know Markdown?** It helps. The agent writes most of the
  text, but knowing the basics (headings with `#`, *italics* with `*`,
  **bold** with `**`, lists with `-`) lets you make small changes
  yourself.
- **My coauthors only use Word. Is that a problem?** No, send them the
  Word file. When they return it with Track Changes, comments or edits,
  give the `.docx` to the agent and ask it to apply their changes back into
  the Markdown (it uses `trazo review word` and keeps your citations,
  computed values and tables intact).
- **Can I use my journal's citation style and Word template?** Yes, ask
  the agent, for example *"use the citation style and Word template of
  &lt;journal&gt;"*. 
- **Where do my files live?** In the paper's folder on your computer (see
  [What is in a paper's folder](#what-is-in-a-papers-folder)). The preview
  is a page served by your own computer.
- **Does it work on Windows or Linux?** Yes. On Windows 10 and 11 (x64;
  not Windows on Arm), in the Claude and ChatGPT desktop apps. On Linux, in
  Claude Code or Codex in a terminal, on x64 or ARM.
- **How do I uninstall it?** Remove the plugin from the app; your papers
  stay as they are.
  - Claude app: **+** next to the prompt box › **Plugins**, select
    **trazo** and uninstall it.
  - ChatGPT app: **Plugins**, select **trazo** and uninstall it.
  - From a terminal: `claude plugin uninstall trazo@trazo` or
    `codex plugin remove trazo@trazo`.

## Update

The agent checks for a new trazo each time you ask it for trazo or paper
work, and installs it for you: first the plugin, then, in a new chat, trazo
and your paper. Your writing stays as it is. To check now, ask it to
*"update trazo"*.

trazo asks GitHub for the latest version (one small request, no data about
you or your paper). If the agent cannot update the plugin itself, it tells
you how: in the ChatGPT app, quit and reopen it; in the Claude app, update
trazo in the plugin settings.

## Problems

When something goes wrong, first ask the agent to *"check trazo"*: it runs trazo's doctor and
says what is missing and how to fix it.

| What you see | What to do |
|---|---|
| The agent has no trazo tools | Ask it to set up trazo, then start a new chat |
| "trazo is not set up on this computer" | Ask the agent to set up trazo |
| "this paper pins trazo vX, but trazo vY is set up here" | Ask the agent to update the paper |
| The preview does not appear in Claude | Click **Browser** in the toolbar to show the pane |
| "Chrome not found" | Ask the agent to set up trazo; it downloads a headless Chrome |

Still stuck? [Open an issue](https://github.com/joselznom/trazo/issues)
with the message and what you asked the agent.

## Contributing and licence

How the repository works, how to test a change and how to make a release
are in [CONTRIBUTING.md](CONTRIBUTING.md).

trazo is under the [MIT licence](LICENSE). The project template in
`template/` is under [MIT No Attribution](LICENSE-template), so papers made
from it need no licence notice.
