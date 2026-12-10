---
name: labcoat-lit
description: >
  Stage 2 of a labcoat study: search the literature, screen it, download the open-access PDFs, ask the user for the
  rest, brief every PDF, build a verified bibliography, find gaps, and hunt for prior art. Use for "literature review",
  "find papers on", "get the PDFs", "brief this paper", "summarize this PDF", "find the gaps", "what has been done
  on", "build the bib", "related work", /labcoat-lit.
---

Stage 2: what is known, from PDFs on disk, never from memory.

CLI: `lc` = `python "${CLAUDE_PLUGIN_ROOT}/scripts/labcoat_cli.py"`.

## 1. Search

Run several searches. Each one is logged automatically in `labcoat/novelty.md`, and its hits are saved under `labcoat/search/`:

```
lc search "<query>" --limit 25 [--since 2015]
```

Cover three rings:
- **Field ground truth.** Reviews, benchmarks, and the methods everyone cites.
- **The question itself.** Each sub-question in `question.md`, worded several ways, plus the field's own vocabulary for the problem.
- **The paper that already did this.** Search for the study described in plain words, and for its likely title.

Also follow citations both ways from the three closest papers: their reference lists, and OpenAlex's "cited by". You may use WebSearch for grey literature and preprints; log those searches in `novelty.md` by hand.

From the hits, pick the papers worth reading. Order them by relevance to the sub-questions, not by citation count. Fill the `kept` column of each search row.

## 2. Screen

Write the include (I1..) and exclude (E1..) criteria in `labcoat/screening.md` **before** you look at the hits; derive them from `question.md`. Then run `lc screen import` to merge every search into `labcoat/screening.csv`. It removes duplicates and keeps any decisions already made.

Screen each record on its title and abstract:
- `decision` is `include` or `exclude`;
- an exclusion names the criterion that decided it;
- `reason` takes one line;
- when unsure, include it, and the full text decides.

Changing the criteria midway needs a decision entry, and you re-screen what the change affects. `lc screen summary` writes the flow counts to `labcoat/prisma.md`. Gate 2 fails while any record is undecided or an exclusion cites no criterion (L1 to L3).

## 3. Get the PDFs

```
lc fetch --screened                       # everything screened in
lc fetch <doi> <doi> ... --why "<why>"    # papers found by citation chasing or the reviewer
```

- `fetch` adds each paper to `labcoat/reading_list.csv`.
- It downloads every legal open-access copy it can find, from OpenAlex, Semantic Scholar, arXiv, and Unpaywall when `LABCOAT_MAILTO` is set.
- A download counts only if it is a real PDF. Publisher landing pages are rejected.
- Never fetch from shadow libraries.

Anything it cannot get is listed in `labcoat/to_download.md`, with a link and the exact file name to save it under. The link is an open-access copy a script could not fetch (it often opens in a browser), or else the `https://doi.org/` link. **Show the user that list** with each paper's title, its full link written out (not just the DOI) and its save-as name, and ask them to download those papers through their library into the literature folder. When they say they are done, run `lc fetch --scan` to pick the files up.

A paper without a PDF stays on the reading list. Never summarize it from an abstract, a landing page, or memory. If the user cannot get a paper and it matters, say what claim is left unsupported.

When `source` is an arXiv URL for a journal DOI, the PDF is the preprint. The briefer must say "preprint version", and page numbers refer to the preprint.

## 4. Brief

Write one briefer per PDF, at `<literature folder>/<pdf base name>.md`, from `labcoat/briefer_template.md`. If the template does not exist, stage 1 is unfinished: use its general part only and say so.

- For one or two PDFs you may write the briefers yourself. For more, launch `labcoat-briefer` agents in parallel, about five PDFs each. Give each agent the PDF paths, the template path and the literature folder, and nothing about what we hope the papers say. The agent never sees our hypotheses.
- Read the whole PDF, in page chunks. An abstract-only or landing-page "PDF" gets `**Status:** stub` and nothing else.
- Every key finding carries a verbatim quote and a page number. A paraphrase without a quote is not a finding. `lc check quotes` confirms each quote is in the PDF on that page; gate 2 runs it.
- DOI: take it from the PDF first and verify it at `https://api.crossref.org/works/<doi>` (the title must match). Otherwise do one Crossref title search; otherwise write `DOI: not found in PDF`. Never invent one.
- Record `**PDF sha256:**` (the first 16 hex characters of `sha256sum file.pdf`).
- The evaluation protocol is the line that matters most: what was held out, and whether preprocessing or feature selection saw the test data. Note silences.
- Mark the reading-list row `briefed` once its briefer exists.

## 5. Bibliography

Run `lc bib` (Crossref, then arXiv, then OpenAlex for papers with neither). An entry passes only with a title overlap of 40% or more and a DOI that round-trips. OpenAlex matches by title only when the citation's year and first author match too.

If the project already has a hand-curated `.bib`, run `lc bib --append` instead: it keeps every entry as written (matching papers by DOI, then by key) and adds only the papers the file lacks. A plain `lc bib` refuses a `.bib` it did not write rather than replace it.

Fix every `title-mismatch`, `fetch-failed` and `no-identifier` row. Find the right DOI or arXiv id in the PDF, or the paper's OpenAlex id (`**OpenAlex:** W…` in the briefer). Never type a BibTeX entry from memory. Only when the paper has no online record at all: copy its entry from the PDF's first page under the MANUAL ENTRIES line, log a decision saying why, and run `lc bib --verify-pdf <key> --decision D-###`.

## 6. Synthesis

Write `labcoat/lit_synthesis.md` from the briefers only. Cover:
- what the field agrees on;
- where it disagrees, and why (protocol, data, metric);
- where the evidence sits on the evaluation-protocol spectrum.

Cite with `[@key]`.

## 7. Gaps

Write `labcoat/gaps.md`, with one `## G-##` entry per gap:
- the gap;
- **evidence of absence**, quoted from briefers (papers that stop short of it);
- the closest prior work;
- the sub-question it serves.

A gap that rests on "I have not seen a paper" is not a gap. It is a search still to run.

If the user started with only an area, re-rank the candidate questions against the gaps and update `question.md`. Log the change as a decision.

## 8. Gate 2

Run `/labcoat-review` for gate 2. The reviewer is the **prior-art hunter**: it searches on its own for the closest published work. `lc fetch` and brief whatever it finds before answering. Then run `lc gate 2`.
