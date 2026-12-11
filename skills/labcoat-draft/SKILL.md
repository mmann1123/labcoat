---
name: labcoat-draft
description: >
  Stage 6 of a labcoat study, the last before submission: confirm the target journal and record its rules as checks,
  plan the paper's skeleton (titles, abstract, sections, figures, key findings, framing) in plan mode, write the
  skeleton, then draft one section at a time on request; numbers and figures come from scripts with provenance,
  citations are checked against their PDFs with a blind second check, then the reporting checklist, copyedit, clean
  rebuild and replication package. Use for "write the paper", "start the paper", "draft the results", "outline the
  paper", "which journal", "make the tables", "polish the paper", "is it ready to submit", /labcoat-draft.
---

Stage 6: the paper. It ends with `lc gate 6`, which records the submission commit.

CLI: `lc` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/labcoat_cli.py"`.

**What to do depends on the argument and on what exists:**
- `/labcoat-draft <section>` (e.g. `results`, `discussion`): draft only that section (step 7).
- No argument, no `labcoat/venue.json`: start at step 1.
- No argument, venue.json but no manuscript file: start at step 4 (plan the skeleton).
- No argument and a skeleton exists: say which sections are still unwritten (`lc check venue`, W1) and ask which to draft. Never draft a section the user did not ask for.

**Writing for a human.** Every study id written anywhere the user reads (chat, plan, manuscript guidance) carries its meaning: "F-003 (finding: the spatial holdout lowers accuracy)", "D-031 (decision: B2 is missing by design)", "G-01 (gap: no spatial holdouts in smallholder maps)". `lc ref <ids>` gives each id's title. A bare id in the manuscript's guidance is W2.

## 1. The journal

