<p align="center">
  <img src="assets/labcoat.png" alt="labcoat: a long-haired, unimpressed scientist in glasses and a lab coat, pens in the pocket" width="260">
</p>

<p align="center"><em>Research that has to survive peer review.</em></p>

<p align="center">
  <a href="https://github.com/mmann1123/labcoat/stargazers"><img src="https://img.shields.io/github/stars/mmann1123/labcoat?style=flat-square&color=111111" alt="stars"></a>
  <a href="https://docs.claude.com/en/docs/claude-code"><img src="https://img.shields.io/badge/works%20with-Claude%20Code-111111?style=flat-square" alt="works with Claude Code"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT license"></a>
</p>

---

You know the one. Long hair, pulled back. Round glasses. Three pens in the coat pocket. Has been in the lab longer than the cluster. You hand over a results table. A long look. No comment. Then one question: which script made row three?

labcoat puts that scientist inside your AI agent.

From then on:

- every number in the paper is traced to a script and a locked result file;
- every citation is traced to a PDF someone actually read;
- every study design is held to its own best practice: a clean holdout for prediction, stated assumptions for causal work, randomisation and balance for experiments;
- every stage ends with an adversarial review.

**If it can't be traced, it doesn't go in the paper.**

## Why

You have been here:

1. The table in the paper says 0.87. The results file says 0.84. Nobody knows which run made either.
2. A citation supports your claim. You open the paper during revisions. It says the opposite.
3. The model looks great until you find the test set leaked into preprocessing. Or the effect holds until someone asks about the parallel-trends assumption.
4. A reviewer links a paper from three years ago that already did your study.
5. The bibliography has DOIs that point to someone else's work.
6. A reviewer asks for your code. It no longer produces the figures.

None of these come from bad science. They come from long projects, many files, and no one checking. Agents make it faster to produce all of them.

Agents also make choices you never asked for. Fill the missing values with zero. Fit the scaler before the train/test split. Cite a paper from its abstract. Nudge a result until it matches the claim in the abstract. Each one is quiet, confident and plausible, and sits in a file you'll never open until a reviewer does. **labcoat catches the stupid bot choices before they ruin you.**

labcoat turns each one into a rule with a code, and each rule has a test that plants the fault and watches it fire. It was built after one real study hit most of this list ([examples/dogfood-missingness.md](examples/dogfood-missingness.md)).

<p align="center">
  <img src="assets/trace.svg" alt="How labcoat traces the paper. Every number: locked data (N3), a script run with lc run from committed code (R2), prov.Numbers() writing numbers.json (N6, recomputed from source), and a \nBestF macro instead of a typed value (N4). Every citation: a PDF on disk (C4), a briefer with quotes and page numbers (C3, C5), a Crossref-verified .bib entry (C1, C2), and a claim check with quote, page and verdict (C6, C7). Both chains end in the paper, which is checked on every edit." width="100%">
</p>

## What it looks like

You ask your agent to update the results paragraph. labcoat checks the edit before you see it:

```
ERROR [N6] BestF: numbers file says 0.871 but labcoat/numbers.json says 0.842; regenerate
WARNING [N4] paper/article.tex:212 result-looking literal(s) ['0.87', '-0.32', '73\\%'] in prose; use a macro, or % lit-ok: <reason>
ERROR [C6] paper/article.tex:230 smith2021: claim check says contradicts: "transfer accuracy fell sharply when..."
ERROR [P3] E-003 leakage: E-003 is done but this row has no evidence
lc check all: 3 error(s), 1 warning(s)
```

The agent fixes what it can: it regenerates the number from the script, swaps the typed numbers for traced ones, and rewrites the sentence the paper doesn't support. Anything it can't fix comes back to you. You find out now, not in the reviews.

## Quick start

