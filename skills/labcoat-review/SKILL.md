---
name: labcoat-review
description: >
  Adversarial review at a labcoat gate (or any time): a fresh labcoat-reviewer agent attacks the artifacts without
  seeing our conclusions. Use for "review this", "play reviewer 2", "is this ready", "red-team the plan",
  /labcoat-review [gate].
---

The author is the worst judge of their own result. The reviewer gets artifacts, never our story.

## Steps

1. Gate = the argument, or the study's current stage.
2. Collect **artifacts only** for that gate:
   - G1 (optional): `question.md`, data description
   - G2: `question.md` (Q and SQs only), `novelty.md`, `gaps.md`, the literature folder
   - G3: specs, contracts, `splits.csv`, code paths
   - G4: results files, contracts, audits, code; **not** `findings.md`
   - G5: `scope.md`, `novelty.md`, closest-prior-work briefers
   - G6: the manuscript, supplement, `numbers.json`, `manifest.json`, `claims.csv`, `reporting.md`, `REPLICATION.md`
   Never pass `findings.md`, chat summaries, or what we expect.
   For G3 to G6 also pass the type's **reviewer focus** (`lc types <name>`). For G3 and G4 also pass each experiment's checklist CSV with its plan and evidence, and the type's brief (the gate's brief line). Tell the reviewer to scrutinise every declined row, and to open each registration URL in the evidence column and confirm the registry's date matches the one written after it.
3. Launch the `labcoat-reviewer` agent with the gate's attack brief:
   - G1 (optional; the gate itself is a self-check): is it answerable with this data and the design its study type calls for (holdout for prediction, identification for causal, randomisation for experiment, reference standard for measurement, search protocol for synthesis); is it already answered; what would a hostile reader say the question assumes.
   - G2 **prior-art hunter**: search independently for the paper closest to this study, and for each claimed gap a paper that fills it. A shallow hunt misses the paper that matters, so require all of:
     - at least 15 queries across WebSearch, OpenAlex and Crossref, returned as a search log;
     - every axis of the claim varied: across regions, across years, across sensors; and the mechanism named in other fields' words (for missing data: observation density, clear-sky observations, cloud gaps, temporal dropout, random observation selection, augmentation, missingness shift, imputation);
     - citation chasing both ways from the three closest hits: OpenAlex `filter=cites:<id>` for forward citations, and `referenced_works` for backward;
     - a statement of which queries found nothing.
   - G3 design: the type's reviewer focus, confounds, a test that cannot fail, underpowered comparisons.
   - G4 **blind read**: "What do these results show? What else could produce this pattern? Name the confound and the check that would separate it."
   - G5 desk-reject editor: why is this not new, given the closest prior work.
   - G6 Reviewer 2: claims beyond evidence, numbers or citations that do not trace, missing limitations.
4. Write its report to `labcoat/reviews/R-###-G<n>.md` (next free number):

```
# R-### gate <n> <date>
verdict: PASS | REVISE | BLOCK
### O-1 [BLOCK] title
- case: file:line, rows, or a runnable check and the output that would confirm it
- why it matters:
- smallest fix:
- answer:
```
5. For G4, compare the reviewer's reading with `findings.md` yourself; each disagreement becomes an objection.
6. **Put the objections to the user.** The reviewer writes for experts and in the design's shorthand; translate.
   Fix the ones with one obvious fix yourself and report them in a line each. For each one that needs the user's
   choice, follow "Questions to the user are in plain words" in the labcoat skill: first a chat message with, per
   objection, a two-line plain summary and links to the review entry (`lc ref O-#`), the spec and `design.md` lines
   it touches; then one AskUserQuestion question per objection, with no codes in it, the reviewer's severity in the
   header ("Blocks gate", "Should fix"), and options written as what changes, what it costs, and what the study
   can then claim. If an objection uses a term the **Names** section of `design.md` lacks, add the term there first.
7. Answer each objection in its `answer:` line: `fixed (<commit or file>)`, `refuted (<check and its output>)`, or `limitation (<where the paper says so>)`. A BLOCK without an answer stops `lc gate`.
