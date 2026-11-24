---
name: labcoat-start
description: >
  Stage 1 of a labcoat study: set up labcoat/, settle the research question, hypotheses that can fail, the
  holdout that defines "generalizes", and the question-specific briefer template. Use when starting a research
  project, "help me find a research question", "start a study", /labcoat-start.
---

Stage 1: the question. Nothing else starts until gate 1 passes.

CLI: `lc` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/labcoat_cli.py"`.

## Steps

1. **Repository and layout.** If there is no `labcoat/state.json`, look at the working directory first (`git rev-parse --show-toplevel`, a top-level listing), then ask the user one question with these options:
   - **New study, standard layout** (recommended for an empty or near-empty folder): `lc init --scaffold --package <name> [--git]`. Offer `--git` when the folder is not already a repository. Show the `--dry-run` output before you run it.
   - **Existing project, map it**: keep the files where they are, and point `labcoat/config.json` at the real paths (literature folder, .bib, manuscript, numbers file, figures and tables folders). Then write a mapping table, *current location → standard location → keep or move, and why*, judged against the standard layout below. Propose only moves that remove a real risk:
     - inference code separate from training preprocessing;
     - superseded results next to current ones;
     - model artifacts inside the source tree;
     - raw inputs with no manifest;
     - paper versions kept as folder copies rather than git tags;
     - personal or non-literature files in the literature folder;
     - copyrighted PDFs tracked in git.
     Move nothing without the user's approval. Use `git mv`, one commit per group of moves, and record each group as a decision. Run `lc init --scaffold --package <name>` afterwards to add only the missing pieces.
   - **Existing project, standard layout added alongside**: `lc init --scaffold` adds the missing folders without moving anything, and new work follows the standard layout from now on.
   Record the choice in `decisions.md`.

   Standard layout:
   - `labcoat/` (study state)
   - `data/raw` (inputs plus `MANIFEST.csv` with source and sha256), `data/interim`, `data/processed` (generated, git-ignored)
   - `src/<pkg>/` (`config.py` as the one source of paths; `preprocess.py`, **one fit-on-train preprocessing path shared by training and prediction**)
   - `pipeline/` (numbered steps with `--dry-run` and `--force`)
   - `experiments/E-###-slug/` (spec, contract, run script, results)
   - `models/` (git-ignored)
   - `literature/` (briefers and .bib; PDFs not committed)
   - `notes/` (working notes) and `reports/` (finished syntheses)
   - `paper/` (manuscript; generated `numbers.tex`, `tables/`, `figures/`; scripts in `paper/scripts/`)
   - `archive/` (superseded code and results, blocklisted from the paper)
   - `docs/`
   Paper versions are git tags, not folder copies.
2. Then ask about the research: **"Do you have a specific research question, or an area you want to work in?"**
   - **Specific question:** restate it in one sentence and ask what data they have.
   - **Area only:** propose 3 to 5 candidate questions. For each give: the question, the data that would answer it (in hand or obtainable), the holdout that would test it, the likely contribution, and a feasibility note (compute, labels, time). Let the user pick or merge. Say you have not yet checked the literature; stage 2 does that.
3. Write `labcoat/question.md`: Q, area, unit of analysis, target, **holdout type** (random, group, spatial, temporal, external; pick the one the claim needs, not the easy one), data, sub-questions SQ1.., hypotheses H1.. **each with a `wrong if:` line naming the observable result that would refute it**, and out of scope. Copy Q to `state.json` `question`.
4. Write `labcoat/briefer_template.md` (template below). Its question-specific prompts are **neutral extraction questions** derived from the sub-questions ("How do the authors handle observations missing at prediction time? Quote."), never the hypotheses, so briefers do not read papers through our expected answer.
5. Log choices (holdout type, scope cuts) in `decisions.md` with `revisit-if` triggers.
6. Run `/labcoat-review` for gate 1 (is the question answerable with this data; is it already answered; is the holdout the one the claim needs). Answer every BLOCK, then `lc gate 1`.

## briefer_template.md

```
# {Title}
**Citation:** {authors} ({year}). {title}. {venue}. DOI: {doi}
**Key:** `{filled by lc bib}`
**DOI status:** verified | unverified | not found
**PDF:** `{file name in the literature folder}`
**PDF sha256:** `{first 16 hex of sha256 of the PDF}`
**Status:** complete | stub

## Type
## Objectives
## Data
## Methods
- Evaluation protocol: random | group | spatial | temporal | external; what exactly was held out
- Where preprocessing was fitted (train only, all data, unclear)
- Missing data: how gaps are handled at training and at prediction time
## Key findings
- {finding} > "{verbatim quote}" (p. {n})
## Authors' stated limitations
## Silences
- {what the paper does not measure that a reader would assume it did}
## Question-specific extraction
### SQ1: {sub-question, neutral wording}
- {prompt 1} > "{quote}" (p. n)
- Bearing on SQ1: supports | contradicts | mixed | silent
## Caveats for citing this paper
```
