---
title: The six stages
description: A stage-by-stage tutorial for labcoat. What you type, what labcoat asks, what it produces, and what each gate checks, from the research question to submission.
---

# The six stages

Each stage has one command you type in the Claude Code chat box. Claude then asks you questions, does the routine work, and runs the checks. This page covers what to expect at each stage, what you decide, and what has to be true before the gate opens.

![The six labcoat stages, each listing what you decide, what labcoat does and what is checked automatically, and each closed by a gate](assets/stages.svg)

!!! tip "Where am I?"
    Ask Claude *"where are we?"*, or run `/labcoat`. It reports the stage, open BLOCKs and what's next. The optional labcoat-band plugin shows this above the chat box all the time.

---

## Stage 1 · Question { #stage-1 }

<div class="lc-stage" markdown>
**Type:** `/labcoat-start`  
**You decide:** the question, the study type, hypotheses that could fail  
**Gate 1:** a self-check that the question is answerable with your data and design (a review is optional)
</div>

**What happens**

1. **Set up the folder.** labcoat looks at the folder you have open and offers three choices:
    - *New study, standard layout*: for an empty folder. It creates the folders below.
    - *Existing project, map it*: your files stay where they are. labcoat proposes moves only where they remove a real risk (for example, superseded results sitting next to current ones), shows them as a table, and moves nothing without your approval.
    - *Existing project, standard layout alongside*: adds the missing folders and moves nothing.
2. **Your question.** Type it in plain words, or just the area and the data you have. Given an area, labcoat proposes three to five questions, each with the data, the design, the likely contribution and a feasibility note.
3. **Study type.** Pick from buttons. The type decides which best-practice checklist the study is held to. See [Study types](study-types.md).
4. **Hypotheses.** Each one gets a **wrong if:** line naming the result that would refute it. For example: *H1: models trained with simulated cloud gaps transfer better. Wrong if: macro-F1 on the held-out region is not at least 0.03 higher.*

**What you get**

```text
my-study/
├── labcoat/        question.md, decisions.md, the study's state
├── data/raw/       your inputs, listed in MANIFEST.csv
├── literature/     PDFs (not committed) and briefers
├── experiments/    one folder per experiment
├── paper/          the manuscript, with generated numbers, tables, figures
└── src/, pipeline/, models/, notes/, reports/, archive/
```

---

## Stage 2 · Literature and gaps { #stage-2 }

<div class="lc-stage" markdown>
**Type:** `/labcoat-lit`  
**You decide:** what counts as relevant, and which papers to read  
**Gate 2:** the **prior-art hunter** searches independently for the paper that already did your study
</div>

**What happens**

Before anything runs, Claude shows you a short version of the registered design for the experiments it is about to
run: the hypotheses and what would refute them, the inputs, the methods, the compute estimate, and anything changed
since registration. You confirm the run or send it back to planning.

```mermaid
flowchart TB
  subgraph r1 [" "]
    direction LR
    S["Search<br/>OpenAlex, logged"]
    S --> SC["Screen<br/>include / exclude,<br/>with a reason"]
    SC --> F["Fetch PDFs<br/>open access"]
    F --> DL["You download<br/>the rest"]
  end
  subgraph r2 [" "]
    direction LR
    B["Brief each PDF<br/>quotes + pages"]
    B --> BIB["Verified .bib<br/>via Crossref"]
    BIB --> GAP["gaps.md"]
  end
  r1 --> r2
  style r1 fill:none,stroke:none
  style r2 fill:none,stroke:none
```

1. **Search.** Several searches, each logged: the field's ground truth, your question worded several ways, and *the paper that already did this*.
2. **Screen.** Inclusion and exclusion criteria are written down *before* looking at the hits. Every hit gets a decision, and every exclusion names its criterion. This is a PRISMA-style trail you can report.
3. **Fetch.** labcoat downloads every legal open-access PDF it can find. Everything else goes to `labcoat/to_download.md` with the link and the exact file name to save it under. Download those through your library, then tell Claude.
4. **Brief.** One short note per paper, written from the PDF, with verbatim quotes and page numbers. Every quote is checked against the PDF text.
5. **Gaps.** What the literature leaves open, each gap backed by briefers.

