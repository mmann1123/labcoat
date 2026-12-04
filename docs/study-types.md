---
title: Study types and checklists
description: How labcoat holds each kind of study to its own best practice. Choose a study type, build an experiment checklist from core, recommended and optional checks, and back every check with evidence.
---

# Study types and checklists

Good practice depends on the design. A prediction paper lives or dies by its holdout, a causal paper by its identifying assumptions, an experiment by its randomisation. labcoat asks what kind of study you're doing, then holds each experiment to that design's own checklist.

## Choosing a type

You pick the type in stage 1, from buttons. If you're unsure, follow the question your main claim answers:

```mermaid
flowchart LR
  Q{"What does your<br/>main claim say?"}
  Q -->|"My model predicts Y well<br/>on data it hasn't seen"| P["<b>Prediction</b><br/>classifiers, regressors, forecasts"]
  Q -->|"X causes Y, in<br/>observational data"| C["<b>Causal inference</b><br/>DiD, IV, RD, matching, regression"]
  Q -->|"X causes Y, and we<br/>assigned X at random"| E["<b>Experiment</b><br/>RCTs, field and lab experiments, A/B tests"]
  Q -->|"This is how much / how<br/>many / how accurate"| M["<b>Measurement</b><br/>map accuracy, area and prevalence estimates, surveys"]
  Q -->|"Here is what the<br/>studies on X find"| S["<b>Evidence synthesis</b><br/>systematic reviews, meta-analyses"]
```

**Mixed studies** are common: a land-cover map (measurement) built with a classifier (prediction), say. Pick the type of the headline claim. Any single experiment can use a different type.

## Three tiers of check

Each type has a menu of checks, grouped by theme. Every check sits in one of three tiers:

| Tier | Meaning | Can you skip it? |
|---|---|---|
| <span class="lc-tier c">C</span> **Core** | The design isn't credible without it | No |
| <span class="lc-tier r">R</span> **Recommended** | Reviewers will expect it | Yes, with one of three reasons |
| <span class="lc-tier o">O</span> **Optional** | Strengthens the paper | Your choice; tick it to add it |

When you skip a recommended check, you pick a reason from buttons:

- **Not relevant to this design** (`irrelevant`)
- **Not feasible:** data, time or budget (`infeasible`)
- **Will report as a limitation** (`limitation`). These flow into the paper's limitations section in stage 5 automatically.

Each skip is written to the decision log, and the stage 3 and stage 4 reviewers scrutinise every one.

## A check's life

```mermaid
flowchart TB
  subgraph r1 [" "]
    direction LR
    M["Menu for your<br/>study type"] -->|"you tick and skip<br/>with buttons"| CL["Checklist<br/>(one per experiment)"]
    CL -->|"write how each<br/>check will be done"| PL["Plan"]
  end
  subgraph r2 [" "]
    direction LR
    LK["🔒 Locked"] -->|"run the experiment"| EV["Evidence"]
    EV -->|"lc check plan"| OK["✓ Gate 4"]
  end
  r1 -->|"lc register"| r2
  style r1 fill:none,stroke:none
  style r2 fill:none,stroke:none
```

1. **Before the experiment** (stage 3), each check gets a *plan*: how this experiment will do it.
2. **Registration** locks the list. Removing a check, or changing one, after that is flagged.
3. **After the experiment** (stage 4), each check gets *evidence*. A finished experiment with a check that has no evidence fails `lc check plan`, and gate 4 won't open.

### What counts as evidence

| Kind | Example | Means |
|---|---|---|
| `run` | `RUN-20261120-101500-a1b2c3` | A recorded `lc run` produced it |
| `source` | `table1` | A locked result file |
| `file` | `experiments/e001/dag.pdf` | A file committed to the repository |
| `audit:K` | `audit:K` | That family of automatic checks passes (K leakage, D data, M model inputs, T time series) |
| `registration` | `https://osf.io/abc12 (registered 2026-03-02)` | A pre-registration dated before the first run |
| `decision` | `D-014` | A recorded decision, such as how clustering was chosen |

Each check accepts only the kinds that make sense for it: a leakage audit must be `audit:K`, a pre-registration must be a `registration`.

## The menus

These come straight from labcoat's type files. `lc types <name>` prints the same list.

=== "Prediction"

    *For: classifiers, regressors, forecasts, anything scored on held-out data.*

    Stage 1 asks for: **Holdout type**.

    **Validation**

    - <span class="lc-tier c">C</span> Holdout matched to the claim, with split file
    - <span class="lc-tier c">C</span> Leakage audit
    - <span class="lc-tier r">R</span> Data contract audit
    - <span class="lc-tier r">R</span> Model-input capture
    - <span class="lc-tier o">O</span> Repeated or nested cross-validation
    - <span class="lc-tier o">O</span> External dataset test

    **Baselines**

    - <span class="lc-tier r">R</span> Dumb baseline
    - <span class="lc-tier r">R</span> Strongest published baseline
    - <span class="lc-tier o">O</span> Ablation of key components

    **Uncertainty**

    - <span class="lc-tier r">R</span> Uncertainty over the independent unit
    - <span class="lc-tier r">R</span> Multiple seeds
    - <span class="lc-tier o">O</span> Calibration check

    **Robustness**

    - <span class="lc-tier r">R</span> Observed vs missing subset scores
    - <span class="lc-tier o">O</span> Performance by subgroup or region
    - <span class="lc-tier o">O</span> Sensitivity to label noise

