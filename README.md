<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/labcoat-dark.png">
    <img src="assets/labcoat-light.png" alt="labcoat: a long-haired, unimpressed scientist in glasses and a lab coat, pens in the pocket" width="260">
  </picture>
</p>

<p align="center"><em>Research that has to survive peer review.</em></p>

<p align="center">
  <a href="https://github.com/mmann1123/labcoat/stargazers"><img src="https://img.shields.io/github/stars/mmann1123/labcoat?style=flat-square&color=111111" alt="stars"></a>
  <a href="https://docs.claude.com/en/docs/claude-code"><img src="https://img.shields.io/badge/works%20with-Claude%20Code-111111?style=flat-square" alt="works with Claude Code"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT license"></a>
</p>

---

You know the one. Long hair, pulled back. Round glasses. Three pens in the coat pocket. Has been in the lab longer than the cluster. You hand over a results table. A long look. No comment. Then one question: which script made row three?

labcoat puts that scientist inside your AI agent.

From then on:

- every number in the paper is traced to a script and a locked result file;
- every citation is traced to a PDF someone actually read;
- every holdout is tested for leakage;
- every stage ends with an adversarial review.

**If it can't be traced, it doesn't go in the paper.**

## Why

You have been here:

1. The table in the paper says 0.87. The results file says 0.84. Nobody knows which run made either.
2. A citation supports your claim. You open the paper during revisions. It says the opposite.
3. The model looks great until you find the test set leaked into preprocessing.
4. A reviewer links a paper from three years ago that already did your study.
5. The bibliography has DOIs that point to someone else's work.
6. A student asks for your code. It no longer produces the figures.

None of these come from bad science. They come from long projects, many files, and no one checking. Agents make it faster to produce all of them.

labcoat turns each one into a rule with a code, and each rule has a test that plants the fault and watches it fire. It was built after one real study hit most of this list ([examples/dogfood-missingness.md](examples/dogfood-missingness.md)).