Read the venue candidate in `labcoat/scope.md`. Ask with AskUserQuestion, "Which journal is this paper for?":
- the scope's venue, marked "(Recommended)" when it has one;
- "Find me options";
- "Not decided; plan for a generic article" (the skeleton then follows the study type's usual structure, and V rules are skipped until a journal is chosen; V0 stays as a reminder).

For "Find me options": count the journals of the closest-prior-work briefers and the `.bib` entries (OpenAlex `primary_location.source` for each DOI), keep those whose scope fits the lead contribution in `scope.md`, and propose three in one AskUserQuestion: each with why it fits (who reads it, which close work it published), its length limit, open access and fee, and typical time to decision when the journal states it. Recommend one. Log the choice in `decisions.md` with a `revisit-if` (for example, "desk-rejected").

If `manuscript` in `labcoat/config.json` still points to the default `paper/article.tex` and the study has no paper yet, ask which format to write in: LaTeX (Recommended when the journal provides a LaTeX template), Quarto, R Markdown or Markdown. Set `manuscript` to `["paper/article.<ext>", "paper/supplement.<ext>"]` (drop the supplement in step 2 if the journal allows none).

## 2. The journal's rules, as checks

Fetch the journal's guide for authors (WebFetch; follow its links to the article-type page) and write `labcoat/venue.json`, using `${CLAUDE_PLUGIN_ROOT}/templates/scaffold/paper/venue.example.json` as the shape: `journal`, `article_type`, `url`, `fetched` (today), and `rules`. Every rule carries its value and a **verbatim quote** from the page. A rule the page does not state is `null`; never fill one from memory or from another journal. The rules:

| rule | what |
|---|---|
| `main_words`, `abstract_words` | word limits (note in the quote what they exclude) |
| `title_chars`, `title_words`, `keywords` | limits |
| `display_items`, `references` | figures + tables; works cited |
| `sections` | required sections, in order |
| `statements` | required statements: data availability, code availability, author contributions, competing interests, funding, AI use, ethics |
| `supplement`, `supplement_display_items` | whether supplementary material is allowed; its limit |
| `reference_style` | the BibTeX style (LaTeX) or CSL name (Markdown) |
| `extras` | highlights, significance statement, graphical abstract, plain-language summary |

Also note in `venue.json`: a journal reporting checklist (`reporting_checklist`, used in step 9 instead of the generic guideline), cover-letter requirements, and the LaTeX or Word template URL. Show the user a short table of the rules found, with the ones the page did not state. `lc check venue` now checks the paper against them (V1 to V4).

## 3. Before planning

Gather, and keep in hand for the plan: `scope.md` (contributions A, B, C…, what leads, what is cut, what must not be claimed, the figure and table list with scripts, limitations), `findings.md` (confirmed only), `gaps.md`, the closest-prior-work briefers, `lc checklist --limitations`, `lc numbers` (every number as the writer types it, with what it is), the study type's standard figures (`lc types <type>`), and the gate reviews' answered objections.

## 4. Plan the skeleton in plan mode

Call `EnterPlanMode`. The plan is the skeleton; nothing is written until the user approves it. The plan holds, in order:

1. **Titles.** 3 to 5, each sized to the lead contribution and within the journal's title rules; say for each whether it is declarative (states the finding) or descriptive, and which the journal favours. Recommend one.
2. **Abstract draft** within `abstract_words`, structured if the journal requires it. Every result is a number macro (`\nKey` or `{{Key}}`), with the value beside it in the plan so the user can read it.
3. **Contribution ledger.** One row per contribution (its letter and one-line claim): the intro paragraph that states it, the figure or table that shows it, the results paragraph, the discussion paragraph, and the limitation that bounds it. Abstract, introduction, results and conclusion must claim the same set; a contribution with no figure, or a figure with no contribution, is a gap to fix now.
4. **Sections**, in the journal's order. For each:
   - **Word budget:** `main_words` split across sections (roughly: introduction 15%, methods 25 to 30%, results 30%, discussion 20 to 25%, adjusted to the paper).
   - **Framing:** two or three sentences on what this section must make the reader believe, and how.
   - **Paragraph outline:** one topic sentence per paragraph, each listing the findings, figures, tables and citations it needs, ids explained.
   - **Key-finding sentences** with number macros and their values.
   - **Figures and tables** placed in this section (from scope's list): id, take-home message, the script that writes it.
   - **The reviewer question** this section must answer, from the gate reviews and scope's must-not-claim list.
5. **Supplement plan** (if allowed and needed): what moves there and why, and the main-text sentence that points to each item.
6. **Required statements and extras**, from `venue.json`, each with what it will say.
7. **Term list:** one name per concept, and the names to avoid ("spatial holdout", not "spatial split" or "geographic CV").

Revise until the user approves (ExitPlanMode).

## 5. Write the skeleton

Write the main file and supplement in the chosen format. Copy the support files when missing: `lcskel.tex` (LaTeX: `\input{lcskel}` in the preamble), or `lcskel.lua` and `lcskel.css` (Markdown, R Markdown, Quarto: add the filter and CSS in the YAML), from `${CLAUDE_PLUGIN_ROOT}/templates/scaffold/paper/`. Use the journal's template when it has one.

| | LaTeX | Markdown, R Markdown, Quarto |
|---|---|---|
| guidance, invisible in the output | `% lc:<tag> …` | `<!-- lc:<tag> … -->` |
| text still to write, visible as a box | `\lcskel{…}` | `[…]{.lcskel}` |
| a number | `\nKey` | `{{Key}}` |

Tags: `lc:howto` (how to get help), `lc:ledger`, `lc:frame`, `lc:budget`, `lc:outline`, `lc:prompt` (writing advice), `lc:figure`, `lc:values` (written by `lc numbers --annotate` only).

- **Top of the main file:** an `lc:howto` block on numbers and findings: "Type a number as `\nKey` (`{{Key}}` in Markdown), never by hand. `lc numbers` lists every key, its value and what it is. A hand-typed value is flagged as you save; `lc numbers --replace` swaps it for its macro." Then the contribution ledger as `lc:ledger` lines, and the term list's location (`labcoat/terms.md`).
- **Each section opens with:** an `lc:howto` line with an example request, e.g. `To draft this section: /labcoat-draft results  (or: "draft the Results from its outline, under 900 words, leading with the spatial-holdout drop"; or "draft only the second paragraph of Results")`; its `lc:budget`; its `lc:frame`; the `lc:prompt` lines that apply (below).
- **Each paragraph:** its topic sentence in an `\lcskel{…}` box, preceded by `lc:outline` lines naming what it needs, ids explained. Key-finding sentences go in as real sentences with their macros.
- **Figures and tables** are real floats in the section that first discusses them: `\includegraphics` or `\input` of the path their script writes (Markdown: `![caption](path){#fig-id}`), a label, and a caption whose first sentence is the take-home message. An `lc:figure` line names the script, the sources and the question the figure answers. An output not generated yet gets an `\lcskel` box in place of the graphic ("Figure 2 is not generated yet"). Paths, script names and anything with `_`, `%`, `#` or `&` go in the `lc:` comments, never inside a box, where LaTeX would choke on them.
- **Required statements and extras** as sections with `\lcskel` boxes saying what they must contain.
- Write `labcoat/terms.md` from the term list.
- Run `lc numbers --annotate`: it writes an `lc:values` comment above every paragraph that uses a number, showing each macro's value and meaning, and keeps them current. Then `lc check venue`: only W1 (unwritten markers) and V2 for the statements still in boxes should remain.

**Writing prompts** (`lc:prompt`, one line each, placed where they apply):
- Every paragraph: one message; topic sentence first; old information before new, new at the end of the sentence where stress falls; end on the point, not a citation.
- Introduction: funnel from the problem, to what is known (cited), to the gap (G-ids explained), to "here we…" with the contributions in the ledger's order; size novelty to the closest prior work.
- Methods: enough to replicate, in past tense; cite the spec and REPLICATION.md instead of restating them; name the holdout, the metric and its uncertainty.
- Results: report, don't interpret; lead with the finding, then the number and its interval; every claim points to a figure or table; same order as the figures.
- Discussion: answer the question first; compare with the closest prior work, naming where it differs; the limitations (from declined checks) and what they mean for the claims; what must not be claimed; what would change the conclusion.
- Hedging matches the evidence: "shows" only for confirmed findings, "suggests" or "is consistent with" otherwise.
- Active voice where the actor matters; one term per concept (terms.md); define each abbreviation once; prefer verbs to nouns ("we compared", not "a comparison was performed").
- Captions stand alone: what is shown, the take-home message, and what the error bars are.

## 6. Generate the numbers, tables and figures

1. Write `make_numbers.py`, plus one script per figure or table group, in `paper/scripts/`. All of them read data only through `labcoat/prov.py`:
   - `prov.load(name)` and `prov.path(name)` refuse files that are not in `sources.json` or that changed since `sources.lock`.
   - `prov.Numbers().emit(key, source=..., selector="col=f1; where model==X && level==pixel", fmt="{:.3f}", label="F1 of the best model at pixel level")` for cell values. Use `emit(key, value=..., sources=[...], how="...", label="...")` for derived ones. Always give `label`: it is what `lc numbers` and the `lc:values` comments show the writer. `.write()` writes the numbers file and `labcoat/numbers.json`.
   - `prov.record_output(path, script=__file__, inputs=[...])` after writing each figure or table. Table `.tex` files carry a header comment with their sources.
   - **R:** write `make_numbers.R` and `source("labcoat/prov.R")`: `prov_load(name)`, `prov_path(name)`, `n <- prov_numbers(); n$emit(..., label = "..."); n$write()` and `prov_record_output(path, inputs = ...)`. They run through `prov.py`, so the numbers and checks are identical.
2. Commit the scripts, then generate the outputs through `lc run --out paper/ -- python paper/scripts/make_numbers.py` (and the same for tables and figures), so they replay like any other result. Then `lc numbers --annotate`.

## 7. Draft a section (only when asked)

`/labcoat-draft <section>`, or a request naming a section or paragraph:
1. Draft only what was asked, from its outline, framing and budget. Keep every macro; add numbers only as macros (`lc numbers` lists them). Keep the figures and tables where the skeleton put them.
2. Delete that section's guidance (`lc:` lines other than `lc:values`, and its `\lcskel` boxes) as each part is written.
3. Run `lc numbers --replace` (any hand-typed value becomes its macro), `lc numbers --annotate`, then `lc check numbers`, `lc check cites`, `lc check venue`. Do the claim checks (step 8) for every citation the section added.
4. Report back: the section's word count against its budget, what changed from the outline and why, and what is left. Ask before moving to another section.

In R Markdown and Quarto, never compute a result with inline code (`` `r x` ``): it bypasses the trace and is flagged. A literal number that is not a result (a hyperparameter, a year) gets `% lit-ok: <reason>` (`<!-- lit-ok: <reason> -->` in Markdown). Cite only keys with a briefer.

## 8. Citations

- **Claim checks, every section.** Run `lc claims`. For every `todo` row, open the PDF at the page that supports the sentence; the briefer tells you where to look but is not the evidence. Copy a verbatim `quote` of four or more words and its `page`, set `verdict` (supports, partial, contradicts or not-found) and set `checked_against` to `pdf`. A verdict checked against the briefer alone does not count (C6), and `lc check quotes` confirms every quote is in the PDF on that page (Q1, Q2). Rewrite or drop sentences whose verdict is not supports or partial.
- One claim per citation. A sentence with three or more keys (C8) usually hides which claim each paper supports: split it. A genuine list, such as "reviews include", takes `% bundle-ok: <reason>` (`<!-- bundle-ok: <reason> -->` in Markdown).
- **Blind second check** once every section is drafted. Run `lc claims --blind-sheet`; launch `labcoat-reviewer` agents in parallel, about ten rows each, with only their rows of `labcoat/claims_blind.csv`. They read each PDF and return, per row id, a `blind_verdict`, a verbatim `blind_quote` and its `blind_page`, never opening `claims.csv` or the briefers. Write their answers into the sheet, run `lc claims --merge-blind`, and for every disagreement re-read the page, set the final `verdict` and write why in `adjudication` (ask the user with AskUserQuestion when the page does not settle it). Gate 6 fails a row with no blind check or an unadjudicated disagreement (C9).

## 9. Finish

1. **Reporting checklist.** Use the journal's checklist when `venue.json` names one, else the study type's guideline (`lc types <type>`, with its URL); fetch its current version. Write `labcoat/reporting.md`: a heading naming it, then `| item | where | status |`, one row per item, `status` either `reported` (with `where`) or `n/a: <reason>`. For an item the paper should report but does not, add it to the manuscript or the limitations rather than marking it n/a (G6).
2. **Copyedit** without changing claims or numbers: clarity, redundancy, the term list (`labcoat/terms.md`) applied everywhere, each stated objective answered, main-to-supplement references that resolve (V3), abbreviations defined once, the guidance and `\lcskel` boxes all gone (W1). Flag anything that would change meaning instead of editing it.
3. **Clean rebuild.** Delete the generated numbers, tables and figures, re-run every generating script from the locked sources, and rebuild the PDF. `git diff` must show no change in the generated files.
4. **Replication package.** `lc check runs` and `lc check raw` must pass; run `lc replicate` on each run cheap enough to replay and record the rest as not replayed; `lc package` writes `REPLICATION.md`; archive code, environment snapshots and manifest (Zenodo or similar), and the raw data where its licence allows.
5. **Statements.** Data and code availability: the scripts, `labcoat/sources.json` and `REPLICATION.md`. State any use of AI tools as the journal requires.
6. `lc check all --strict` (venue included), then `/labcoat-review` for gate 6 (Reviewer 2 on the full paper and supplement: claims beyond evidence, numbers or citations that do not trace, missing limitations, the journal's rules). Answer every objection, then `lc gate 6`.
