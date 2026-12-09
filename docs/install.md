---
title: Install, step by step
description: A beginner's tutorial with screenshots. Install VS Code, Claude Code, Python, Node.js and Git, then add the labcoat plugin and start your first study. No programming experience needed.
---

# Install, step by step

This tutorial assumes you have never installed developer tools before. It takes about 20 minutes, most of it waiting for downloads. You only do it once.

```mermaid
flowchart TB
  subgraph r1 [" "]
    direction LR
    A["1 · A Claude plan"]
    A --> B["2 · VS Code"]
    B --> C["3 · Git, Python,<br/>Node.js"]
    C --> D["4 · Claude Code<br/>extension"]
  end
  subgraph r2 [" "]
    direction LR
    E["5 · Sign in"]
    E --> F["6 · labcoat"]
    F --> G["7 · First study"]
  end
  r1 --> r2
  style r1 fill:none,stroke:none
  style r2 fill:none,stroke:none
```

!!! info "What each piece is"
    - **VS Code** is a free editor from Microsoft. Think of it as the desk where your project's files sit.
    - **Claude Code** is the AI assistant. It lives in a panel inside VS Code and can read your files, run your analysis and edit your paper, asking you before it does anything risky.
    - **labcoat** is a plugin for Claude Code. It adds the six research stages, the reviews and the checks.
    - **Git, Python and Node.js** are small tools labcoat uses behind the scenes: Git records each version of your code, Python runs the checks, and Node.js runs the parts that watch every edit. You won't need to use them yourself.

## <span class="lc-step">1</span> Get a Claude plan