The design borrows from [Ponytail](https://github.com/DietrichGebert/ponytail): one terse always-on skill, a handful of commands, hooks that keep the rules alive through long sessions, and checkers that make the rules hard to skip.

## Six stages, each closed by a gate

| Stage | Command | Produces | Gate checks |
|---|---|---|---|
| 1 Question | `/labcoat-start` | repository layout, `question.md` (hypotheses with "wrong if"), a question-specific briefer template | self-check: question, refutable hypotheses, holdout (review optional) |
| 2 Literature and gaps | `/labcoat-lit` | search log, screening trail, open-access PDFs fetched, a download list for the rest, briefers with quotes and pages, verified `.bib`, `gaps.md` | **prior-art hunter** searches independently for the paper that already did this |
| 3 Experiment plan | `/labcoat-plan` (plan mode) | registered specs and data contracts | design review: leakage, confounds, missing baselines |
| 4 Run and confirm | `/labcoat-run` | audits before results, locked sources, findings ledger, follow-ups | **blind read**: the reviewer sees results, not our findings |
| 5 Scope | `/labcoat-scope` | claims sized to confirmed findings and closest prior work | desk-reject editor |
| 6 Write | `/labcoat-draft` | generated numbers, tables and figures; claim checks in Results and Discussion; copyedit; clean rebuild; `REPLICATION.md` | Reviewer 2, every check at strict |

`/labcoat-review` and `/labcoat-audit` work at any time, and `lc status` says where things stand. Only `lc gate N` advances a stage, and it refuses while a review has an unanswered BLOCK.

## What gets checked

`lc` is `python <plugin>/scripts/labcoat_cli.py`. The checks are stdlib Python and run offline; only `bib`, `search` and `fetch` touch the network.

| Family | Rules |
|---|---|
| **Data (D)**, per experiment `contract.json` | D1 preprocessing fitted on the holdout. D2 training and inference paths differ. D3 a fill value outside the training range where it fills real gaps. D4 missingness differs between splits, or a gap appears at inference with no step handling it. D5 values outside the data dictionary. D6 unit mismatch. D7 undeclared nodata (zeros, -9999). The pipeline section is written by the scaffold's `Preprocessor.write_contract()`, not by hand. |
| **Leakage (K)**, `splits.csv` | K1 shared groups or ids. K2 duplicate rows across splits. K3 holdout points within the spatial buffer of training points. K4 temporal overlap. K5 statistics fitted on the holdout. K6 a single feature that gives the target away. K7 a holdout claimed without a split file. |
| **Numbers (N)**, the manuscript | N1 every figure and table is in the manifest with a matching hash. N2 outputs built from stale inputs. N3 the source lock matches the disk. N4 no typed result literals in prose (`% lit-ok: reason` for settings). N5 macros defined. N6 every number recomputed from its source cell. N8 blocklisted sources. (Outputs from uncommitted code are caught by R2.) |
| **Citations (C)** | C1 key in the `.bib`. C2 entry verified against Crossref. C3 a briefer exists, matched by key, DOI or title. C4 the PDF is on disk and is the one briefed. C5 the briefer is not a stub. C6 a citation in Results or Discussion has a checked claim (quote, page, verdict). C7 the sentence changed after it was checked. |
| **Model inputs (M)**, `prov.capture` | M1 prediction inputs outside the training range. M2 a single value (a fill) common at prediction but rare in training. M3 constant columns. M4 NaN at the model boundary. M5 columns missing or out of order. M6 large shifts. M7 a gap the model never saw in training. No declaration needed: it profiles the matrix the model actually gets. |
| **Time series (T)** | T1 series that fit a straight line too well (a trend standing in for data). T2 mostly interpolated. T3 long flat runs (forward fill, stuck sensors). T4 series copied across units. T5 observed values changed by processing (checked against the raw series). T6 duplicate unit ids or timestamps, dates outside the study period. |
| **Replication (R)** | R1 every result file came from a recorded `lc run`. R2 on committed code. R3 with an environment snapshot (pip, conda, R, Julia, OS, GPU). R4 with a seed. R6 inputs unchanged since. R7 no exploratory results in the paper. R8 raw inputs listed in `data/raw/MANIFEST.csv` and unchanged. |
| **Screening (L)** | L1 inclusion and exclusion criteria written. L2 every search hit decided. L3 every exclusion names a criterion. L4 included papers are on the reading list. |
| **State (S)** | S1 required files. S2 unique ids and paths that exist. S3 decisions carry a revisit trigger. S4 confirmed findings have a passing audit. S5 stages advance only through gates. S6 a spec edited after registration. |

## How a number gets into the paper

```python
import sys; sys.path.insert(0, "labcoat"); import prov
n = prov.Numbers()
n.emit("BestF", source="table1", selector="col=f1; where model==CNN-BiLSTM && level==pixel", fmt="{:.3f}")
n.write()                                   # \nBestF in numbers.tex, plus labcoat/numbers.json for recomputation
prov.record_output("paper/figures/fig2.pdf", script=__file__, inputs=["table1"])
```

`prov.load()` refuses any file that is not in `labcoat/sources.json`, and any file that changed since `lc lock`. Markdown and Quarto manuscripts use `{{BestF}}` instead.

## Literature: search, fetch, ask

```
lc search "missing observations crop classification transfer" --limit 25    # OpenAlex; logged in novelty.md
lc fetch 10.1016/j.rse.2024.114385 10.48550/arXiv.2211.02093 --why "prior art"
lc fetch --scan                                                               # after you download the rest
lc bib                                                                        # Crossref-verified .bib from briefers
```

`fetch` downloads every legal open-access copy it can find. It tries OpenAlex, Semantic Scholar, arXiv, and Unpaywall when `LABCOAT_MAILTO` is set. It rejects publisher landing pages that are not PDFs. Everything else goes to `labcoat/to_download.md`, with the DOI link and the exact file name to save the PDF under. No paper is summarized from an abstract or from memory.

## Every result is replayable

```
lc run --experiment E-003 --seed 1 --in data/processed/train.parquet --out experiments/E-003/results -- python run.py
lc run --seed 1 --out results/ -- Rscript analysis.R
lc replicate RUN-20261120-101500-a1b2c3      # clean worktree at the recorded commit; outputs compared
lc package                                    # REPLICATION.md: environments, raw inputs, ordered runs
```

`lc run` refuses uncommitted code. It exports the seed as `LABCOAT_SEED` and snapshots the environment, deduplicated under `labcoat/envs/`.

## Research is not linear

- **Exploratory experiments** (`status: exploratory`) can run at any stage. They can never confirm a finding or feed the paper.
- **`lc reopen N --decision D-###`** returns to an earlier stage, with the reason on record.
- **Screening:** `lc screen import` and `lc screen summary` keep a PRISMA-style trail between search and fetch.

## Hooks

| Hook | What it does |
|---|---|
| SessionStart (startup, resume, clear, compact) | Re-injects the stage, the question, open blockers, finding counts and recent decisions, so state survives compaction. |
| SubagentStart | Gives subagents the rules and the question, but not findings or hypotheses. The reviewer and briefer agents get nothing, so their judgement stays blind. |
| PostToolUse on manuscript edits | Runs the fast numbers and citation checks on the edited file. At level `strict` it blocks. |

Levels: `lite` (warnings only), `full` (the default; gates need reviews) and `strict` (warnings become errors). Switch with `/labcoat strict` or `lc level strict`.

## Install

```
/plugin marketplace add mmann1123/labcoat
/plugin install labcoat@labcoat
```

Then, in your research repo, run `/labcoat-start`. It first asks how to set up the repository:
- a new study gets the standard layout (`lc init --scaffold --package <name> --git`);
- an existing project is mapped where it stands, with a table of proposed moves that you approve one group at a time;
- or the standard folders can be added alongside an existing layout without moving anything.

The scaffold only adds what is missing: it never moves or overwrites a file. Its `src/<pkg>/preprocess.py` is one preprocessing path, fitted on training data and shared by training and prediction, with training-median fills and missing-value indicators. That one file would have prevented the failure in the dogfood study.

## Tests

```
python -m unittest discover -s tests      # every planted fault fires its exact rule code
node tests/hooks.test.js
```

## Deferred (with the trigger that brings each back)

| Deferred | Trigger |
|---|---|
| AGENTS.md copy for other agents | First Codex or Cursor user |
| Benchmarks with and without the plugin | Before a public release |
| R and Julia versions of `prov` | First R user |
| Native parquet, netCDF and zarr profiling without pandas | A user without pandas |
| Estimating a buffer from spatial autocorrelation | A user with no buffer value |
| Automatic claim checking with NLI | The claims pass costs more than 30 minutes per paper |
| Zotero import | 3 requests |
| Stop hook | Claude ignores the PostToolUse feedback |

## FAQ

**Will it slow me down?** Yes. So does a desk reject.

**Do I have to use all six stages?** No. `/labcoat-review` and `/labcoat-audit` work on any project, any time. `lite` mode only warns.

**Does it read papers for me?** It fetches the open-access ones and makes a list of the rest. Then someone reads them. No paper is summarized from an abstract or from memory.

**Why the face?** That is the face of Reviewer 2 reading your Table 3.

## License

MIT.
