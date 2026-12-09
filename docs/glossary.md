---
title: Words and questions
description: The labcoat glossary and FAQ. Gates, BLOCKs, briefers, findings, registered specs and data contracts explained, plus common questions from researchers.
---

# Words and questions

## Words you'll see

**Gate**
:   The check that closes a stage. `lc gate N` opens it, and refuses while a review has an unanswered BLOCK.

**BLOCK**
:   A reviewer objection serious enough to stop the stage. It needs an answer first: *fixed*, *refuted* with a check, or stated in the paper as a *limitation*.

**Briefer**
:   A short note on one paper, written from its PDF, with verbatim quotes and page numbers. Every citation needs one.

**Claim check**
:   For any citation: the quote from the cited PDF that supports your sentence, its page, and a verdict (supports, partial, contradicts, not found). Checked once against the PDF, then again by a blind second checker.

**Finding**
:   A result recorded in `findings.md`. It starts as a *candidate* and becomes *confirmed* only when its audit passes. Only confirmed findings go in the paper.

**Registered spec**
:   An experiment written down before it runs, including the result that would refute its hypothesis. Editing it afterwards is flagged.

**Codes (F-007, G-01, …)**
:   labcoat numbers what it records, so files can point at each other. The letter says where to look:

    | Code | What it is | Where it lives |
    |---|---|---|
    | `H1`, `SQ2` | a hypothesis, a sub-question | `labcoat/question.md` |
    | `G-01` | a gap in the literature | `labcoat/gaps.md` |
    | `E-003` | an experiment | `labcoat/experiments.md` |
    | `F-007` | a finding (candidate, confirmed, refuted) | `labcoat/findings.md` |
    | `D-014` | a decision, with what would reopen it | `labcoat/decisions.md` |
    | `R-004` | a review at a gate | `labcoat/reviews/R-004-G<n>.md` |
    | `O-3` | an objection inside a review (BLOCK, MAJOR or MINOR) | the review file |

    In chat, Claude writes each code as a link to the line that defines it, with a few words on what it is. To look one up yourself, run `lc ref F-007 G-01`, or `lc ref` alone for every code in the study.

**Study type**
:   What kind of study this is: prediction, causal inference, experiment, measurement or evidence synthesis. It decides which checks are on the menu. See [Study types](study-types.md).

**Checklist**
:   The checks chosen for one experiment, each with a plan before it runs and evidence after.

**Data contract**
:   A small file describing how one experiment's data was split and preprocessed, so leakage can be checked automatically.

**Locked source**
:   A result file registered in `labcoat/sources.json` with its checksum. If it changes, labcoat notices.

**Exploratory experiment**
:   An experiment marked `status: exploratory`. Fine at any stage, but it can never confirm a finding or feed the paper.

**Rule code**
:   The letter and number on every check message: N for numbers, C for citations, Q for quotes, K for leakage, D for data, M for model inputs, T for time series, R for replication, P for the checklist, S for study state. The [reference](reference.md#what-gets-checked) lists them all.

**`lc`**
:   labcoat's command-line tool. Claude runs it for you; you rarely need to type it yourself.

## Questions

??? question "Will it slow me down?"
    Yes. So does a desk reject. Most of the slowing is at the start (writing down what would prove you wrong, reading the PDFs) and it pays back during revisions.

??? question "My study isn't machine learning. Does this still fit?"
    Yes. Pick causal inference, experiment, measurement or evidence synthesis at the start, and the leakage checks give way to that design's own checks. The citation, number and replication checks apply to any empirical paper.

??? question "Do I have to pre-register?"
    Only if you tick it. For experiments it's on the optional menu, not in the core.

??? question "Do I have to use all six stages?"
    No. `/labcoat-review` and `/labcoat-audit` work on any project at any time, and `lite` mode only warns. Many people start by running `/labcoat-audit` on a paper they're already writing.

??? question "Does it read papers for me?"
    It fetches the open-access ones and makes a list of the rest. Then someone reads them. No paper is summarised from an abstract or from memory, and every quote is checked against the PDF.

??? question "Is my data sent anywhere?"
    labcoat's checks run on your computer. Claude Code sends what Claude reads to Anthropic to generate its replies, as any use of Claude does. Check your data agreement and your institution's AI policy before working with restricted data.

??? question "My advisor uses Word."
    Send them the PDF. Or convert to .docx with Pandoc or Quarto at the end; labcoat only needs the source.

??? question "Can I use it with R?"
    Yes. Scripts in any language run through `lc run`, and `labcoat/prov.R` gives R the same functions for loading locked results and emitting numbers as Python has. The model-input checks are Python only for now.

??? question "What does it cost?"
    labcoat is free and open source (MIT). Claude Code needs a paid Claude plan; see [Install](install.md#1-get-a-claude-plan).

??? question "Why the face?"
    That is the face of Reviewer 2 reading your Table 3.