!!! warning "What labcoat refuses"
    Summarising a paper from its abstract or from memory, citing a paper with no briefer, and shadow-library downloads.

---

## Stage 3 · Experiment plan { #stage-3 }

<div class="lc-stage" markdown>
**Type:** `/labcoat-plan`  
**You decide:** the design brief, the experiments, the checks you'll add or skip (and why), what result would change your mind  
**Gate 3:** a design review aimed at your study type's weak points (leakage for prediction, untested assumptions for causal, attrition for experiments), confounds and tests that cannot fail
</div>

**What happens**

First, in plan mode, Claude writes a **design brief** in plain language: the problem, the research questions, the
inputs and holdout, the methods compared, each hypothesis with the result that would refute it, what each outcome
would mean, and what is still open. You approve it, or ask for changes, before anything else is written. It is then
saved as `labcoat/design.md`, where you can edit it directly or leave `> comment:` lines for Claude to answer.

Then, for each experiment, Claude drafts a **spec**:

- the hypothesis, and the **result that would refute it**, as a number range on a named metric;
- the unit of analysis, and why this design tests the claim;
- the questions your study type asks of every spec. For prediction: the holdout, the metric and its uncertainty, baselines (a deliberately dumb one and the strongest published one) and confounds. For causal: the estimand, the comparison group, the specification, clustered standard errors, and the placebo or pre-trend test. Experiments, measurement and syntheses have their own (`lc types <type>` lists them);
- what you'll do if the result is positive, negative or null.

Then you build the experiment's **checklist** from your study type's menu, with buttons: core checks are always on, recommended ones are kept unless you give a reason, and optional ones you tick. Each check gets a written plan. See [Study types and checklists](study-types.md).

Finally, once the brief and the specs agree and you have approved the brief, `lc register` **locks** the spec, the brief and the checklist. Editing them later is flagged, so nobody, including you, can quietly move the goalposts.

---

## Stage 4 · Run and confirm { #stage-4 }

<div class="lc-stage" markdown>
**Type:** `/labcoat-run`  
**You decide:** which candidate findings to accept, and the follow-up experiments  
**Gate 4:** a **blind read**: a reviewer who sees the results and code but not your findings says what they show and what else could explain them
</div>

**What happens**

```mermaid
flowchart TB
  subgraph r1 [" "]
    direction LR
    C["Commit code"]
    C --> R["lc run<br/>records commit, seed,<br/>environment"]
    R --> AU["lc audit<br/>before looking<br/>at scores"]
  end
  subgraph r2 [" "]
    direction LR
    L["Lock result files"]
    L --> REP["lc replicate<br/>clean re-run"]
    REP --> F["Finding:<br/>candidate → confirmed"]
  end
  r1 --> r2
  style r1 fill:none,stroke:none
  style r2 fill:none,stroke:none
```

1. **Run.** Every script runs through `lc run`, which refuses uncommitted code and records the commit, seed, inputs, outputs and software environment. Python, R or anything else.
2. **Audit before you look.** For studies with a holdout, `lc audit` checks for leakage between training and test data, preprocessing fitted on the test set, impossible values, unit mismatches and fills the model never saw in training. Fix what it finds *before* looking at the scores.
3. **Lock and replicate.** Result files are locked, so any later change is detected. `lc replicate` re-runs a recorded run in a clean copy at the same commit and compares outputs. A result that doesn't replicate isn't a finding.
4. **Surprise check.** A result better than the literature, a reversed ranking or a suspiciously clean number triggers your study type's surprise checks: a hunt for a leak in prediction, for a post-treatment control or pre-trend in causal work, for differential attrition in an experiment.
5. **Findings.** Each claim enters `findings.md` as a *candidate*, and becomes *confirmed* only when its audit passes. Refuted findings stay in the ledger with the reason.
6. **Evidence.** Each checklist row gets its evidence: a run, a file, an audit, a registration.

---

## Stage 5 · Scope { #stage-5 }

<div class="lc-stage" markdown>
**Type:** `/labcoat-scope`  
**You decide:** the venue, the contributions and how big a claim the evidence allows  
**Gate 5:** a **desk-reject editor**, with the closest prior work in hand, asks why this isn't new
</div>

