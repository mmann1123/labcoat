# labcoat reference

Everything the README leaves out: every rule, every command, the hooks, and notes for contributors.

`lc` is `python <plugin>/scripts/labcoat_cli.py`. A shell alias saves typing:

```
alias lc="python /path/to/labcoat/scripts/labcoat_cli.py"
```


## What gets checked

`lc` is `python <plugin>/scripts/labcoat_cli.py`. The checks are stdlib Python and run offline (the quote check also needs `pdftotext` or PyMuPDF); only `bib`, `search` and `fetch` touch the network.

| Family | Rules |
|---|---|
| **Data (D)**, per experiment `contract.json` | D1 preprocessing fitted on the holdout. D2 training and inference paths differ. D3 a fill value outside the training range where it fills real gaps. D4 missingness differs between splits, or a gap appears at inference with no step handling it. D5 values outside the data dictionary. D6 unit mismatch. D7 undeclared nodata (zeros, -9999). The pipeline section is written by the scaffold's `Preprocessor.write_contract()`, not by hand. |
| **Leakage (K)**, `splits.csv` | K1 shared groups or ids. K2 duplicate rows across splits. K3 holdout points within the spatial buffer of training points. K4 temporal overlap. K5 statistics fitted on the holdout. K6 a single feature that gives the target away. K7 a holdout claimed without a split file. |
| **Numbers (N)**, the manuscript | N1 every figure and table is in the manifest with a matching hash. N2 outputs built from stale inputs. N3 the source lock matches the disk. N4 no typed result literals in prose: any decimal (including `-0.32` and `.81`), any percentage (`73%`, `73 percent`) and thousands-separated counts (`12,345`). Section, figure, equation and version numbers, citation keys and `p < .05` thresholds are skipped; mark a setting with `% lit-ok: reason`. Studies still on the old default pattern are upgraded automatically; a pattern you edited in `labcoat/config.json` is kept. N5 macros defined. N6 every number recomputed from its source cell. N8 blocklisted sources. (Outputs from uncommitted code are caught by R2.) |
| **Citations (C)** | C1 key in the `.bib`. C2 entry verified against Crossref. C3 a briefer exists, matched by key, DOI or title. C4 the PDF is on disk and is the one briefed. C5 the briefer is not a stub. C6 a citation has a claim row: a verdict, a verbatim quote of 4+ words with its page, and `checked_against: pdf` (a briefer-only check does not count). Every section by default; `claim_sections` can narrow it until gate 6, which checks all. C7 the sentence changed after it was checked. C8 a sentence carries more than `bundle_max` (2) keys; split it per clause or mark `% bundle-ok: <reason>`. C9 (gate 6) a claim row has no blind second check, or the blind check disagrees and no `adjudication` is written. |
| **Quotes (Q)**, briefers and `claims.csv` | Q1 a quote is not in its PDF; the closest PDF text and the changed words are shown. Q2 the quote is on another page (printed journal page numbers are detected and allowed). Q3 not checkable: no PDF, no text layer, or no extractor (`pdftotext` from poppler, or PyMuPDF). Q4 text in double quotes with no page is not in the PDF: add the page, or drop the quotes if it is a label. Case, spacing, hyphenation, ligatures, accents, line numbers, running headers and captions are ignored; `<!-- quote-ok: reason -->` accepts a line. Gate 2 runs it, gate 6 at strict. |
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

**R.** `source("labcoat/prov.R")` gives the same functions: `prov_load()`, `prov_path()`, `prov_numbers()` with `$emit()` and `$write()`, `prov_record_output()` and `prov_render()`. They call `labcoat/prov.py`, so lock checks, selectors and formatting are identical and `lc check numbers` recomputes R numbers the same way. Set `LABCOAT_PYTHON` if `python3` is not on the PATH. `prov.capture` (the M rules) is Python only for now.

```r
source("labcoat/prov.R")
n <- prov_numbers()
n$emit("BestF", source = "table1", selector = "col=f1; where model==CNN-BiLSTM && level==pixel", fmt = "{:.3f}")
n$write()
ggsave("paper/figures/fig2.pdf"); prov_record_output("paper/figures/fig2.pdf", inputs = "table1")
```

