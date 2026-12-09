---
name: labcoat-start
description: >
  Stage 1 of a labcoat study: set up labcoat/, settle the research question, hypotheses that can fail, the
  study type and its question fields (for prediction, the holdout that defines "generalizes"), and the
  question-specific briefer template. Use when starting a research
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

   **Check level.** In the same AskUserQuestion call (a second question, header "Checks"), ask "How strict should labcoat be?":
   - **Lite (Recommended)**: checks only warn and gates need no review. Good for trying labcoat or for a project already under way.
   - **Full**: a check error stops a gate, and each gate from 2 on needs an adversarial review with every blocking objection answered.
   - **Strict**: warnings count as errors too, and manuscript edits that break a number or citation check are blocked.
   Pass the answer to `lc init --level <x>` (lite is the default). If `labcoat/state.json` already exists, skip this question. Say they can switch any time with `/labcoat full` (or `lite`, `strict`), and that gate 6 runs every check at strict whatever the level.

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
2. Then ask about the research as a plain chat message, not AskUserQuestion, and stop until the user replies: **"What do you want to study? Type your research question if you have one, or just the area you want to work in, and what data you have or can get."** Their answer is free text, so buttons would only make them click "Other". Read the reply to tell which case it is:
   - **Specific question:** restate it in one sentence, and ask what data they have if they did not say.
   - **Area only:** propose 3 to 5 candidate questions. For each give: the question, the data that would answer it (in hand or obtainable), how it would be tested (a holdout for a prediction, an identification strategy for a causal question, a reference sample for a measurement), the likely contribution, and a feasibility note (compute, labels, time). Let the user pick or merge. Say you have not yet checked the literature; stage 2 does that.
3. **Study type.** Run `lc types` (name, label and examples). Ask with AskUserQuestion: "What kind of study is this?" Offer the four types likeliest for the question (the fifth is reachable through "Other"), mark the best fit "(Recommended)", and use each type's `examples` as the option description. For a mixed study, record the main type and note that experiments can set their own.
4. Write `labcoat/question.md`: Q, area, unit of analysis, target, `**Study type:** <name>` followed by the type's question fields (from `lc types <name>`, each answered as `**<field>:** ...`; prediction's **Holdout type** is random, group, spatial, temporal or external: the one the claim needs, not the easy one), data, sub-questions SQ1.., hypotheses H1.. **each with a `wrong if:` line naming the observable result that would refute it**, and out of scope. Copy Q to `state.json` `question`.
5. Write `labcoat/briefer_template.md` (template below). Fill its `## Methods` section with one bullet per prompt in the study type's "Briefer methods prompts" (`lc types <name>`); for a mixed study, add the prompts of the other types its experiments will use. Its question-specific prompts are **neutral extraction questions** derived from the sub-questions ("How do the authors handle observations missing at prediction time? Quote."), never the hypotheses, so briefers do not read papers through our expected answer.
6. Log choices (study type, the answers to its question fields, scope cuts) in `decisions.md` with `revisit-if` triggers.
7. Run `/labcoat-review` for gate 1 (is the question answerable with this data; is it already answered; do the type's question fields test the claim, e.g. is a prediction's holdout the one the claim needs). Answer every BLOCK, then `lc gate 1`.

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
- {one bullet per "Briefer methods prompts" line of the study type, e.g. for prediction:}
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