**What happens**

1. The literature search runs again, since months have passed and new papers appear.
2. **A conversation about framing.** Claude lists the contributions the study can make (A, B, C…), each with the findings it rests on, how it differs from the closest prior work and its main risk, and says which depend on or conflict with each other. It proposes two or three papers combining them, each with a lead, supporting points, what is cut and a working title, and marks the one it recommends. Then two short questions, which you can click or answer in your own words: which contributions to include, and which should lead. From there you shape the title and abstract together until the claim fits the evidence.
3. `scope.md` gets written: the target venue and its limits; each contribution, tied to confirmed findings and gaps; what must **not** be claimed, and why; the planned figures and tables, each with its source and script, starting from the standard ones for your study type (a forest plot for a synthesis, an event-study plot for causal work); and the limitations, starting with every check you declined *as a limitation* in stage 3.

The novelty sentence is sized to the closest prior work: "first X under condition Y", never "first to show Z" when a briefer shows Z.

---

## Stage 6 · Write { #stage-6 }

<div class="lc-stage" markdown>
**Type:** `/labcoat-draft`  
**You decide:** the journal, the skeleton, the prose, and every claim in it  
**Gate 6:** **Reviewer 2** reads the full paper with every check at strict
</div>

**What happens**

1. **The journal and its rules.** labcoat asks which journal the paper is for, or proposes three that publish the closest prior work. It reads the journal's guide for authors and records each rule (word limits, sections, statements, supplement, reference style, extras) with a quote from the page in `labcoat/venue.json`. `lc check venue` then checks the paper against them.
2. **A skeleton, planned first.** In plan mode, labcoat proposes titles, an abstract draft, a contribution ledger (where each contribution is introduced, shown, discussed and limited), and every section with its word budget, framing, paragraph outline, key-finding sentences, figures and tables. Nothing is written until you approve. The skeleton then goes into your manuscript (LaTeX, Quarto, R Markdown or Markdown) with guidance in comments, visible "To write" boxes, figures placed where they are discussed, and a comment above each paragraph showing the numbers it uses.
3. **One section at a time.** `/labcoat-draft results` drafts only Results, from its outline, then runs the checks. Nothing is drafted unasked; the labcoat band offers the next unwritten section.
4. **Generated numbers.** Scripts in `paper/scripts/` produce every number, table and figure from the locked results. The prose uses the generated names (`\nBestF`, `{{BestF}}`), never typed values. `lc numbers` lists them with what each one is; a typed number that looks like a result is flagged as you write, and `lc numbers --replace` swaps it for its name.
5. **Claim checks.** Every citation, in every section, gets a quote from the PDF, a page and a verdict. Sentences the cited paper doesn't support get rewritten or dropped, and sentences that bundle three or more citations get split.
6. **Blind second check.** A fresh checker, who never sees the first verdicts, checks each citation against the PDF again. Disagreements are settled by re-reading the page.
7. **Reporting checklist.** The paper is checked against the reporting guideline for your study type: TRIPOD+AI for prediction, STROBE for observational causal work, CONSORT for experiments, Olofsson et al. (2014) for area and accuracy estimates, PRISMA 2020 for syntheses. Each item is marked reported (with where) or not applicable (with a reason) in `labcoat/reporting.md`.
8. **Copyedit** without touching claims or numbers.
9. **Clean rebuild.** Generated files are deleted and rebuilt from the locked sources, and nothing may change.
10. **Replication package.** `lc package` writes `REPLICATION.md`: the environments, raw inputs and the ordered runs that produce every result.
11. **Reviewer 2**, then `lc gate 6`, which records the submission commit.

---

## Commands that work at any stage

| Command | Use it when |
|---|---|
| `/labcoat` | You want the status, or to switch level (`/labcoat strict`) |
| `/labcoat-review` | You want an adversarial review of the current stage, now |
| `/labcoat-audit` | You want the data and leakage checks on an experiment, or on an existing project |

You can also just talk to Claude: *"what's blocking gate 3?"*, *"why did that check fail?"*, *"reopen stage 2, a reviewer sent a paper we missed"*.
