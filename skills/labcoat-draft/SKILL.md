---
name: labcoat-draft
description: >
  Stage 6 of a labcoat study, the last before submission: generate numbers, tables and figures by script with
  provenance, write the manuscript with macros only, check every citation against its PDF with a blind second check,
  fill the study type's reporting checklist, copyedit, rebuild clean, and assemble the replication package. Use for "write the paper", "draft the results",
  "make the tables", "polish the paper", "copyedit", "is it ready to submit", /labcoat-draft.
---

Stage 6: the paper. It ends with `lc gate 6`, which records the submission commit.

## Generate, then write

1. Write `make_numbers.py`, plus one script per figure or table group, in `paper/scripts/`. All of them read data only through `labcoat/prov.py`:
   - `prov.load(name)` and `prov.path(name)` refuse files that are not in `sources.json` or that changed since `sources.lock`.
   - `prov.Numbers().emit(key, source=..., selector="col=f1; where model==X && level==pixel", fmt="{:.3f}")` for cell values. Use `emit(key, value=..., sources=[...], how="...")` for derived ones. `.write()` writes the numbers file and `labcoat/numbers.json`.
   - `prov.record_output(path, script=__file__, inputs=[...])` after writing each figure or table. Table `.tex` files carry a header comment with their sources.
   - **R:** write `make_numbers.R` instead and `source("labcoat/prov.R")`. The same calls are `prov_load(name)`, `prov_path(name)`, `n <- prov_numbers(); n$emit(...); n$write()` and `prov_record_output(path, inputs = ...)`, with the same selectors and Python format strings. They run through `prov.py`, so the numbers and checks are identical. Use whichever language the analysis is in.
2. Commit the scripts, then generate the final outputs through `lc run --out paper/ -- python paper/scripts/make_numbers.py` (and the same for tables and figures). They then replay like any other result.
3. Write prose with macros (`\nKey` in LaTeX, `{{Key}}` in Markdown, R Markdown and Quarto). A literal number that is not a result (a hyperparameter, a year) gets `% lit-ok: <reason>` (`<!-- lit-ok: <reason> -->` in Markdown). In R Markdown and Quarto, never compute a result with inline code (`` `r x` ``): it bypasses the trace and is flagged. Code chunks are not checked as prose; fill placeholders with `prov.py render` (or `prov_render()` in R) before knitting.
4. Cite only keys with a briefer, anywhere in the paper.
5. **Claim checks, every section.** Every citation gets a checked claim. Gate 6 checks all sections, whatever `claim_sections` in `labcoat/config.json` says.
   - Run `lc claims`. For every `todo` row, open the PDF at the page that supports the sentence. The briefer tells you where to look; it is not the evidence. Copy a verbatim `quote` of four or more words and its `page`, set `verdict` (supports, partial, contradicts or not-found) and set `checked_against` to `pdf`. A verdict checked against the briefer alone does not count (C6), and `lc check quotes` confirms every quote is in the PDF on that page (Q1, Q2).
   - One claim per citation. A sentence with three or more keys (C8) usually hides which claim each paper supports: split it so each clause carries its own keys. A genuine list, such as "reviews include", takes `% bundle-ok: <reason>` (`<!-- bundle-ok: <reason> -->` in Markdown).
   - Rewrite or drop sentences whose verdict is not supports or partial.
6. **Blind second check.** Run `lc claims --blind-sheet`. It writes `labcoat/claims_blind.csv`: each checked row's sentence, key and PDF, with no verdict, quote, page or briefer. Launch `labcoat-reviewer` agents in parallel, about ten rows each, with only their rows of that sheet. Tell them to read each PDF and return, for each row id, a `blind_verdict` (supports, partial, contradicts or not-found), a verbatim `blind_quote` and its `blind_page`, and never to open `claims.csv` or the briefers. Write their answers into the sheet, then run `lc claims --merge-blind`. For every disagreement it lists, re-read the PDF page yourself, set the final `verdict`, and write why in `adjudication`; ask the user with AskUserQuestion when the page does not settle it. Gate 6 fails a row with no blind check or an unadjudicated disagreement (C9).
7. Run `lc check numbers`, `lc check cites` and `lc check quotes` after each section. The PostToolUse hook runs the fast versions on every edit.

## Finish

8. **Reporting checklist.** Look up the study type's **reporting guideline** (`lc types <type>`, with its URL) and fetch its current checklist. Write `labcoat/reporting.md`: a heading naming the guideline, then a table `| item | where | status |` with one row per checklist item. `status` is `reported`, with `where` the section or page, or `n/a: <reason>`. For an item the paper does not report but should, add it to the manuscript or the stated limitations rather than marking it n/a. If the venue requires its own checklist, use that one. Gate 6 fails while the file is missing or any row is neither (G6).
9. **Copyedit** without changing claims or numbers: clarity, redundancy, consistent terms, each stated objective answered, main-to-supplement references that resolve, abbreviations defined once. Flag anything that would change meaning instead of editing it.
10. **Clean rebuild.** Delete the generated numbers, tables and figures, re-run every generating script from the locked sources, and rebuild the PDF. `git diff` must show no change in the generated files.
11. **Replication package.**
   - `lc check runs` must pass: every source came from a recorded run on committed code, with an environment snapshot.
   - `lc check raw` must pass: every raw input is in `data/raw/MANIFEST.csv` with an unchanged checksum.
   - Run `lc replicate` on each run that is cheap enough, and record the expensive ones (GPU) as not replayed.
   - `lc package` writes `REPLICATION.md`.
   - Archive the code, environment snapshots and manifest with the paper (Zenodo or similar), and the raw data where its licence allows.
12. Data and code availability statement: list the scripts, `labcoat/sources.json` and `REPLICATION.md`. State any use of AI tools as the venue requires.
13. `lc check all --strict`, then `/labcoat-review` for gate 6 (Reviewer 2 on the full paper and supplement: claims beyond evidence, numbers or citations that do not trace, missing limitations). Answer every objection, then `lc gate 6`.
