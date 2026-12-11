---
title: Quick start
description: Install labcoat in Claude Code in two minutes and start your first study.
---

# Quick start

For people who already have **VS Code** (or a terminal) and **Claude Code** signed in. If that's not you yet, follow [Install, step by step](install.md) instead.

```mermaid
flowchart LR
  A[VS Code] --> B[Claude Code extension<br/>signed in] --> C[labcoat plugin] --> D["/labcoat-start"]
```

## 1. Install labcoat

=== "VS Code (one click)"

    With VS Code open, click this link. VS Code asks to open it, then Claude Code shows the plugin dialog:

    [Install labcoat in VS Code](vscode://anthropic.claude-code/install-plugin?plugin=labcoat&marketplace=mmann1123/labcoat){ .md-button .md-button--primary }

    Choose **Install for you**, so labcoat works in every folder.

    If the link does nothing, type `/plugins` in the Claude Code chat box, open the **Marketplaces** tab, add `mmann1123/labcoat`, then install **labcoat** from the **Plugins** tab with **Install for you**.

=== "Terminal"

    Paste these two lines, pressing Enter after each:

    ```bash
    claude plugin marketplace add mmann1123/labcoat
    claude plugin install labcoat@labcoat --scope user
    ```

    `--scope user` installs labcoat for every folder. You should see:

    ```text
    ✔ Successfully added marketplace: labcoat (declared in user settings)
    ✔ Successfully installed plugin: labcoat@labcoat (scope: user)
    ```

## 2. Restart Claude Code

- **VS Code:** open the command palette (++ctrl+shift+p++, or ++cmd+shift+p++ on a Mac) and run **Developer: Reload Window**.
- **Terminal:** quit Claude (type `/exit`) and run `claude` again.

## 3. Check it worked

Type `/labcoat` in the chat box. You should see `/labcoat-start`, `/labcoat-lit` and the other stages in the list.

## 4. Start a study

Open the folder for your project (**File > Open Folder** in VS Code), then type:

```text
/labcoat-start
```

labcoat asks how to set up the folder, what you want to study, and what kind of study it is. Then it walks you through [the six stages](stages.md).

!!! tip "Already halfway through a paper?"
    Most people are. Run `/labcoat-start` and choose to **map the existing project**: labcoat proposes moves in a table and you approve them one group at a time, or you add its folders alongside yours without moving anything. Or skip setup and run `/labcoat-audit` to see what fails today. It never moves or overwrites a file without asking.

## Optional extras

**See your stage at all times.** The `labcoat-band` plugin adds a line above the chat box with the study's stage, any blocking review objections, and buttons that put the next step and the commands that fit the stage in the box for you. In the literature stage the next step follows your progress (screen, download, brief, find gaps). Hover over a button to see what it does. It appears only in a folder that has a labcoat study.

```bash
claude plugin install labcoat-band@labcoat --scope user
```

**Check quotes against PDFs.** `lc check quotes` needs a PDF text extractor: `pdftotext` (from poppler) or the Python package PyMuPDF. Most Linux systems have `pdftotext` already; on a Mac, `brew install poppler`; anywhere, `pip install pymupdf`.

## Updating

In VS Code, type `/plugins`, open **Marketplaces** and click the refresh icon next to labcoat, then go back to **Plugins** and click the refresh icon next to labcoat (and labcoat-band, if you have it). In a terminal:

```bash
claude plugin marketplace update labcoat
claude plugin update labcoat@labcoat
claude plugin update labcoat-band@labcoat   # only if you installed the band
```

Then restart Claude Code.
