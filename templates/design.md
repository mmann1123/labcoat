# Design brief

<!-- Written by /labcoat-plan from question.md and the experiment specs, before lc register. It is the plain-language
account of the study the user approves before anything runs, so it adds no decision the specs do not hold.
The user edits this file directly or leaves comment lines starting "> comment:"; Claude answers each, folds the
answer into the text, and deletes the comment. lc register records this file's sha (design_sha) on each experiment it
registers; editing the brief after that is flagged by lc check state (S6), like a changed spec.

Sections, in order:

## The problem
What goes wrong in practice, what earlier work showed, and what this study asks. Say if it is separate from other work.

## Questions
SQ1, SQ2, ... from question.md, one line each.

## Inputs
The data, its unit of analysis, the split or holdout, and anything excluded to stop leakage.

## Methods
What is compared (models, treatments, remedies) and why each is there. Corruptions, interventions or conditions applied,
and to which split. The metric and how the uncertainty interval is built.

## Hypotheses
One per H-id, fixed before any run:
- H1: the claim. Tested on: experiment and subset. Refuted if: the number range on the named metric (from the spec).
Then how the tests are corrected together and what supported, refuted and inconclusive mean. Name the comparisons that
are descriptive only.

## Names
Every label the specs, code and reviews use for a condition, arm, model, dataset or test, with its plain name, one
per line: "- C1: a month set to zero without warning". Questions to the user use the plain name, so add any new
label here before it appears in a question.

## What the outcomes would mean
One line per plausible pattern of verdicts, including the null.

## Experiments
- E-001 title: hypotheses, compute estimate.

## Still open
What must happen before the first run (gates, registration, timings), or "nothing".
-->