**R Markdown and Quarto.** Write `{{BestF}}` in prose and fill it with `prov_render()` (or `python labcoat/prov.py render`) before knitting. The checks skip code chunks and YAML front matter, still check figures included with `knitr::include_graphics()`, and flag inline `` `r x` `` or `` `{r} x` `` results. Mark a number that is not a result with `<!-- lit-ok: reason -->`.

## Literature: search, fetch, ask

```
lc search "missing observations crop classification transfer" --limit 25    # OpenAlex; logged in novelty.md
lc fetch 10.1016/j.rse.2024.114385 10.48550/arXiv.2211.02093 --why "prior art"
lc fetch --scan                                                               # after you download the rest
lc bib [--append]                                                             # Crossref-verified .bib from briefers; --append keeps a hand-curated file
lc claims [--blind-sheet | --merge-blind]                                     # claim rows; blind second-check sheet and merge
lc check quotes                                                               # every briefer quote is in its PDF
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

## Study types

Each study has a type (prediction, causal inference, experiment, measurement, evidence synthesis), set in `question.md` as `**Study type:** <name>`; an experiment can set its own with `- type:`. The type supplies a menu of checks in three tiers: **C** core (always on, cannot be declined), **R** recommended (kept, or declined with a reason), **O** optional (your choice). `lc checklist E-###` writes the experiment's checklist, `lc register E-###` locks it, and `lc check plan` checks it.

A declined row carries one reason: `irrelevant` (not relevant to this design), `infeasible` (not feasible: data, time, budget) or `limitation` (will report as a limitation). `lc checklist --limitations` lists the limitation rows for `scope.md`.

| Rule | Fires when |
|---|---|
| P1 | a core item is missing or declined; a recommended item has no row or decline; a planned row has an empty plan; a core "one row each" item is still only its placeholder row; the experiment's type differs from its checklist |
| P2 | a row is declined without its own decline decision (`checklist-decline: E-###/item`) |
| P3 | a done experiment has a planned row with no evidence, or a confirmatory experiment is not yet done (G4 and G6 at the gates) |
| P4 | evidence does not resolve, or is the wrong kind for the item (a decline decision is never evidence; a decision dated after the first run warns) |
| P5 | a locked row changed, was removed or was declined after registration, or the lock is missing |

