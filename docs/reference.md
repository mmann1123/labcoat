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
| **Model inputs (M)**, `prov.capture` | M1 prediction inputs outside the training range. M2 a single value (a fill) common at prediction but rare in training. M3 constant columns. M4 NaN at the model boundary. M5 columns missing or out of order. M6 large shifts. M7 a gap the model never saw in training. M8 compares the inputs with the `role` column of `labcoat/data_dictionary.csv` (columns may be patterns such as `B*_*`; a row naming one column beats a pattern). Roles `feature`, `covariate`, `treatment`, `fixed_effect` and `trend` may be inputs; `id`, `group`, `target`, `outcome`, `label`, `weight`, `meta` and `geometry` may not. Only the captured matrix is checked, so a group passed to `GroupKFold(groups=)` or a weight passed as `sample_weight=` is never an input. An error: a non-input role, or a contract's `target` or `id_col`, in the inputs (an `id_col` used for unit fixed effects is declared `fixed_effect`). A warning: an input the dictionary does not list, or a dictionary with no roles filled (read as units and ranges, not an input list). M9 a row identifier among the inputs: an integer stepping by one from row to row, or unique to every row and dense like a row number, is an error; a name such as `id`, `FID`, `plot_id`, `objectid` or `point` alone is a warning. Declaring the column on its own dictionary row (`trend` for a time index, `feature`, `fixed_effect`) settles both, or ack with `"M9:<tag>:<column>": "D-###"`. Warnings are information in causal, experiment and synthesis studies, whose design matrices hold unit and stratum codes on purpose; gate 6 runs at strict, where any warning left blocks. M1 to M7 need no declaration: they profile the matrix the model actually gets. |
| **Time series (T)** | T1 series that fit a straight line too well (a trend standing in for data). T2 mostly interpolated. T3 long flat runs (forward fill, stuck sensors). T4 series copied across units. T5 observed values changed by processing (checked against the raw series). T6 duplicate unit ids or timestamps, dates outside the study period. |
| **Replication (R)** | R1 every result file came from a recorded `lc run`. R2 on committed code. R3 with an environment snapshot (pip, conda, R, Julia, OS, GPU). R4 with a seed. R6 inputs unchanged since. R7 no exploratory results in the paper. R8 raw inputs listed in `data/raw/MANIFEST.csv` and unchanged. |
| **Screening (L)** | L1 inclusion and exclusion criteria written. L2 every search hit decided. L3 every exclusion names a criterion. L4 included papers are on the reading list. |
| **State (S)** | S1 required files. S2 unique ids and paths that exist. S3 decisions carry a revisit trigger. S4 confirmed findings have a passing audit. S5 stages advance only through gates. S6 a spec or the design brief (`labcoat/design.md`, hashed as `design_sha` by `lc register`) edited after registration; a warning while the experiment is planned or running, an error once it is done. Gate 3 also refuses an empty design brief. |

## How a number gets into the paper

```python
import sys; sys.path.insert(0, "labcoat"); import prov
n = prov.Numbers()
n.emit("BestF", source="table1", selector="col=f1; where model==CNN-BiLSTM && level==pixel", fmt="{:.3f}",
       label="F1 of the best model at pixel level")   # label: what the number is, shown to the writer
n.write()                                   # \nBestF in numbers.tex, plus labcoat/numbers.json for recomputation
prov.record_output("paper/figures/fig2.pdf", script=__file__, inputs=["table1"])
```

`prov.load()` refuses any file that is not in `labcoat/sources.json`, and any file that changed since `lc lock`. Markdown and Quarto manuscripts use `{{BestF}}` instead.

**R.** `source("labcoat/prov.R")` gives the same functions: `prov_load()`, `prov_path()`, `prov_numbers()` with `$emit()` and `$write()`, `prov_record_output()` and `prov_render()`. They call `labcoat/prov.py`, so lock checks, selectors and formatting are identical and `lc check numbers` recomputes R numbers the same way. Set `LABCOAT_PYTHON` if `python3` is not on the PATH. `prov.capture` (the M rules) is Python only for now.