**New to VS Code or Claude Code?** The [step-by-step install tutorial](https://mmann1123.github.io/labcoat/install/) walks through everything, with screenshots. Full docs: **[mmann1123.github.io/labcoat](https://mmann1123.github.io/labcoat/)**.

You need [Claude Code](https://docs.claude.com/en/docs/claude-code), in a terminal or in the VS Code extension, plus Git, Python 3 and Node.js. Install labcoat once and it works in every folder.

**In VS Code**, type `/plugins` in the Claude Code chat box, add the marketplace `mmann1123/labcoat` in the **Marketplaces** tab, then install **labcoat** from the **Plugins** tab with **Install for you**. Or use the terminal:

**1. Open a terminal.** In VS Code: **Terminal > New Terminal** from the menu bar.

**2. Paste these lines, one at a time, pressing Enter after each:**

```
claude plugin marketplace add mmann1123/labcoat
claude plugin install labcoat@labcoat --scope user
```

`--scope user` installs labcoat for every folder. Without it you may get it in one folder only, and `/labcoat-start` then reports that no such command exists anywhere else.

If you use Claude in a terminal, you can instead type `/plugin marketplace add mmann1123/labcoat` and `/plugin install labcoat@labcoat` in the chat, and choose "for you" when it asks where to install.

**3. Restart Claude.** In a terminal, quit and run `claude` again. In VS Code, open the command palette (Ctrl+Shift+P, or Cmd+Shift+P on a Mac) and run **Developer: Reload Window**.

**4. Check it worked.** Type `/labcoat` in the chat box. You should see `/labcoat-start`, `/labcoat-lit` and the other stages in the list.

**Optional: see your stage at all times.** `labcoat-band` adds a line above the chat box with the study's stage, any blocking review objections, and buttons that put the next step and the commands that fit the stage in the box for you. In the literature stage the next step follows your progress (screen, download, brief, find gaps). Hover over a button to see what it does. It appears only in a folder that has a labcoat study. Install it in the terminal, then restart:

```
claude plugin install labcoat-band@labcoat --scope user
```

**Updating.** In the terminal, run these, then restart:

```
claude plugin marketplace update labcoat
claude plugin update labcoat@labcoat
claude plugin update labcoat-band@labcoat   # only if you installed the band
```

The first fetches the new release list; the others install it. If the plugins screen lists labcoat twice, or the stage line disappears, see [If something goes wrong](https://mmann1123.github.io/labcoat/install/#if-something-goes-wrong).

**Starting a new paper?** Run `/labcoat-start` in an empty repo. You get a standard layout, a `question.md` with hypotheses that say what would prove them wrong, and the six stages below.

**Halfway through a paper?** Most people are. Run `/labcoat-start` and choose to map the existing project: labcoat proposes moves in a table and you approve them one group at a time, or you add its folders alongside yours without moving anything. Or skip setup and run `/labcoat-audit` to see what fails today. It never moves or overwrites a file without asking.

## Who it fits

| | Works today | Notes |
|---|---|---|
| **Analysis code** | Python, R | Any script runs through `lc run`, which records the commit, seed and environment. Results become manuscript numbers through `prov` in Python or `prov.R` in R: same calls, same checks. |
| **Manuscripts** | LaTeX, Markdown, R Markdown, Quarto | LaTeX gets `\nBestF` macros; the others use `{{BestF}}` placeholders, filled before you knit. Code chunks are skipped, figures from `include_graphics()` are checked, and inline `` `r x` `` results are flagged because they bypass the trace. |
| **Word, Google Docs** | No | Numbers and citations can't be traced inside them. Write in one of the formats above and convert at the end. |
| **Study types** | Prediction, causal inference, experiments, measurement, evidence synthesis | See [Study types](#study-types). Citation, number and replication checks apply to any empirical paper, whatever its type. |

## Study types

At `/labcoat-start` you pick what kind of study this is, from buttons. Each type comes with a menu of best-practice checks. A small core is always on; the rest you tick or skip per experiment, and you can change your mind later with a recorded reason.

| Type | Always checked | You choose from, for example |
|---|---|---|
| Prediction | a held-out test set, a leakage audit | nested CV, external validation, ablations, calibration |
| Causal inference | a written estimation spec, stated identifying assumptions | a DAG, spatial standard errors, randomisation inference, alternative estimators |
| Experiment | randomisation, balance, intention-to-treat | pre-registration, blocking, manipulation checks, blinding |
| Measurement | an independent reference, design-based accuracy | a second interpreter, an independent product, survey design |
| Evidence synthesis | a documented search, a screening trail | grey literature, citation chasing, GRADE, publication bias |

Each ticked check gets a plan before the experiment runs and evidence after: a run, a file, an audit, a dated registration. `lc check plan` fails a finished experiment whose checks have none. Skipping a recommended check needs a reason (not relevant, not feasible, or reported as a limitation), and limitations flow into the paper's limitations section. `lc types` lists every menu; [docs/reference.md](docs/reference.md#study-types) has them in full.

## Who writes the paper

You do. `/labcoat-draft` can draft sections, but every number in them comes from a script and every citation from a quote you can check in its PDF, checked twice. You read the claims, you sign the paper, and you disclose AI use the way your venue asks. labcoat makes that statement easy to write: the replication package lists what ran and where each number came from.

## Words you'll see

- **Gate:** the check that closes a stage. `lc gate N` refuses while a review has an unanswered BLOCK.
- **BLOCK:** a reviewer objection serious enough to stop the stage. It needs an answer first: fixed, refuted with a check, or stated in the paper as a limitation.
- **Briefer:** a short note on one paper, written from its PDF, with quotes and page numbers.
- **Finding:** a result labcoat has confirmed through an audit. Only confirmed findings go in the paper.
- **Registered spec:** an experiment written down before it runs. Editing it afterwards is flagged.
- **Study type:** what kind of study this is (prediction, causal, experiment, measurement, synthesis). It decides which checks are on the menu.
- **Checklist:** the checks chosen for one experiment, with a plan before it runs and evidence after. `lc check plan` fails a finished experiment's check that has none.
- **Data contract:** a small file describing how one experiment's data was split and preprocessed, so leakage can be checked.

## Six stages, each closed by a gate

<p align="center">
  <img src="assets/stages.svg" alt="The six labcoat stages: 1 Question (/labcoat-start), 2 Literature (/labcoat-lit), 3 Plan (/labcoat-plan), 4 Run (/labcoat-run), 5 Scope (/labcoat-scope), 6 Write (/labcoat-draft), each listing what you decide, what labcoat does and what is checked automatically, and each closed by a gate: self-check, prior-art hunter, design review, blind read, desk-reject editor, Reviewer 2 at strict" width="100%">
</p>

| Stage | Command | Produces | Gate checks |
|---|---|---|---|
| 1 Question | `/labcoat-start` | repository layout, `question.md` (hypotheses with "wrong if"), a question-specific briefer template | self-check: question, study type, refutable hypotheses (review optional) |
| 2 Literature and gaps | `/labcoat-lit` | search log, screening trail, open-access PDFs fetched, a download list for the rest, briefers with quotes and pages, verified `.bib`, `gaps.md` | **prior-art hunter** searches independently for the paper that already did this |
| 3 Experiment plan | `/labcoat-plan` (plan mode) | a design brief you approve, registered specs, a checklist per experiment, data contracts | design review: the type's core checks, confounds, missing baselines, every skipped check's reason |
| 4 Run and confirm | `/labcoat-run` | audits before results, checklist evidence, locked sources, findings ledger, follow-ups | **blind read**: the reviewer sees results, not our findings |
| 5 Scope | `/labcoat-scope` | claims sized to confirmed findings and closest prior work | desk-reject editor |
| 6 Write | `/labcoat-draft` | generated numbers, tables and figures; every citation checked against its PDF, then blind-checked; the study type's reporting checklist; copyedit; clean rebuild; `REPLICATION.md` | Reviewer 2, every check at strict |

`/labcoat-review` and `/labcoat-audit` work at any time, and `lc status` says where things stand. Only `lc gate N` advances a stage, and it refuses while a review has an unanswered BLOCK.

## FAQ

**Will it slow me down?** Yes. So does a desk reject.

**My study isn't prediction. Does this still fit?** Yes. Pick causal, experiment, measurement or synthesis at the start and the leakage checks give way to that design's own: its experiment spec, checklist, surprise checks, reviewer focus, briefer questions, standard figures and reporting guideline.

**Do I have to pre-register?** Only if you tick it. For experiments it is on the menu, not in the core.

**Do I have to use all six stages?** No. `/labcoat-review` and `/labcoat-audit` work on any project, any time. `lite` mode only warns.

**Does it read papers for me?** It fetches the open-access ones and makes a list of the rest. Then someone reads them. No paper is summarized from an abstract or from memory.

**My advisor uses Word.** Send them the PDF. Or render to .docx with Pandoc or Quarto at the end; labcoat only needs the source.

**Why the face?** That is the face of Reviewer 2 reading your Table 3.

## Everything else

Every rule and its code, the `lc` commands for literature search, runs and replication, the hooks, and notes for contributors are in [docs/reference.md](docs/reference.md).

The design borrows from [Ponytail](https://github.com/DietrichGebert/ponytail): one terse always-on skill, a handful of commands, hooks that keep the rules alive through long sessions, and checkers that make the rules hard to skip.

## License

MIT.