Evidence kinds: `run` (a RUN-id), `source` (a name in `sources.json`, locked), `file` (one tracked, unmodified file), `audit:<D|K|M|T>` (a passing audit family), `registration` (a URL with "(registered YYYY-MM-DD)", or a committed file whose last commit is dated before the first run; the synthesis protocol must also predate the first screening date), `decision` (a D-### that is not a checklist decline) and `rule:<L|R|C>` (a passing L, R or C rule family).

An item marked "one row each" gets one row per assumption or check: `lc checklist E-### --add <id> --instance <name>`. Its first row is instance `1`; plan or replace it. A decline covers all instances.

The menus below are generated from the type files (`lc types --markdown --all`).

<!-- types:begin -->
### Causal inference

Fields: Estimand, Treatment, Outcome, Identification strategy

Briefer methods prompts:
- Estimand: ATE, ATT, LATE or other, and the population it applies to
- Identification strategy and the assumptions it rests on (no unmeasured confounding, parallel trends, exclusion restriction, continuity at the cutoff)
- How each assumption was tested (pre-trends, placebo outcomes, first-stage strength, covariate balance, density at the cutoff) and what the tests showed
- Robustness: alternative specifications, controls and samples, and how standard errors were computed or clustered

**Identification**
- C Primary specification written in full (`spec`) [evidence: run]
- C Each identifying assumption and its test (one row each) (`assumptions`) [evidence: run]
- R Controls are pre-treatment, with reasons (`pretreatment_controls`) [evidence: decision | run]
- O Directed acyclic graph of the causal structure (`dag`) [evidence: file]

**Inference**
- R Standard errors clustered at assignment level (`clustered_se`) [evidence: decision | run]
- O Spatial correction of standard errors (`spatial_se`) [evidence: run]
- R Multiple-testing correction (`multiple_testing`) [evidence: run]
- O Randomization inference (`randomization_inference`) [evidence: run]

**Robustness**
- R Placebo or falsification test (`placebo`) [evidence: run]
- R Declared robustness checks (one row each) (`robustness`) [evidence: run]
- R Sensitivity to unobserved confounding (`unobserved_confounding`) [evidence: run]
- O Alternative estimators (`alt_estimators`) [evidence: run]

**Reporting**
- O Heterogeneous effects (`heterogeneity`) [evidence: run]
- O Pre-registration of the analysis plan (`preregistration`) [evidence: registration]
- O Specification curve (`spec_curve`) [evidence: run]

### Experiment

Fields: Randomization unit, Arms, Primary outcome

Briefer methods prompts:
- Randomization: unit, method, stratification or blocking, and balance at baseline
- Attrition and non-compliance: how much, whether it differs by arm, and how it is handled (intention to treat, per protocol, bounds)
- Preregistration: registry and ID, and whether the reported primary outcome and analysis match it
- Blinding, spillover between units, and correction for multiple outcomes or arms

**Design**
- C Randomization procedure (`randomization`) [evidence: decision | run]
- R Power analysis (`power`) [evidence: run | file]
- O Pre-registration (`preregistration`) [evidence: registration]
- O Stratified or blocked randomization (`blocking`) [evidence: decision]

**Integrity**
- C Baseline balance table (standardized differences) (`balance`) [evidence: run]
- R Attrition by arm (`attrition`) [evidence: run]
- O Manipulation check (`manipulation_check`) [evidence: run]
- O Blinding (`blinding`) [evidence: decision]

**Analysis**
- C Primary outcome by original assignment (`itt`) [evidence: run]
- R Multiple-outcome correction (`multiple_outcomes`) [evidence: run]
- O Complier analysis (`complier`) [evidence: run]
- O Covariate-adjusted estimate (`covariate_adjusted`) [evidence: run]

**Reporting**
- R Deviations from the plan logged (`deviations`) [evidence: decision]
- O CONSORT-style flow diagram (`consort`) [evidence: file]
- O Heterogeneous effects (`heterogeneity`) [evidence: run]

### Descriptive / measurement

Fields: Quantity measured, Reference data, Sampling design

Briefer methods prompts:
- Sampling design: how units or sites were selected, inclusion probabilities, and the population the sample represents
- Reference data: source, how it was collected, and its own error or quality
- Estimates and accuracy: metrics reported (overall, per class, user's and producer's), the area or prevalence estimator, and whether estimates are bias-adjusted
- Uncertainty: how confidence intervals or standard errors were computed

**Reference data**
- C Reference data independent of any training or production data (`independent_reference`) [evidence: audit:K | decision]
- R Probability sampling design (`sampling_design`) [evidence: decision | file]
- O Reference labels checked by second interpreter (`second_interpreter`) [evidence: run | file]

**Accuracy**
- C Design-based accuracy with intervals (`design_accuracy`) [evidence: run]
- R Accuracy by class or stratum (`class_accuracy`) [evidence: run]
- O Comparison with an independent product (`independent_product`) [evidence: run]

**Estimation**
- R Uncertainty for every headline estimate (`estimate_uncertainty`) [evidence: run]
- O Survey weights and design (`survey_design`) [evidence: run]
- O Model-based vs design-based estimates (`model_vs_design`) [evidence: run]

**Trends**
- O Trend test allowing for autocorrelation (`autocorrelated_trend`) [evidence: run]
- O Change detection validated separately (`change_validation`) [evidence: run]

### Prediction

Fields: Holdout type

Briefer methods prompts:
- Evaluation protocol: random, group, spatial, temporal or external, and exactly what was held out
- Where preprocessing (imputation, scaling, feature selection, tuning) was fitted: training data only, all data, or unclear
- Missing data: how gaps are handled at training and at prediction time

**Validation**
- C Holdout matched to the claim, with split file (`holdout`) [evidence: file | audit:K]
- C Leakage audit (`leakage`) [evidence: audit:K]
- R Data contract audit (`contract`) [evidence: audit:D]
- R Model-input capture (`inputs`) [evidence: audit:M]
- O Repeated or nested cross-validation (`nested_cv`) [evidence: run]
- O External dataset test (`external`) [evidence: run]

**Baselines**
- R Dumb baseline (`dumb_baseline`) [evidence: run]
- R Strongest published baseline (`published_baseline`) [evidence: run]
- O Ablation of key components (`ablation`) [evidence: run]

**Uncertainty**
- R Uncertainty over the independent unit (`unit_uncertainty`) [evidence: run]
- R Multiple seeds (`seeds`) [evidence: run]
- O Calibration check (`calibration`) [evidence: run]

**Robustness**
- R Observed vs missing subset scores (`missing_subsets`) [evidence: run]
- O Performance by subgroup or region (`subgroups`) [evidence: run]
- O Sensitivity to label noise (`label_noise`) [evidence: run]

### Evidence synthesis

Fields: Review question, Databases

Briefer methods prompts:
- Search: databases, date range, search string, and whether grey literature was included
- Inclusion and exclusion criteria, and screening (how many reviewers, how disagreements were resolved)
- Risk-of-bias or quality tool, and how its ratings were used in the analysis
- Pooling: effect measure, fixed or random effects, heterogeneity (I², tau²), and checks for publication bias

**Protocol**
- C Reproducible search, logged (`search`) [evidence: rule:L | file]
- C Screening trail (`screening`) [evidence: rule:L]
- R Protocol registered before screening (`protocol`) [evidence: registration]

**Screening**
- R Second screener or agreement check (`second_screener`) [evidence: file | decision]
- O Grey literature search (`grey_literature`) [evidence: file]
- O Forward and backward citation chasing (`citation_chasing`) [evidence: file]

**Appraisal**
- R Risk-of-bias assessment per study (`risk_of_bias`) [evidence: file]
- O Certainty of evidence (GRADE) (`grade`) [evidence: file]

**Analysis**
- R Effect-size extraction table (`effect_sizes`) [evidence: source]
- R Heterogeneity (`heterogeneity`) [evidence: run]
- O Publication bias (`publication_bias`) [evidence: run]
- O Sensitivity analysis (`sensitivity`) [evidence: run]

**Further analysis**
- O Subgroup analysis or meta-regression (`subgroups`) [evidence: run]
<!-- types:end -->

## Hooks

| Hook | What it does |
|---|---|
| SessionStart (startup, resume, clear, compact) | Re-injects the stage, the question, open blockers, finding counts and recent decisions, so state survives compaction. |
| SubagentStart | Gives subagents the rules and the question, but not findings or hypotheses. The reviewer and briefer agents get nothing, so their judgement stays blind. |
| PostToolUse on manuscript edits | Runs the fast numbers and citation checks on the edited file. At level `strict` it blocks. |

Levels: `lite` (warnings only), `full` (the default; gates need reviews) and `strict` (warnings become errors). Switch with `/labcoat strict` or `lc level strict`.

## For contributors

### Tests

```
python -m unittest discover -s tests      # every planted fault fires its exact rule code
node tests/hooks.test.js
```

### Deferred (with the trigger that brings each back)

| Deferred | Trigger |
|---|---|
| AGENTS.md copy for other agents | First Codex or Cursor user |
| Benchmarks with and without the plugin | Before v1.0 |
| Julia version of `prov` | First Julia user |
| `prov.capture` (M rules) in R | First R user who needs the model-input checks |
| Native parquet, netCDF and zarr profiling without pandas | A user without pandas |
| Estimating a buffer from spatial autocorrelation | A user with no buffer value |
| Automatic claim checking with NLI | The claims pass costs more than 30 minutes per paper |
| Zotero import | 3 requests |
| Stop hook | Claude ignores the PostToolUse feedback |
