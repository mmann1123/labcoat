---
title: Research that has to survive peer review
description: labcoat is a free plugin for Claude Code that keeps AI-assisted research honest. Every number in your paper traces to a script, every citation to a PDF someone read, and every stage ends with an adversarial review.
hide:
  - navigation
---

# labcoat: research discipline for Claude Code { .lc-sr-only }

<div class="lc-hero" markdown>

![labcoat: a long-haired, unimpressed scientist in glasses and a lab coat](assets/labcoat.png)

<p class="lc-tagline">Research that has to survive peer review.</p>
<p class="lc-sub">A free plugin for Claude Code that keeps AI-assisted research honest, from the research question to the replication package.</p>

[Install, step by step](install.md){ .md-button .md-button--primary }
[Quick start](quick-start.md){ .md-button }

</div>

## What it does

You know the one. Long hair, pulled back. Round glasses. Three pens in the coat pocket. Has been in the lab longer than the cluster. You hand over a results table. A long look. No comment. Then one question: *which script made row three?*

labcoat puts that scientist inside your AI assistant. From then on:

- every **number** in the paper is traced to a script and a locked result file;
- every **citation** is traced to a PDF someone actually read, with a quote and a page;
- every **study design** is held to its own best practice: a clean holdout for prediction, stated assumptions for causal work, randomisation and balance for experiments;
- every **stage** ends with an adversarial review.

**If it can't be traced, it doesn't go in the paper.**

## Why you might want it

AI assistants make research faster. They also make quiet mistakes faster: filling missing values with zero, fitting the scaler before the train/test split, citing a paper from its abstract, nudging a result until it matches the claim. Each one looks plausible and sits in a file you won't open until a reviewer does.

labcoat turns each of these into a rule with a code, and checks it every time the assistant edits your paper or finishes a stage:

```
ERROR [N6] BestF: numbers file says 0.871 but labcoat/numbers.json says 0.842; regenerate
WARNING [N4] paper/article.tex:212 result-looking literal(s) ['0.87', '-0.32', '73\\%'] in prose; use a macro
ERROR [C6] paper/article.tex:230 smith2021: claim check says contradicts: "transfer accuracy fell sharply when..."
ERROR [Q1] literature/smith2021.md:14 quote not in smith2021.pdf:
      quoted: "overall classification accuracies exceeded 90%"
      PDF p. 7 (88% alike): "overall accuracies exceeded 90%"
      differs: {+classification}
```

The assistant fixes what it can. Anything it can't fix comes back to you, now rather than in the reviews.

![How labcoat traces a paper: every number goes back through a generated macro and a recorded run to locked data; every citation goes back through a claim check and a briefer with quotes to a PDF on disk.](assets/trace.svg)

## Where to start

<div class="grid cards" markdown>

-   :material-download-circle-outline:{ .lg .middle } **Never used VS Code or Claude Code?**

    ---

    A step-by-step tutorial with screenshots: install VS Code, add Claude Code, sign in, add labcoat, and start your first study. About 20 minutes.

    [:octicons-arrow-right-24: Install, step by step](install.md)

-   :material-rocket-launch-outline:{ .lg .middle } **Already use Claude Code?**

    ---

    Two lines to install, one command to start.

    [:octicons-arrow-right-24: Quick start](quick-start.md)

-   :material-stairs:{ .lg .middle } **Want the big picture first?**

    ---

    Stages, gates, reviews and BLOCKs in plain language, with diagrams.

    [:octicons-arrow-right-24: How labcoat works](how-it-works.md)

-   :material-flask-outline:{ .lg .middle } **What kind of study is yours?**

    ---

    Prediction, causal inference, experiments, measurement and evidence synthesis each get their own checklist of best practice.

    [:octicons-arrow-right-24: Study types](study-types.md)

</div>

## Who it fits

| | Works today | Notes |
|---|---|---|
| **Analysis code** | Python, R | Any script runs through labcoat, which records the commit, seed and environment. |
| **Manuscripts** | LaTeX, Markdown, R Markdown, Quarto | Numbers come in as generated macros or `{{placeholders}}`, never typed by hand. |
| **Word, Google Docs** | Not directly | Write in one of the formats above and convert to .docx at the end with Pandoc or Quarto. |
| **Study types** | Prediction, causal inference, experiments, measurement, evidence synthesis | Citation, number and replication checks apply to any empirical paper. |

## Who writes the paper

You do. labcoat can draft sections, but every number in them comes from a script and every citation from a quote you can check in its PDF, checked twice. You read the claims, you sign the paper, and you disclose AI use the way your venue asks. labcoat makes that statement easy to write: the replication package lists what ran and where each number came from.