Claude Code needs a paid Claude account. The **Pro** plan ($20 a month at the time of writing) is enough to start; heavy users move to Max. A Claude Console (pay-per-use) account also works. See [claude.com/pricing](https://claude.com/pricing). Check whether your university provides Claude Team or Enterprise before you pay.

## <span class="lc-step">2</span> Install VS Code

Go to [code.visualstudio.com/download](https://code.visualstudio.com/download) and click the download for your computer.

<figure class="lc-shot" markdown>
![The VS Code download page with three download buttons: 1 Windows, 2 macOS, 3 Linux](img/vscode-download.png)
<figcaption>Pick your system: <b>1</b> Windows, <b>2</b> macOS, <b>3</b> Linux.</figcaption>
</figure>

=== "Windows"

    Run the downloaded `VSCodeUserSetup-....exe`. Accept the defaults. On the **Select Additional Tasks** screen, tick **Add "Open with Code" action** for files and folders: it lets you right-click a folder and open it in VS Code.

=== "macOS"

    Open the downloaded `.zip` (or `.dmg`) and drag **Visual Studio Code** into your **Applications** folder. Open it from Applications. If macOS asks whether you are sure you want to open an app downloaded from the internet, click **Open**.

=== "Linux"

    Open the downloaded `.deb` (Debian, Ubuntu) or `.rpm` (Fedora) with your software installer, or run `sudo apt install ./code_*.deb` in the download folder.

## <span class="lc-step">3</span> Install Git, Python and Node.js

labcoat's checks are written in Python. Its edit-watching hooks run on Node.js. Git keeps the history that makes every result replayable.

=== "Windows"

    1. **Git:** download **Git for Windows** from [git-scm.com/downloads/win](https://git-scm.com/downloads/win) and run it. The defaults are fine; click Next until it installs.
    2. **Python:** download Python for Windows from [python.org/downloads](https://www.python.org/downloads/) and run it. If the installer shows a checkbox **Add python.exe to PATH**, tick it before clicking Install.
    3. **Node.js:** download the **LTS** Windows installer (`.msi`) from [nodejs.org/en/download](https://nodejs.org/en/download) and run it with the default options.

=== "macOS"

    1. **Git and Python:** open the **Terminal** app (press ++cmd+space++, type *Terminal*, press Enter), type `git --version` and press Enter. If they're missing, macOS offers to install the **command line developer tools**. Click **Install**. This gives you both Git and Python 3.
    2. **Node.js:** download the **LTS** macOS installer (`.pkg`) from [nodejs.org/en/download](https://nodejs.org/en/download) and run it.

=== "Linux"

    Git and Python are usually installed already. In a terminal (Debian or Ubuntu):

    ```bash
    sudo apt install git python3 nodejs
    ```

    labcoat needs Node.js 18 or newer. If `node --version` prints something older, install the LTS version from [nodejs.org](https://nodejs.org/en/download).

!!! tip "Optional: PDF text for quote checking"
    labcoat checks every quote you take from a paper against the PDF itself. For that it needs a PDF text reader: `pdftotext` (part of *poppler*) or the Python package *PyMuPDF*. The simplest way on any system, once Python is installed: open a terminal and run `pip install pymupdf` (on a Mac or Linux, `pip3 install pymupdf`). You can do this later; labcoat tells you when it's missing.

**Restart VS Code** after installing these, so it sees the new tools.

## <span class="lc-step">4</span> Install the Claude Code extension

In VS Code, click the **Extensions** icon in the left bar (or press ++ctrl+shift+x++, ++cmd+shift+x++ on a Mac) and search for **Claude Code**.

<figure class="lc-shot" markdown>
![The VS Code Extensions view searching for Claude Code. The first result, Claude Code for VS Code by Anthropic with a verified check mark, is highlighted.](img/vscode-extensions-search.png)
<figcaption><b>1</b> Extensions icon. <b>2</b> Search for <i>Claude Code</i>. <b>3</b> Pick <b>Claude Code for VS Code</b> by <b>Anthropic</b>, with the blue verified check mark.</figcaption>
</figure>

!!! warning "Pick the one made by Anthropic"
    Several look-alike extensions use the same name and a similar orange logo. The real one is published by **Anthropic** with a verified check mark and links to anthropic.com.

Click it to open its page, check the publisher, and click **Install**.

<figure class="lc-shot" markdown>
![The Claude Code for VS Code extension page, with the publisher Anthropic and the Install button highlighted](img/vscode-claude-extension.png)
<figcaption><b>1</b> Publisher: Anthropic, anthropic.com, verified. <b>2</b> Install.</figcaption>
</figure>

When it finishes, a **Spark** icon appears in several places. Any of them opens Claude Code:

<figure class="lc-shot" markdown>
![VS Code after installing Claude Code: a Spark icon in the left bar, a Spark icon at the top right of the editor, an Open Claude Code button in the right panel, and Claude Code in the status bar](img/vscode-claude-installed.png)
<figcaption><b>1</b> Spark icon in the left bar (your list of conversations). <b>2</b> Spark icon above an open file. <b>3</b> <b>Open Claude Code</b>. <b>4</b> <b>✻ Claude Code</b> in the status bar at the bottom right.</figcaption>
</figure>

## <span class="lc-step">5</span> Sign in

Open Claude Code. The first time, it asks how you want to sign in:

<figure class="lc-shot" markdown>
![The Claude Code sign-in panel, with the Claude.ai Subscription button highlighted](img/vscode-claude-signin.png){ width="380" }
<figcaption><b>1</b> Choose <b>Claude.ai Subscription</b> if you have Pro, Max, Team or Enterprise. Use <b>Anthropic Console</b> only if you pay per use through the Console.</figcaption>
</figure>

Your browser opens. Log in to Claude and click **Authorize**, then return to VS Code. The panel now shows a chat box at the bottom.

## <span class="lc-step">6</span> Install labcoat

Make sure VS Code is open and signed in, then click:

[Install labcoat in VS Code](vscode://anthropic.claude-code/install-plugin?plugin=labcoat&marketplace=mmann1123/labcoat){ .md-button .md-button--primary }

Your browser asks to open VS Code: allow it. Claude Code opens its **Manage plugins** dialog on labcoat. It asks first to add the labcoat marketplace (the place the plugin comes from): agree. Then choose where to install:

- **Install for you** ← choose this one. labcoat then works in every folder.
- Install for this project: shared with collaborators through the project's settings.
- Install locally: only you, only this folder.

!!! note "Screenshot to come"
    The plugin dialog with the three install choices.

??? question "The link didn't open anything"
    Some browsers block links to apps. Do it by hand instead:

    1. In the Claude Code chat box, type `/plugins` and press Enter. The **Manage plugins** dialog opens.
    2. Open the **Marketplaces** tab, type `mmann1123/labcoat` and add it.
    3. Open the **Plugins** tab, find **labcoat**, click **Install** and choose **Install for you**.

??? question "I prefer the terminal"
    In VS Code choose **Terminal > New Terminal** from the menu bar. This needs the standalone `claude` command, which you get from [the Claude Code setup page](https://code.claude.com/docs/en/setup). Then paste these lines one at a time, pressing Enter after each:

    ```bash
    claude plugin marketplace add mmann1123/labcoat
    claude plugin install labcoat@labcoat --scope user
    ```

    You should see:

    ```text
    ✔ Successfully added marketplace: labcoat (declared in user settings)
    ✔ Successfully installed plugin: labcoat@labcoat (scope: user)
    ```

**Then reload VS Code:** press ++ctrl+shift+p++ (++cmd+shift+p++ on a Mac), type **Reload Window**, and press Enter.

### Check it worked

Type `/labcoat` in the Claude Code chat box. A list appears with `/labcoat-start`, `/labcoat-lit`, `/labcoat-plan` and the other stages.

!!! note "Screenshot to come"
    The chat box with `/labcoat` typed and the list of labcoat commands.

## <span class="lc-step">7</span> Start your first study

1. Make an empty folder for the project, for example `Documents/my-study`.
2. In VS Code choose **File > Open Folder** and pick it. If VS Code asks **Do you trust the authors of the files in this folder?**, click **Yes, I trust the authors**: it is your own folder.
3. Open Claude Code and type:

    ```text
    /labcoat-start
    ```

labcoat then talks you through stage 1:

1. **How to set up the folder.** For an empty folder, pick **New study, standard layout**. labcoat creates folders for data, literature, experiments and the paper, and starts a Git history.
2. **What you want to study.** Type your research question, or just the area and the data you have. If you give an area, labcoat proposes three to five candidate questions with the data and design each would need.
3. **What kind of study it is:** prediction, causal inference, experiment, measurement or evidence synthesis. Each type comes with its own checklist. See [Study types](study-types.md).
4. **Hypotheses that can fail.** Each hypothesis gets a *wrong if* line naming the result that would refute it.

!!! note "Screenshot to come"
    The study-type question with its answer buttons.

From there, [The six stages](stages.md) explains what each stage asks of you.

!!! tip "Keep an eye on where you are"
    The optional **labcoat-band** plugin shows the current stage above the chat box, with buttons for the next step. Install it the same way, using this link: [Install labcoat-band](vscode://anthropic.claude-code/install-plugin?plugin=labcoat-band&marketplace=mmann1123/labcoat).

## If something goes wrong

??? failure "`/labcoat` shows nothing in the chat box"
    Reload the window (++ctrl+shift+p++ → **Reload Window**). If it's still missing, type `/plugins`, check that labcoat is listed under installed plugins and switched on, and that it says *user* (installed for you) rather than one folder.

??? failure "labcoat is listed twice under installed plugins"
    One copy says *Scope: user* (installed for you, in every folder) and the other *Scope: project* (installed for one folder only, usually from an earlier install). In that folder the project copy can be the one that runs, so it may be an older version. Remove it from a terminal opened in that folder:

    ```bash
    claude plugin uninstall labcoat@labcoat --scope project
    ```

    This removes the `labcoat@labcoat` line from that folder's `.claude/settings.json`; commit the change if the folder is a git repo. Then reload the window.

??? failure "The stage line above the chat box is missing"
    It appears only in a folder with a labcoat study (a `labcoat/` folder with `state.json`), and hides while Claude is asking you a question. If it is still missing, type `/plugins` and check that **labcoat-band** is listed and switched on. If it is not listed, install it again in a terminal and reload the window:

    ```bash
    claude plugin install labcoat-band@labcoat --scope user
    ```

??? failure "An error mentions `node` or says a hook failed"
    Node.js is missing or VS Code started before you installed it. Install Node.js (step 3), then quit VS Code completely and open it again.

??? failure "An error mentions `python` or `python3`"
    Python is missing or not on the PATH. On Windows, run the Python installer again and tick **Add python.exe to PATH**. Then restart VS Code.

??? failure "labcoat says the code isn't committed, or Git isn't found"
    labcoat records which version of your code produced each result, and that needs Git. Install Git (step 3) and restart VS Code. If you created the folder before installing Git, ask Claude: *"initialise git in this folder"*.

??? failure "The sign-in screen keeps coming back"
    Reload the window. Check your plan too: Claude Code is not included in the free Claude plan. It needs Pro or higher, or a Console account.

## Updating labcoat

Every so often, type `/plugins` in the chat box, open the **Marketplaces** tab and click the refresh icon next to labcoat. Then open the **Plugins** tab and click the refresh icon next to labcoat, and next to labcoat-band if you installed it. Then reload the window.

Or, in a terminal:

```bash
claude plugin marketplace update labcoat
claude plugin update labcoat@labcoat
claude plugin update labcoat-band@labcoat   # only if you installed the band
```