=== "Causal inference"

    *For: regression with controls, difference-in-differences, instrumental variables, regression discontinuity, matching.*

    Stage 1 asks for: **Estimand**, **Treatment**, **Outcome**, **Identification strategy**.

    **Identification**

    - <span class="lc-tier c">C</span> Primary specification written in full
    - <span class="lc-tier c">C</span> Each identifying assumption and its test *(one row each)*
    - <span class="lc-tier r">R</span> Controls are pre-treatment, with reasons
    - <span class="lc-tier o">O</span> Directed acyclic graph of the causal structure

    **Inference**

    - <span class="lc-tier r">R</span> Standard errors clustered at assignment level
    - <span class="lc-tier o">O</span> Spatial correction of standard errors
    - <span class="lc-tier r">R</span> Multiple-testing correction
    - <span class="lc-tier o">O</span> Randomization inference

    **Robustness**

    - <span class="lc-tier r">R</span> Placebo or falsification test
    - <span class="lc-tier r">R</span> Declared robustness checks *(one row each)*
    - <span class="lc-tier r">R</span> Sensitivity to unobserved confounding
    - <span class="lc-tier o">O</span> Alternative estimators

    **Reporting**

    - <span class="lc-tier o">O</span> Heterogeneous effects
    - <span class="lc-tier o">O</span> Pre-registration of the analysis plan
    - <span class="lc-tier o">O</span> Specification curve

=== "Experiment"

    *For: randomized trials, field experiments, A/B tests, lab experiments.*

    Stage 1 asks for: **Randomization unit**, **Arms**, **Primary outcome**.

    **Design**

    - <span class="lc-tier c">C</span> Randomization procedure
    - <span class="lc-tier r">R</span> Power analysis
    - <span class="lc-tier o">O</span> Pre-registration
    - <span class="lc-tier o">O</span> Stratified or blocked randomization

    **Integrity**

    - <span class="lc-tier c">C</span> Baseline balance table (standardized differences)
    - <span class="lc-tier r">R</span> Attrition by arm
    - <span class="lc-tier o">O</span> Manipulation check
    - <span class="lc-tier o">O</span> Blinding

    **Analysis**

    - <span class="lc-tier c">C</span> Primary outcome by original assignment
    - <span class="lc-tier r">R</span> Multiple-outcome correction
    - <span class="lc-tier o">O</span> Complier analysis
    - <span class="lc-tier o">O</span> Covariate-adjusted estimate

    **Reporting**

    - <span class="lc-tier r">R</span> Deviations from the plan logged
    - <span class="lc-tier o">O</span> CONSORT-style flow diagram
    - <span class="lc-tier o">O</span> Heterogeneous effects

=== "Descriptive / measurement"

    *For: map accuracy assessment, area or prevalence estimates, survey estimates, trend estimates.*

    Stage 1 asks for: **Quantity measured**, **Reference data**, **Sampling design**.

    **Reference data**

    - <span class="lc-tier c">C</span> Reference data independent of any training or production data
    - <span class="lc-tier r">R</span> Probability sampling design
    - <span class="lc-tier o">O</span> Reference labels checked by second interpreter

    **Accuracy**

    - <span class="lc-tier c">C</span> Design-based accuracy with intervals
    - <span class="lc-tier r">R</span> Accuracy by class or stratum
    - <span class="lc-tier o">O</span> Comparison with an independent product

    **Estimation**

    - <span class="lc-tier r">R</span> Uncertainty for every headline estimate
    - <span class="lc-tier o">O</span> Survey weights and design
    - <span class="lc-tier o">O</span> Model-based vs design-based estimates

    **Trends**

    - <span class="lc-tier o">O</span> Trend test allowing for autocorrelation
    - <span class="lc-tier o">O</span> Change detection validated separately

=== "Evidence synthesis"

    *For: systematic reviews, meta-analyses, scoping reviews.*

    Stage 1 asks for: **Review question**, **Databases**.

    **Protocol**

    - <span class="lc-tier c">C</span> Reproducible search, logged
    - <span class="lc-tier c">C</span> Screening trail
    - <span class="lc-tier r">R</span> Protocol registered before screening

    **Screening**

    - <span class="lc-tier r">R</span> Second screener or agreement check
    - <span class="lc-tier o">O</span> Grey literature search
    - <span class="lc-tier o">O</span> Forward and backward citation chasing

    **Appraisal**

    - <span class="lc-tier r">R</span> Risk-of-bias assessment per study
    - <span class="lc-tier o">O</span> Certainty of evidence (GRADE)

    **Analysis**

    - <span class="lc-tier r">R</span> Effect-size extraction table
    - <span class="lc-tier r">R</span> Heterogeneity
    - <span class="lc-tier o">O</span> Publication bias
    - <span class="lc-tier o">O</span> Sensitivity analysis

    **Further analysis**

    - <span class="lc-tier o">O</span> Subgroup analysis or meta-regression

## An example

A remote-sensing study asks whether training with simulated cloud gaps makes a crop classifier transfer better to a new region. Its type is **prediction**, with a **spatial** holdout, since the claim is about new places.

In stage 3, labcoat builds experiment E-001's checklist:

- **Core, always on:** the spatial holdout with its split file; the leakage audit.
- **Recommended, kept:** data contract audit, model-input capture, a majority-class baseline, the strongest published model, uncertainty over fields (the independent unit), multiple seeds, observed vs missing subsets.
- **Recommended, skipped:** *none*.
- **Optional, added:** an ablation without the gap simulation; performance by region.

After the run, each row carries evidence: `audit:K` for the leakage audit, a `RUN-…` id for each baseline, a file for the split. The gate 4 reviewer sees all of it, and then reads the results blind.