```r
source("labcoat/prov.R")
n <- prov_numbers()
n$emit("BestF", source = "table1", selector = "col=f1; where model==CNN-BiLSTM && level==pixel", fmt = "{:.3f}",
       label = "F1 of the best model at pixel level")
n$write()
ggsave("paper/figures/fig2.pdf"); prov_record_output("paper/figures/fig2.pdf", inputs = "table1")
```

**R Markdown and Quarto.** Write `{{BestF}}` in prose and fill it with `prov_render()` (or `python labcoat/prov.py render`) before knitting. The checks skip code chunks and YAML front matter, still check figures included with `knitr::include_graphics()`, and flag inline `` `r x` `` or `` `{r} x` `` results. Mark a number that is not a result with `<!-- lit-ok: reason -->`.

**Writing with numbers.** `lc numbers` lists every number as you type it (`\nBestF` or `{{BestF}}`), its value and its label. `lc numbers --annotate` writes a comment above each paragraph that uses one, showing what will be printed (`% lc:values \nBestF = 0.842 (F1 of the best model at pixel level)`); it rewrites them when values change, and a stale one is W3. A hand-typed value that matches a number is named in its N4 warning, and `lc numbers --replace` puts the macro in its place (a value two numbers share is listed for you to pick).

## The paper and its journal

```
lc check venue           # the paper against labcoat/venue.json, and the skeleton's leftovers
lc numbers [--annotate] [--replace]
```

`/labcoat-draft` records the target journal's rules in `labcoat/venue.json`, each with a verbatim quote from its guide for authors (a rule the guide does not state is `null`). The skeleton it writes marks guidance as `% lc:…` comments (`<!-- lc:… -->` in Markdown) and unwritten text as `\lcskel{…}` (`[…]{.lcskel}`), rendered as a "To write" box by `paper/lcskel.tex`, or `lcskel.lua` and `lcskel.css`.

| Rule | Fires when |
|---|---|
| V0 | `venue.json` is missing, or a rule has no quote |
| V1 | main-text or abstract words, title length, figures + tables, references or keywords over the limit |
| V2 | a required section is missing or out of order; a required statement is missing or still a "To write" box |
| V3 | a supplement the journal does not allow or over its limit; a `\ref` or `@fig-…` to a label nothing defines |
| V4 | a required extra (highlights, significance statement, graphical abstract…) is missing; the reference style differs |
| W1 | guidance comments or "To write" boxes are left (`lc:values` comments may stay) |
| W2 | a study id in the guidance without its meaning beside it ("F-003 (finding: …)") |
| W3 | an `lc:values` comment is stale (`lc numbers --annotate` fixes it) |

All are warnings while you draft and errors at gate 6. Main-text words leave out the abstract, the required statements, references, floats, math and comments.

## Literature: search, fetch, ask

```
lc search "missing observations crop classification transfer" --limit 25    # OpenAlex; logged in novelty.md
lc fetch 10.1016/j.rse.2024.114385 10.48550/arXiv.2211.02093 --why "prior art"
lc fetch --scan                                                               # after you download the rest
lc bib [--append]                                                             # verified .bib from briefers (Crossref, arXiv, OpenAlex); --append keeps a hand-curated file
lc bib --verify-pdf ke2017 --decision D-032                                   # a manual entry with no online record, checked against its PDF
lc claims [--blind-sheet | --merge-blind]                                     # claim rows; blind second-check sheet and merge
lc check quotes                                                               # every briefer quote is in its PDF
```

`fetch` downloads every legal open-access copy it can find. It tries OpenAlex, Semantic Scholar, arXiv, and Unpaywall when `LABCOAT_MAILTO` is set. It rejects publisher landing pages that are not PDFs. Everything else goes to `labcoat/to_download.md`, with the DOI link and the exact file name to save the PDF under. No paper is summarized from an abstract or from memory.

