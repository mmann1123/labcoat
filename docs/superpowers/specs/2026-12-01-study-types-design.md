# Study types: one standard of rigor for every kind of study

Date: 2026-12-01. Status: approved approach (checklist + evidence); design awaiting approval.

## Why

labcoat today assumes a prediction study. Gate 1 refuses a question without a holdout type, gate 3 refuses an
experiment without a data contract (imputation and scaling pipelines), and the audit is leakage and data rules.
Researchers running causal inference, experiments, measurement or evidence synthesis must invent a holdout or drop to
`lite`. labcoat is for researchers in general, not only ML benchmarks, so every common study type needs its own
best practices, **enforced as firmly as prediction's**: declared before results, and proven with recorded evidence
after.

## Goals

- Five study types: prediction, causal inference, experiment, descriptive/measurement, evidence synthesis.
- Each type asks the right stage-1 question fields and has a checklist of best practices.
- Checklist items are declared before results (locked at registration, like specs) and must carry evidence (a
  recorded run, a locked source, a file, or a passing audit) before gate 4 closes.
- A study has a main type; each experiment may declare its own (a map built as measurement, then a causal analysis).
- One codebase: types are data files read by one generic checker, not per-type code paths.
- The user picks the type with clickable choices (AskUserQuestion), not by typing.
- Existing studies keep working unchanged (no type means prediction).

## Non-goals

- Qualitative research.
- Judging whether evidence is *good* (a balance test passed, trends look parallel). The code checks the evidence
  exists and is traced; the blind reviewer judges it, as for prediction baselines today.
- The other items in the roadmap: wider typed-number detection, the existing-paper flow, language scaffolds, effort
  per plan, buttons everywhere. They follow as separate pieces.

## Anti-goals (failure even if it works)

- Any type enforced more softly than prediction.
- A checklist that becomes box-ticking: "done" with no traceable evidence must be impossible.
- Per-type sprawl: five copies of each skill, or `if type ==` scattered through the checkers.

## Approaches considered

- **A. Checklist + evidence (chosen).** Each type is a data file listing required items. The agent fills a
  per-experiment checklist at stage 3 (what will be done), registration locks it, and gate 4 requires evidence for
  each item. One mechanism for all types; new types are new data files. Trade-off: checks that evidence exists, not
  that it is favourable; the reviewer covers judgement.
- B. Branch existing code and skills per type. Faster first step, but skills grow five-fold and every type touches
  every checker.
- C. Instructions and reviewer only. Fastest, but non-prediction types would be enforced more weakly than
  prediction. Rejected by the user's requirement.

## Design

### Type definitions (data)

`scripts/lc/types/<type>.json`, one per type: `prediction`, `causal`, `experiment`, `measurement`, `synthesis`.

```json
{
  "name": "causal",
  "label": "Causal inference",
  "examples": "regression with controls, difference-in-differences, instrumental variables, regression discontinuity, matching",
  "question_fields": [
    {"field": "Estimand", "hint": "ATE, ATT or LATE, and for whom"},
    {"field": "Treatment", "hint": "..."},
    {"field": "Outcome", "hint": "..."},
    {"field": "Identification strategy", "hint": "why the comparison is causal"}
  ],
  "items": [
    {"id": "spec", "text": "Primary specification written out in full (model, outcome, controls, fixed effects)",
     "evidence": ["run"], "when": "always"},
    {"id": "assumptions", "text": "Each identifying assumption and the test that probes it", "evidence": ["run"],
     "when": "always", "many": true}
  ],
  "review": {"3": "attack brief for the design review", "4": "attack brief for the blind read"}
}
```

- `evidence`: which kinds count: `run` (a RUN-id in `labcoat/runs/` that succeeded on committed code), `source`
  (a name in `sources.json`, locked), `file` (a path that exists and is committed), `audit` (`labcoat/audits/E-###.json`
  with no errors), `registration` (an external pre-registration URL or file).
- `when`: `always`, or a condition the agent answers when filling the checklist ("more than one primary outcome",
  "units are spatial"). A conditional item that does not apply is marked `n/a` with a decision id (D-###) saying why.
  An `always` item can also be marked n/a with a decision, but the reviewer brief is told to scrutinise every n/a.
- `many`: the item expands into one row per instance (one row per assumption, per robustness check).

### Checklist content (first version)

Every type also inherits the universal rules (numbers, citations, runs, decisions, wrong-if hypotheses).

| Type | Stage-1 fields | Checklist items |
|---|---|---|
| **Prediction** | holdout type and why it matches the claim | split file + leakage audit (`audit`); data contract (`audit`, replaces gate 3's hard contract rule); dumb baseline (`run`); strongest published baseline (`run`, n/a needs decision); uncertainty over the independent unit (`run`); model-input capture (`audit`); observed-vs-missing subset score when missingness differs between splits (conditional) |
| **Causal** | estimand, treatment, outcome, identification strategy | primary specification; each identifying assumption with its test (parallel trends / event study, first-stage strength, balance and overlap, RD density and bandwidth) (`many`); controls are pre-treatment, listed with reasons; standard errors clustered at the level of treatment assignment, spatially corrected when units are spatial (conditional); declared robustness checks (`many`, each a `run`); placebo or falsification test; sensitivity to unobserved confounding for selection-on-observables designs (conditional); multiple-testing correction when more than one primary outcome (conditional) |
| **Experiment** | randomization unit, arms, primary outcome | pre-registration (`registration`); power analysis (`run` or `file`); randomization procedure; balance at baseline (`run`); attrition by arm (`run`); primary outcome by original assignment (ITT) (`run`); multiple-outcome correction (conditional); complier analysis when non-compliance (conditional); deviations from pre-registration each logged as a decision |
| **Measurement** | quantity measured, reference data, sampling design | reference data independent of training/production data (`audit`, reuses leakage rules on reference vs training ids); probability sampling design for reference data; design-based accuracy with confidence intervals (area-adjusted for maps) (`run`); survey weights and design (strata, clusters) applied (conditional); uncertainty reported for every headline estimate (`run`); trend tests that account for autocorrelation (conditional); comparison with an independent product or source (conditional) |
| **Synthesis** | review question (population, exposure/intervention, comparison, outcome), databases | protocol registered before screening (`registration`); reproducible search (`lc search` logs; L rules); screening trail (existing L rules, now an item); second screener or agreement check (n/a needs decision for solo reviews); risk-of-bias assessment per study (`file`); effect-size extraction table (`source`); heterogeneity (`run`); publication bias when ten or more studies (conditional); sensitivity analysis (`run`) |

The builder may refine wording and split or merge items; the content above is the minimum.

### Where things live

- `labcoat/question.md`: new `**Study type:**` line (main type). Type-specific fields follow it; gate 1 checks the
  fields of the declared type (replacing the hard "holdout type" rule, which becomes a prediction field).
- `labcoat/experiments.md`: optional `- type:` per experiment, defaulting to the study type; new
  `- checklist: experiments/e001/checklist.csv`.
- `experiments/E-###/checklist.csv`, created by `lc checklist E-###` from the type file:
  `item, instance, plan, na_decision, evidence`.
  - `plan`: what will be done (stage 3). `na_decision`: D-id when not applicable. `evidence`: filled at stage 4,
    `;`-separated references (`RUN-...`, a source name, a path, `audit`).
- `lc register E-###` also hashes the checklist (`checklist_sha`); S6 flags a checklist changed after registration
  exactly as it flags a changed spec.
- `lc types` lists types; `lc types <name>` prints the fields, items and review briefs (the skills read this rather
  than embedding five variants).

### Rules (new family P, plan)

- P1 a required item has no row or an empty `plan` at gate 3.
- P2 `n/a` without a decision id that exists in `decisions.md`.
- P3 at gate 4, a done experiment's item has no evidence.
- P4 evidence that does not resolve: unknown or failed RUN-id, source not in the lock, missing or uncommitted file,
  audit with errors, or a kind the item does not accept.
- P5 checklist changed after registration (reported through S6's mechanism).
- G1 now: missing study type, unknown type, or an empty type-specific field.

Gate 3 runs P1, P2. Gate 4 runs P2 to P4 for done experiments, plus the existing audits where the item asks for
one. Gate 6 runs all at strict. Data contracts stop being mandatory for every experiment; they are mandatory for
items that require an `audit` (all prediction experiments, measurement's independence item).

### Skills

- `/labcoat-start`: after the research question, ask the study type with AskUserQuestion (four options shown:
  the likeliest four given the question, with the fifth under "Other"; each option's description gives examples).
  For a mixed study, ask the main type and note per-experiment types later. Write the type's fields into
  `question.md` from `lc types <name>`.
- `/labcoat-plan`: per experiment, `lc checklist E-###`, fill `plan` for every row, answer each conditional with
  clickable choices (applies / does not apply → decision), register. The contract section applies when the
  checklist asks for an audit.
- `/labcoat-run`: fill `evidence` as runs complete; `lc check plan` before gate 4.
- `/labcoat-review`: the reviewer receives the checklist with evidence and the type's attack brief for the gate
  (`lc types <name>`), and is told to scrutinise every n/a.
- `/labcoat-audit`: unchanged for contracts; also reports P rules for the experiment.

### Compatibility

- A study without `**Study type:**` is treated as prediction, and an experiment without `checklist:` is checked the
  old way (contract required) with a warning suggesting `lc checklist`. No existing study breaks.

### Tests

- For each type: a clean study with full evidence passes gates 3 and 4; a missing plan row fires P1; an n/a without
  a decision fires P2; a done experiment without evidence fires P3; a failed RUN-id or unlocked source fires P4; an
  edited checklist after registration fires S6.
- A mixed study (measurement main type, one causal experiment) applies each experiment's own checklist.
- Gate 1 accepts each type's fields and rejects a missing one; a legacy question.md with only a holdout still passes.
- All existing tests pass unchanged.

### Docs

README "Who it fits" table: study types row replaces "strongest on quantitative work with models". Reference doc:
the P rules and the per-type checklists (generated from the type files so they never drift).

## Settled during the builder check (author's calls)

1. **Evidence kinds for design choices and existing rules.** Two kinds are added. `decision` is a D-id in
   `decisions.md`, for design choices that are argued rather than computed: controls chosen as pre-treatment,
   clustering level, randomization procedure, sampling design. `rule:<family>` means that rule family passes now
   (`rule:L` for the screening trail, `rule:R` for reproducible runs). Design-choice items accept `decision` or `run`
   (the run that implements the choice), so every item still points at something checkable.
2. **Audit evidence names its family.** `audit:K`, `audit:D`, `audit:M`, `audit:T`. P4 resolves it against
   `labcoat/audits/E-###.json` by rule-code prefix: no errors with that prefix, and the family actually ran (the
   contract has the section it needs). One audit file per experiment, unchanged.
3. **Measurement independence reuses the contract as is.** A contract with only `splits` (training or production
   samples as `train_splits`, reference samples as `test_splits`) and `holdout` runs the K rules. `leakage.check`
   already needs nothing else, and `data.check` skips missing `profiles` and `pipelines`. No schema variant.
4. **Compatibility.**
   - No `**Study type:**` means prediction, with the field still named `**Holdout type:**`, so legacy files pass G1
     unchanged.
   - For a legacy study (no type declared), an experiment without `checklist:` gets the old rule (contract
     required) plus a warning suggesting `lc checklist`.
   - Once a study declares a type, G3 makes a missing checklist an **error** for every confirmatory experiment.
     There is no soft path.
5. **What registration locks.** `checklist_sha` hashes the columns `item`, `instance`, `plan` and `na_decision`, in
   row order. `evidence` is excluded, because it is filled after registration. Adding, removing or editing a locked
   row after registration fires S6, exactly as an edited spec does. That covers a new robustness check added
   later: log a decision, then re-register.
6. **Every item gets a row.** `lc checklist` writes one row per item in the type file (at least one row for `many`
   items). An item that does not apply stays as a row marked n/a with a decision, so omitting a row fires P1.
7. **Scope by status.** Exploratory and abandoned experiments are skipped, as at gate 3 today. A per-experiment
   `type:` is fixed at `lc checklist` time (stage 3). Gate 1 only knows the main type.
8. **What makes evidence real.**
   - `run`: the RUN-id exists, exited 0 and was not dirty. A run tagged to a different experiment is a warning, so
     a shared preprocessing run is still allowed.
   - `file`: tracked in git (`git ls-files --error-unmatch`) and unmodified at check time. Gate 6 re-resolves all
     evidence at strict.
9. **Registration must predate results.**
   - A `registration` file must be committed, and its first commit must predate the experiment's first recorded run.
   - A URL needs a stated date (`https://osf.io/abcd (registered 2026-03-02)`) earlier than the first run. The
     date is self-reported and cannot be verified offline, so the reviewer brief asks the reviewer to open the URL.
10. **Command.** `lc check plan [--experiment E-###]` runs the P rules. It is also included in `lc check all` and in
    `lc audit E-###`.

## Left to the builder

- Exact item wording and ids; splitting or merging items within the content above.
- Whether type files are JSON or YAML-free Markdown tables (stdlib only: JSON is the default).
- Cheap automatic content checks to add on top (for example a balance table where any standardized mean difference
  exceeds 0.1 raises a warning), where the input format can be pinned down reliably.
- Output wording of the new rules.