`lc bib` verifies each briefer's paper against Crossref (DOI), arXiv, or, for a paper with neither (a NeurIPS or ICML paper, say), OpenAlex: by the briefer's `**OpenAlex:** W…` id, or by a title search that must also match the citation's year and first author. A paper with no online record at all can still pass: add its entry under the MANUAL ENTRIES line and run `lc bib --verify-pdf <key> --decision D-###`. Its title, every author's surname and its year must be on the briefed PDF's first page. The entry is recorded as `pdf-verified` with the PDF's hash, kept until the PDF changes, and listed as disclosed at the gates.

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
| P4 | evidence does not resolve, or is the wrong kind for the item (a decline decision is never evidence; a decision dated after the first run warns; a run tagged to another experiment warns unless that experiment is in this one's `uses-runs-from`, locked at registration) |
| P5 | a locked row changed or was removed, `uses-runs-from` changed since registration, or the lock is missing; a row declined after registration by its own decline decision is disclosed |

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

Spec fields:
- Estimand: ATE, ATT or LATE, for which population and period
- Comparison: the treated and comparison units, how the comparison group is formed, and the identifying assumption that makes the comparison causal
- Specification: outcome, treatment, controls (all measured before treatment), fixed effects and the estimator
- Uncertainty: standard errors clustered at the level treatment is assigned, and the test
- Threats and checks: the confounder most likely to bias the estimate, and the placebo, pre-trend or falsification test that would reveal it

Surprise checks:
- Check that no control is measured after treatment
- Plot pre-treatment trends or an event study
- Run a placebo on an outcome or period the treatment cannot affect
- Check the treatment variable for coding or merge errors
- Compare the estimate with the briefed literature

Reviewer focus:
- An identifying assumption stated but not tested, or tested in a way that cannot fail (a pre-trend test with no power)
- Controls measured after treatment, selection into treatment, or a comparison group that differs in ways that also drive the outcome
- Standard errors at the wrong level, many outcomes or specifications without correction, a result that holds in one specification only

Follow-ups: a placebo test, an alternative estimator or comparison group, a sensitivity analysis for unobserved confounding

Standard figures and tables:
- Event-study or pre-trend plot
- Balance of treated and comparison units
- Main estimates table across specifications
- Coefficient plot of robustness checks
- Placebo and falsification results

Reporting guideline: STROBE (observational studies), or the venue's own guideline (https://www.strobe-statement.org/)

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

Spec fields:
- Arms and randomization: the unit, the arms, the method, and any stratification or blocking
- Primary outcome: one outcome, defined before data collection, and when it is measured
- Power: the smallest effect worth detecting, the sample size, and the power that gives
- Analysis: the intention-to-treat estimate, pre-specified covariates, and standard errors at the randomization unit
- Threats: attrition, non-compliance and spillover between units: how each is measured and handled

Surprise checks:
- Check balance and attrition by arm
- Check the assignment record against the randomization
- Look for spillover or contamination between arms
- Confirm the outcome analysed is the registered primary outcome
- Compare the effect size with the briefed literature

Reviewer focus:
- Analysis not by original assignment, or attrition that differs between arms
- An outcome, subgroup or covariate set chosen after seeing the data, or an unreported deviation from the registered plan
- Too few units for the claimed effect, standard errors at the wrong unit, many outcomes without correction

Follow-ups: a manipulation check, a replication in a new sample, a heterogeneity analysis named in advance

Standard figures and tables:
- CONSORT participant flow diagram
- Baseline balance table by arm
- Primary outcome by arm with intervals
- Secondary outcomes with corrected p-values
- Pre-specified heterogeneity plot

Reporting guideline: CONSORT (https://www.consort-spirit.org/)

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

Spec fields:
- Target quantity: what is estimated (area, prevalence, accuracy, trend), for which population and period
- Sampling design: how sample units are selected, the strata, and the inclusion probabilities
- Reference data: the source, its independence from any training or map data, and its own error
- Estimator and uncertainty: the design-based (or model-based) estimator and how intervals are computed
- Comparison: the independent product or earlier estimate it is checked against

Surprise checks:
- Check that sampling weights and strata are applied
- Check that the reference data are independent of the map or model
- Compare with an independent product or earlier estimate
- Look for one class or stratum driving the result
- Check units, projections and area definitions

Reviewer focus:
- Reference data that are not independent of the map or model (same imagery, same labels, same interpreter)
- A non-probability sample treated as one, weights or strata ignored, pixel counts reported as area
- Intervals that ignore the design, or accuracy reported overall when one class or stratum drives the claim

Follow-ups: a second interpreter on a subsample, a comparison with an independent product, an estimate for another stratum or period

Standard figures and tables:
- Map of the estimate with its uncertainty
- Error matrix in estimated area proportions
- Area, prevalence or accuracy estimates with intervals by stratum
- Trend plot with intervals
- Comparison with an independent product

Reporting guideline: Olofsson et al. (2014) good practices for estimating area and assessing accuracy (https://doi.org/10.1016/j.rse.2014.02.015)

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

Spec fields:
- Holdout: type (random, group, spatial, temporal, external), buffer or time cut, how groups are formed, and why it matches the claim
- Metric and uncertainty: the score, bootstrap intervals over the independent unit, the number of seeds, and the comparison test
- Baselines: the dumb one (majority class, linear model) and the strongest published one
- Confounds: a missingness or distribution difference between training and holdout gets an observed vs missing subset score

Surprise checks:
- Diff the training and inference preprocessing line by line
- Score observed vs missing (or in-range vs out-of-range) subsets
- Look for a single feature or fill value that explains the result
- Check the split for shared groups, places, times or duplicates

Reviewer focus:
- Data that differ between training and evaluation in a way the pipeline handles differently: missing values filled with a constant, a statistic fitted on the holdout, a step that exists only at prediction time, unit or scale changes, sentinel values treated as data
- Leakage: shared groups, places or times across the split; duplicates; features derived from the target; model selection on the test set
- A missing dumb baseline, uncertainty over the wrong unit (pixels instead of fields), many comparisons without correction

Follow-ups: a control, an ablation, a second dataset or region

Standard figures and tables:
- Scores by model and holdout, with intervals over the independent unit
- Performance by region or subgroup (a map for spatial holdouts)
- Observed vs missing (or in-range vs out-of-range) subset scores
- Calibration curve
- Ablation table

Reporting guideline: TRIPOD+AI (https://www.tripod-statement.org/)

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

Spec fields:
- Question: population, intervention or exposure, comparison and outcome (PICO or similar)
- Search: databases, search string, date range, and grey literature
- Eligibility and screening: inclusion and exclusion criteria, the number of screeners, and how disagreements are resolved
- Extraction and quality: the effect size extracted, and the risk-of-bias tool
- Synthesis: the pooling model, heterogeneity measures, publication-bias checks, and subgroup or sensitivity analyses

Surprise checks:
- Look for duplicate studies or overlapping samples
- Check every effect size's direction and scale
- Re-run leaving out each study in turn
- Check for small-study effects
- Check the screening trail for a criterion applied inconsistently

Reviewer focus:
- A search that misses a database, a language or the grey literature where the field publishes
- Inclusion criteria applied after seeing results or applied inconsistently; duplicate or overlapping samples counted twice
- Pooling studies too different to combine, heterogeneity ignored, publication bias not checked

Follow-ups: a leave-one-out analysis, a subgroup analysis or meta-regression named in advance, an updated search

Standard figures and tables:
- PRISMA flow diagram
- Table of included studies
- Forest plot
- Risk-of-bias summary
- Funnel plot

Reporting guideline: PRISMA 2020 (https://www.prisma-statement.org/)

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

**Codes.** `lc ref F-007 G-01 H1` prints each code as a link to the line that defines it, with its title and status; `lc ref` alone lists every code in the study. What the letters mean: [Words and questions](glossary.md).

Levels: `lite` (the default; warnings only, no reviews needed), `full` (gates need reviews) and `strict` (warnings become errors). A **disclosed** item never blocks at any level: it is a deviation a decision documents (an `ack` on file, a `pdf-verified` citation, a checklist decline logged after registration). Gates 4 and 6 print every one, and `lc package` lists them under "Documented deviations" in REPLICATION.md. Switch with `/labcoat strict` or `lc level strict`.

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
